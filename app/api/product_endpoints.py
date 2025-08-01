"""
API endpoints for Product Information Agent with Python LangGraph.
"""

from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from langchain_core.messages import HumanMessage, AIMessage

from app.agents.product_info_agent import product_info_agent
from app.models import CustomerContext

router = APIRouter(prefix="/api/agents/product", tags=["Product Information Agent"])


class ProductSearchRequest(BaseModel):
    """Request model for LangGraph product search."""
    message: str
    conversation_history: List[Dict[str, Any]] = []
    customer_context: Optional[Dict[str, Any]] = None


class InventoryCheckRequest(BaseModel):
    """Request model for inventory checking."""
    product_id: str
    variant_id: Optional[str] = None


@router.post("/search")
async def search_products_with_langgraph(request: ProductSearchRequest):
    """
    Search products using Python LangGraph agent with WooCommerce integration.
    
    This endpoint uses LangGraph orchestration to handle natural language
    product search, recommendations, and inventory checking with Neo4j insights.
    """
    try:
        # Convert conversation history to LangChain messages
        conversation_messages = []
        for msg_data in request.conversation_history:
            role = msg_data.get("role", "user")
            content = msg_data.get("content", "")
            
            if role == "user":
                conversation_messages.append(HumanMessage(content=content))
            elif role == "assistant":
                conversation_messages.append(AIMessage(content=content))
        
        # Process with LangGraph product agent
        result = await product_info_agent.process_product_query(
            request.message,
            conversation_messages,
            request.customer_context
        )
        
        return result
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing product search with LangGraph: {str(e)}"
        )


@router.post("/recommendations")
async def get_product_recommendations(customer_context: Optional[Dict[str, Any]] = None):
    """
    Get personalized product recommendations using Neo4j Graphiti.
    
    This endpoint provides AI-powered recommendations based on customer
    behavior, purchase history, and graph relationships.
    """
    try:
        # Create a recommendation request message
        recommendation_message = "Show me product recommendations"
        
        result = await product_info_agent.process_product_query(
            recommendation_message,
            [],
            customer_context
        )
        
        return result
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error generating product recommendations: {str(e)}"
        )


@router.post("/inventory/check")
async def check_product_inventory(request: InventoryCheckRequest):
    """
    Check real-time product inventory with WooCommerce integration.
    
    This endpoint provides current stock levels and availability status.
    """
    try:
        # Mock inventory check (in real implementation, this would call WooCommerce API)
        inventory_data = {
            "product_id": request.product_id,
            "variant_id": request.variant_id,
            "in_stock": True,
            "quantity": 25,
            "stock_level": "high",  # high, medium, low
            "backorder_allowed": False,
            "estimated_restock": None,
            "last_updated": "2024-02-01T10:30:00Z"
        }
        
        # Simulate different stock levels
        if request.product_id == "PROD002":
            inventory_data.update({
                "quantity": 3,
                "stock_level": "low"
            })
        elif request.product_id == "PROD999":
            inventory_data.update({
                "in_stock": False,
                "quantity": 0,
                "stock_level": "out_of_stock",
                "estimated_restock": "2024-02-15T00:00:00Z"
            })
        
        return inventory_data
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error checking product inventory: {str(e)}"
        )


@router.get("/categories")
async def get_product_categories():
    """
    Get available product categories from WooCommerce.
    
    This endpoint provides the category hierarchy for browsing and filtering.
    """
    try:
        # Mock categories (in real implementation, this would come from WooCommerce)
        categories = [
            {
                "id": "electronics",
                "name": "Electronics",
                "parent": None,
                "count": 156,
                "subcategories": [
                    {"id": "audio", "name": "Audio", "count": 45},
                    {"id": "wearables", "name": "Wearables", "count": 23},
                    {"id": "computers", "name": "Computers", "count": 88}
                ]
            },
            {
                "id": "clothing",
                "name": "Clothing",
                "parent": None,
                "count": 234,
                "subcategories": [
                    {"id": "tshirts", "name": "T-Shirts", "count": 67},
                    {"id": "jeans", "name": "Jeans", "count": 45},
                    {"id": "accessories", "name": "Accessories", "count": 122}
                ]
            },
            {
                "id": "books",
                "name": "Books",
                "parent": None,
                "count": 89,
                "subcategories": [
                    {"id": "fiction", "name": "Fiction", "count": 34},
                    {"id": "non-fiction", "name": "Non-Fiction", "count": 28},
                    {"id": "technical", "name": "Technical", "count": 27}
                ]
            }
        ]
        
        return categories
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching product categories: {str(e)}"
        )


@router.get("/trending")
async def get_trending_products():
    """
    Get trending products using Neo4j Graphiti analytics.
    
    This endpoint provides products that are currently popular based on
    customer behavior and purchase patterns.
    """
    try:
        # Mock trending products (in real implementation, this would use Neo4j analytics)
        trending_products = [
            {
                "product_id": "PROD001",
                "name": "Wireless Bluetooth Headphones",
                "price": 99.99,
                "trend_score": 0.95,
                "trend_reason": "High purchase velocity",
                "image": "https://example.com/headphones1.jpg"
            },
            {
                "product_id": "PROD003",
                "name": "Smart Fitness Watch",
                "price": 199.99,
                "trend_score": 0.87,
                "trend_reason": "Seasonal fitness trend",
                "image": "https://example.com/watch1.jpg"
            },
            {
                "product_id": "PROD005",
                "name": "Organic Coffee Beans",
                "price": 24.99,
                "trend_score": 0.82,
                "trend_reason": "Repeat purchase pattern",
                "image": "https://example.com/coffee1.jpg"
            }
        ]
        
        return {
            "trending_products": trending_products,
            "analysis_period": "last_7_days",
            "last_updated": "2024-02-01T10:00:00Z"
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching trending products: {str(e)}"
        )


@router.get("/health")
async def health_check():
    """Health check endpoint for the product information agent API."""
    return {
        "status": "healthy",
        "service": "product_info_agent_api",
        "version": "1.0.0",
        "langgraph_enabled": True,
        "woocommerce_integration": "planned",
        "neo4j_integration": "planned"
    }