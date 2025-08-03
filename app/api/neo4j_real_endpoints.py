"""
Real Neo4j API Endpoints - Provides access to real graph database operations.
Replaces mock data with actual customer intelligence and behavior tracking.
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query, BackgroundTasks, Depends
from pydantic import BaseModel

from app.services.neo4j_real_operations import (
    neo4j_real_operations_service,
    RealCustomerBehavior,
    RealProductRecommendation,
    RealCustomerInsight
)
from app.services.wordpress_oauth import wordpress_oauth_service
from app.api.wordpress_oauth_endpoints import require_authentication

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/neo4j-real", tags=["Neo4j Real Operations"])


class BehaviorTrackingRequest(BaseModel):
    """Request model for tracking customer behavior."""
    customer_id: int
    session_id: str
    behavior_type: str
    product_id: Optional[int] = None
    category: Optional[str] = None
    search_query: Optional[str] = None
    interaction_data: Dict[str, Any] = {}
    user_agent: Optional[str] = None
    ip_address: Optional[str] = None
    referrer: Optional[str] = None


class RecommendationRequest(BaseModel):
    """Request model for product recommendations."""
    customer_id: int
    limit: int = 5
    category_filter: Optional[str] = None


class CustomerInsightResponse(BaseModel):
    """Response model for customer insights."""
    success: bool
    insights: List[Dict[str, Any]] = []
    customer_id: int
    generated_at: str
    error: Optional[str] = None


class JourneyAnalysisResponse(BaseModel):
    """Response model for customer journey analysis."""
    success: bool
    analysis: Dict[str, Any] = {}
    customer_id: int
    error: Optional[str] = None


@router.post("/track-behavior")
async def track_customer_behavior(
    request: BehaviorTrackingRequest,
    background_tasks: BackgroundTasks
):
    """
    Track real customer behavior in the graph database.
    
    This endpoint captures actual user interactions for building
    comprehensive customer intelligence and personalized experiences.
    """
    try:
        # Create behavior tracking object
        behavior = RealCustomerBehavior(
            customer_id=request.customer_id,
            session_id=request.session_id,
            behavior_type=request.behavior_type,
            product_id=request.product_id,
            category=request.category,
            search_query=request.search_query,
            interaction_data=request.interaction_data,
            timestamp=datetime.now(),
            user_agent=request.user_agent,
            ip_address=request.ip_address,
            referrer=request.referrer
        )
        
        # Track behavior asynchronously for performance
        background_tasks.add_task(
            neo4j_real_operations_service.track_real_customer_behavior,
            behavior
        )
        
        return {
            "success": True,
            "message": "Behavior tracked successfully",
            "behavior_type": request.behavior_type,
            "customer_id": request.customer_id
        }
        
    except Exception as e:
        logger.error(f"Error tracking customer behavior: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/recommendations/{customer_id}")
async def get_real_product_recommendations(
    customer_id: int,
    limit: int = Query(5, description="Maximum number of recommendations"),
    category_filter: Optional[str] = Query(None, description="Filter by product category"),
    user_id: int = Query(..., description="Authenticated WordPress user ID")
):
    """
    Get real product recommendations based on graph analysis.
    
    Uses actual customer behavior patterns, similar customer analysis,
    and product relationships to generate personalized recommendations.
    """
    try:
        # Validate user authentication
        user_info = await wordpress_oauth_service.get_authenticated_user(user_id)
        if not user_info:
            raise HTTPException(status_code=401, detail="User not authenticated")
        
        # Validate user can access this customer's data
        has_access = await wordpress_oauth_service.validate_token_for_data_access(user_id, "profile")
        if not has_access:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        
        # Get real recommendations from graph database
        recommendations = await neo4j_real_operations_service.get_real_product_recommendations(
            customer_id=customer_id,
            limit=limit,
            category_filter=category_filter
        )
        
        return {
            "success": True,
            "recommendations": [rec.model_dump() for rec in recommendations],
            "customer_id": customer_id,
            "total_count": len(recommendations),
            "generated_at": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting product recommendations: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/insights/{customer_id}", response_model=CustomerInsightResponse)
async def get_real_customer_insights(
    customer_id: int,
    user_id: int = Query(..., description="Authenticated WordPress user ID")
):
    """
    Get real customer insights using graph analytics.
    
    Provides churn risk analysis, upsell opportunities, loyalty scores,
    and other predictive insights based on actual behavior patterns.
    """
    try:
        # Validate user authentication
        user_info = await wordpress_oauth_service.get_authenticated_user(user_id)
        if not user_info:
            raise HTTPException(status_code=401, detail="User not authenticated")
        
        # Validate user can access this customer's data
        has_access = await wordpress_oauth_service.validate_token_for_data_access(user_id, "profile")
        if not has_access:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        
        # Get real insights from graph analysis
        insights = await neo4j_real_operations_service.analyze_real_customer_insights(customer_id)
        
        return CustomerInsightResponse(
            success=True,
            insights=[insight.model_dump() for insight in insights],
            customer_id=customer_id,
            generated_at=datetime.now().isoformat()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting customer insights: {e}")
        return CustomerInsightResponse(
            success=False,
            customer_id=customer_id,
            generated_at=datetime.now().isoformat(),
            error=str(e)
        )


@router.get("/journey-analysis/{customer_id}", response_model=JourneyAnalysisResponse)
async def get_real_customer_journey_analysis(
    customer_id: int,
    user_id: int = Query(..., description="Authenticated WordPress user ID")
):
    """
    Get real customer journey analysis using graph patterns.
    
    Analyzes actual customer behavior sequences, identifies journey stages,
    and provides insights into conversion patterns and engagement levels.
    """
    try:
        # Validate user authentication
        user_info = await wordpress_oauth_service.get_authenticated_user(user_id)
        if not user_info:
            raise HTTPException(status_code=401, detail="User not authenticated")
        
        # Validate user can access this customer's data
        has_access = await wordpress_oauth_service.validate_token_for_data_access(user_id, "profile")
        if not has_access:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        
        # Get real journey analysis from graph database
        analysis = await neo4j_real_operations_service.get_real_customer_journey_analysis(customer_id)
        
        return JourneyAnalysisResponse(
            success=True,
            analysis=analysis,
            customer_id=customer_id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting customer journey analysis: {e}")
        return JourneyAnalysisResponse(
            success=False,
            customer_id=customer_id,
            error=str(e)
        )


@router.post("/sync-customer/{customer_id}")
async def sync_customer_from_woocommerce(
    customer_id: int,
    background_tasks: BackgroundTasks,
    user_id: int = Query(..., description="Authenticated WordPress user ID")
):
    """
    Sync customer data from WooCommerce to Neo4j graph database.
    
    Updates customer profile with real order history, preferences,
    and behavioral data from the WooCommerce system.
    """
    try:
        # Validate user authentication
        user_info = await wordpress_oauth_service.get_authenticated_user(user_id)
        if not user_info:
            raise HTTPException(status_code=401, detail="User not authenticated")
        
        # Validate admin access for data sync operations
        if "administrator" not in user_info.roles and "shop_manager" not in user_info.roles:
            raise HTTPException(status_code=403, detail="Admin access required for data sync")
        
        # Sync customer data asynchronously
        background_tasks.add_task(
            neo4j_real_operations_service.update_real_customer_profile_from_woocommerce,
            customer_id
        )
        
        return {
            "success": True,
            "message": f"Customer {customer_id} sync initiated",
            "customer_id": customer_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error syncing customer from WooCommerce: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sync-all-products")
async def sync_all_products_from_woocommerce(
    background_tasks: BackgroundTasks,
    user_id: int = Query(..., description="Authenticated WordPress user ID")
):
    """
    Sync all products from WooCommerce to Neo4j graph database.
    
    Updates the product catalog with current inventory, pricing,
    and category information from WooCommerce.
    """
    try:
        # Validate user authentication
        user_info = await wordpress_oauth_service.get_authenticated_user(user_id)
        if not user_info:
            raise HTTPException(status_code=401, detail="User not authenticated")
        
        # Validate admin access for bulk sync operations
        if "administrator" not in user_info.roles and "shop_manager" not in user_info.roles:
            raise HTTPException(status_code=403, detail="Admin access required for bulk sync")
        
        # Sync products asynchronously
        background_tasks.add_task(
            neo4j_real_operations_service._sync_products_from_woocommerce
        )
        
        background_tasks.add_task(
            neo4j_real_operations_service._sync_categories_from_woocommerce
        )
        
        return {
            "success": True,
            "message": "Product sync initiated",
            "note": "This may take several minutes to complete"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error syncing products from WooCommerce: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/graph-stats")
async def get_graph_database_stats(
    user_id: int = Query(..., description="Authenticated WordPress user ID")
):
    """
    Get Neo4j graph database statistics.
    
    Provides insights into the current state of the graph database
    including node counts, relationship counts, and data freshness.
    """
    try:
        # Validate user authentication
        user_info = await wordpress_oauth_service.get_authenticated_user(user_id)
        if not user_info:
            raise HTTPException(status_code=401, detail="User not authenticated")
        
        # Get graph statistics
        async with neo4j_real_operations_service.driver.session(database=neo4j_real_operations_service.database) as session:
            # Node counts
            node_stats = await session.run("""
                MATCH (n)
                RETURN labels(n)[0] as node_type, count(n) as count
                ORDER BY count DESC
            """)
            
            node_counts = {}
            async for record in node_stats:
                node_counts[record["node_type"]] = record["count"]
            
            # Relationship counts
            rel_stats = await session.run("""
                MATCH ()-[r]->()
                RETURN type(r) as relationship_type, count(r) as count
                ORDER BY count DESC
            """)
            
            relationship_counts = {}
            async for record in rel_stats:
                relationship_counts[record["relationship_type"]] = record["count"]
            
            # Recent activity
            recent_activity = await session.run("""
                MATCH (b:Behavior)
                WHERE b.timestamp > datetime() - duration('P7D')
                RETURN count(b) as recent_behaviors
            """)
            
            recent_record = await recent_activity.single()
            recent_behaviors = recent_record["recent_behaviors"] if recent_record else 0
            
            return {
                "success": True,
                "node_counts": node_counts,
                "relationship_counts": relationship_counts,
                "recent_activity": {
                    "behaviors_last_7_days": recent_behaviors
                },
                "total_nodes": sum(node_counts.values()),
                "total_relationships": sum(relationship_counts.values()),
                "generated_at": datetime.now().isoformat()
            }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting graph stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def neo4j_real_health_check():
    """Health check for Neo4j real operations service."""
    try:
        # Check service health
        is_healthy = await neo4j_real_operations_service.health_check()
        
        if not is_healthy:
            raise HTTPException(status_code=503, detail="Neo4j real operations service unhealthy")
        
        return {
            "status": "healthy",
            "service": "neo4j_real_operations",
            "database_connected": True,
            "real_data_available": True,
            "features": [
                "real_time_behavior_tracking",
                "graph_based_recommendations",
                "customer_journey_analysis",
                "predictive_customer_insights",
                "woocommerce_data_sync"
            ]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Neo4j real operations health check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "neo4j_real_operations",
            "error": str(e)
        }