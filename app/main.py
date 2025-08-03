"""Main FastAPI application with async support."""

import logging
from contextlib import asynccontextmanager
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import settings
from app.database import init_db, close_db
from app.redis_client import redis_client
from app.services.openrouter import openrouter_service
from app.models import Message, EcommerceAgentState, CustomerContext
from app.agents.product_info_agent import product_info_agent
from app.utils.security import sanitize_log_input
from app.middleware.csrf import CSRFMiddleware, get_csrf_token

# Import all LangGraph agent routers
from app.api.order_status_endpoints import router as order_status_router
from app.api.refund_endpoints import router as refund_router
from app.api.product_endpoints import router as product_router
from app.api.analytics_endpoints import router as analytics_router
from app.api.woocommerce_webhooks import router as webhook_router
from app.api.wordpress_oauth_endpoints import router as wordpress_oauth_router
from app.api.fresh_data_endpoints import router as fresh_data_router
from app.api.neo4j_real_endpoints import router as neo4j_real_router
from app.api.real_woocommerce_endpoints import router as real_woocommerce_router

# Configure logging
logging.basicConfig(
    level=logging.INFO if not settings.debug else logging.DEBUG,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup and shutdown events."""
    # Startup
    logger.info("Starting SupportBot Pro application...")
    
    try:
        # Initialize database
        await init_db()
        logger.info("Database initialized successfully")
        
        # Connect to Redis
        await redis_client.connect()
        logger.info("Redis connection established")
        
        # Health check OpenRouter service
        if await openrouter_service.health_check():
            logger.info("OpenRouter service is healthy")
        else:
            logger.warning("OpenRouter service health check failed")
        
        # Initialize Neo4j real operations
        try:
            from app.services.neo4j_real_operations import neo4j_real_operations_service
            await neo4j_real_operations_service.connect()
            logger.info("Neo4j real operations service connected")
        except Exception as e:
            logger.warning(f"Neo4j real operations service connection failed: {e}")
        
        logger.info("Application startup completed successfully")
        
    except Exception as e:
        logger.error(f"Application startup failed: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down SupportBot Pro application...")
    
    try:
        # Close database connections
        await close_db()
        logger.info("Database connections closed")
        
        # Disconnect from Redis
        await redis_client.disconnect()
        logger.info("Redis connection closed")
        
        # Disconnect from Neo4j
        try:
            from app.services.neo4j_real_operations import neo4j_real_operations_service
            await neo4j_real_operations_service.disconnect()
            logger.info("Neo4j real operations service disconnected")
        except Exception as e:
            logger.error(f"Neo4j disconnect error: {e}")
        
        logger.info("Application shutdown completed successfully")
        
    except Exception as e:
        logger.error(f"Application shutdown error: {e}")


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Autonomous AI-powered e-commerce customer support agent with generative UI",
    lifespan=lifespan,
    debug=settings.debug,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add CSRF protection middleware
app.add_middleware(CSRFMiddleware)

# Include all LangGraph agent routers
app.include_router(order_status_router)
app.include_router(refund_router)
app.include_router(product_router)
app.include_router(analytics_router)
app.include_router(webhook_router)
app.include_router(wordpress_oauth_router)
app.include_router(fresh_data_router)
app.include_router(neo4j_real_router)
app.include_router(real_woocommerce_router)


@app.get("/")
async def root():
    """Root endpoint with application information."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "message": "SupportBot Pro API is running successfully"
    }


@app.get("/csrf-token")
async def get_csrf_token_endpoint():
    """Get CSRF token for client requests."""
    return {"csrf_token": get_csrf_token()}


@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring."""
    try:
        # Check database connection
        from app.database import engine
        async with engine.begin() as conn:
            await conn.execute("SELECT 1")
        db_status = "healthy"
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        db_status = "unhealthy"
    
    # Check Redis connection
    try:
        await redis_client._redis.ping()
        redis_status = "healthy"
    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        redis_status = "unhealthy"
    
    # Check OpenRouter service
    openrouter_status = "healthy" if await openrouter_service.health_check() else "unhealthy"
    
    # Check WooCommerce API
    try:
        from app.services.woocommerce_client import woocommerce_client
        woocommerce_status = "healthy" if await woocommerce_client.health_check() else "unhealthy"
    except Exception as e:
        logger.error(f"WooCommerce health check failed: {e}")
        woocommerce_status = "unhealthy"
    
    # Check Neo4j real operations
    try:
        from app.services.neo4j_real_operations import neo4j_real_operations_service
        neo4j_status = "healthy" if await neo4j_real_operations_service.health_check() else "unhealthy"
    except Exception as e:
        logger.error(f"Neo4j real operations health check failed: {e}")
        neo4j_status = "unhealthy"
    
    overall_status = "healthy" if all([
        db_status == "healthy",
        redis_status == "healthy",
        openrouter_status == "healthy",
        woocommerce_status == "healthy",
        neo4j_status == "healthy"
    ]) else "unhealthy"
    
    health_data = {
        "status": overall_status,
        "services": {
            "database": db_status,
            "redis": redis_status,
            "openrouter": openrouter_status,
            "woocommerce": woocommerce_status,
            "neo4j_real_operations": neo4j_status
        },
        "version": settings.app_version
    }
    
    if overall_status == "unhealthy":
        raise HTTPException(status_code=503, detail=health_data)
    
    return health_data


# API Request/Response models for LangGraph integration
class ParseSearchRequest(BaseModel):
    """Request model for search query parsing."""
    message: str
    conversation_history: List[Dict[str, Any]] = []


class SearchProductsRequest(BaseModel):
    """Request model for product search."""
    search_query: Dict[str, Any]


class GenerateRecommendationsRequest(BaseModel):
    """Request model for recommendation generation."""
    context: Dict[str, Any]
    customer_context: Optional[Dict[str, Any]] = None


class CheckInventoryRequest(BaseModel):
    """Request model for inventory check."""
    product_id: str
    variant_id: Optional[str] = None


# API endpoints for LangGraph TypeScript agent integration
@app.post("/api/parse-search")
async def parse_search_query(request: ParseSearchRequest):
    """Parse natural language search query for LangGraph agent."""
    try:
        # Convert conversation history to Message objects
        conversation_history = []
        for msg_dict in request.conversation_history:
            try:
                message = Message(**msg_dict)
                conversation_history.append(message)
            except Exception as e:
                logger.warning(f"Failed to parse message: {e}")
                continue
        
        # Parse the search query
        search_query = await product_info_agent.parse_search_query(
            request.message, 
            conversation_history
        )
        
        return search_query.model_dump()
        
    except Exception as e:
        logger.error(f"Error parsing search query: {sanitize_log_input(e)}")
        raise HTTPException(status_code=500, detail="Failed to parse search query")


@app.post("/api/search-products")
async def search_products_endpoint(request: SearchProductsRequest):
    """Search products for LangGraph agent."""
    try:
        from app.agents.product_info_agent import ProductSearchQuery
        
        # Convert request to ProductSearchQuery
        search_query = ProductSearchQuery(**request.search_query)
        
        # Search products
        search_result = await product_info_agent.search_products(search_query)
        
        return search_result.model_dump()
        
    except Exception as e:
        logger.error(f"Error searching products: {sanitize_log_input(e)}")
        raise HTTPException(status_code=500, detail="Failed to search products")


@app.post("/api/generate-recommendations")
async def generate_recommendations_endpoint(request: GenerateRecommendationsRequest):
    """Generate product recommendations for LangGraph agent."""
    try:
        from app.agents.product_info_agent import RecommendationContext
        
        # Convert request to RecommendationContext
        context = RecommendationContext(**request.context)
        
        # Convert customer context if provided
        customer_context = None
        if request.customer_context:
            try:
                customer_context = CustomerContext(**request.customer_context)
            except Exception as e:
                logger.warning(f"Failed to parse customer context: {e}")
        
        # Generate recommendations
        recommendations = await product_info_agent.generate_recommendations(
            context, 
            customer_context
        )
        
        return recommendations.model_dump()
        
    except Exception as e:
        logger.error(f"Error generating recommendations: {sanitize_log_input(e)}")
        raise HTTPException(status_code=500, detail="Failed to generate recommendations")


@app.post("/api/check-inventory")
async def check_inventory_endpoint(request: CheckInventoryRequest):
    """Check product inventory for LangGraph agent."""
    try:
        inventory = await product_info_agent.check_inventory(
            request.product_id,
            request.variant_id
        )
        
        return inventory
        
    except Exception as e:
        logger.error(f"Error checking inventory: {sanitize_log_input(e)}")
        raise HTTPException(status_code=500, detail="Failed to check inventory")


@app.get("/api/product/{product_id}")
async def get_product_by_id(product_id: str):
    """Get product by ID for LangGraph agent."""
    try:
        product = await product_info_agent.get_product_by_id(product_id)
        
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        
        return product.model_dump()
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting product: {sanitize_log_input(e)}")
        raise HTTPException(status_code=500, detail="Failed to get product")


@app.post("/api/process-product-query")
async def process_product_query_endpoint(request: Dict[str, Any]):
    """Process complete product query for LangGraph agent."""
    try:
        message = request.get("message", "")
        conversation_id = request.get("conversation_id", "")
        
        # Create mock state for processing
        state = EcommerceAgentState()
        state.conversation_id = conversation_id
        
        # Add customer context if provided
        if "customer_context" in request:
            try:
                state.customer_context = CustomerContext(**request["customer_context"])
            except Exception as e:
                logger.warning(f"Failed to parse customer context: {e}")
        
        # Process the query
        response = await product_info_agent.process_product_search_query(message, state)
        
        return response.model_dump()
        
    except Exception as e:
        logger.error(f"Error processing product query: {sanitize_log_input(e)}")
        raise HTTPException(status_code=500, detail="Failed to process query")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level="info" if not settings.debug else "debug"
    )