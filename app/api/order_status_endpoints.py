"""
API endpoints for Order Status Agent integration with LangGraph Python agents.
"""

from fastapi import APIRouter, HTTPException, Depends
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from langchain_core.messages import HumanMessage, AIMessage

from app.agents.order_status_agent import order_status_agent
from app.agents.langgraph_order_agent import langgraph_order_agent
from app.agents.refund_processing_agent import refund_processing_agent
from app.agents.product_info_agent import product_info_agent
from app.agents.support_analytics_agent import support_analytics_agent
from app.models import Message, EcommerceAgentState, MessageRole

router = APIRouter(prefix="/api/agents/order-status", tags=["Order Status Agent"])


class OrderIdExtractionRequest(BaseModel):
    """Request model for order ID extraction."""
    message: str
    conversation_history: List[Dict[str, Any]] = []


class OrderIdExtractionResponse(BaseModel):
    """Response model for order ID extraction."""
    order_ids: List[str]
    confidence: float
    extraction_method: str
    context: str


class DeliveryEstimateRequest(BaseModel):
    """Request model for delivery estimate calculation."""
    order_data: Dict[str, Any]


class OrderTimelineRequest(BaseModel):
    """Request model for order timeline generation."""
    order_data: Dict[str, Any]


class LangGraphOrderRequest(BaseModel):
    """Request model for LangGraph order processing."""
    message: str
    conversation_history: List[Dict[str, Any]] = []


@router.post("/extract-ids", response_model=OrderIdExtractionResponse)
async def extract_order_ids(request: OrderIdExtractionRequest):
    """
    Extract order IDs from natural language message.
    
    This endpoint integrates with the existing Python order status agent
    to provide order ID extraction capabilities to the TypeScript LangGraph agent.
    """
    try:
        # Convert conversation history to Message objects
        conversation_messages = []
        for msg_data in request.conversation_history:
            try:
                message = Message(
                    id=msg_data.get("id", ""),
                    role=MessageRole(msg_data.get("role", "user")),
                    content=msg_data.get("content", ""),
                    timestamp=msg_data.get("timestamp", ""),
                    metadata=msg_data.get("metadata", {})
                )
                conversation_messages.append(message)
            except Exception as e:
                # Skip invalid messages
                continue
        
        # Use the existing order status agent's extraction logic
        extraction_result = await order_status_agent.extract_order_ids(
            request.message, 
            conversation_messages
        )
        
        return OrderIdExtractionResponse(
            order_ids=extraction_result.order_ids,
            confidence=extraction_result.confidence,
            extraction_method=extraction_result.extraction_method,
            context=extraction_result.context
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Error extracting order IDs: {str(e)}"
        )


@router.get("/order/{order_id}")
async def get_order_data(order_id: str):
    """
    Fetch order data by order ID.
    
    This endpoint provides order data to the TypeScript LangGraph agent
    by leveraging the existing Python order status agent's data fetching logic.
    """
    try:
        order_data = await order_status_agent.fetch_order_data(order_id)
        
        if not order_data:
            raise HTTPException(
                status_code=404, 
                detail=f"Order {order_id} not found"
            )
        
        # Convert OrderData model to dict for JSON serialization
        return order_data.model_dump()
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Error fetching order data: {str(e)}"
        )


@router.post("/delivery-estimate")
async def calculate_delivery_estimate(request: DeliveryEstimateRequest):
    """
    Calculate delivery estimate for an order.
    
    This endpoint provides delivery estimation capabilities to the TypeScript
    LangGraph agent using the existing Python order status agent logic.
    """
    try:
        # Convert dict back to OrderData model
        from app.models import OrderData, OrderItem, Address, OrderStatus
        
        order_dict = request.order_data
        
        # Parse order items
        items = []
        for item_data in order_dict.get("items", []):
            item = OrderItem(
                product_id=item_data["product_id"],
                name=item_data["name"],
                sku=item_data["sku"],
                quantity=item_data["quantity"],
                price=item_data["price"],
                variant=item_data.get("variant"),
                image=item_data.get("image")
            )
            items.append(item)
        
        # Parse addresses
        shipping_address = Address(**order_dict["shipping_address"])
        billing_address = Address(**order_dict["billing_address"])
        
        # Create OrderData object
        order_data = OrderData(
            id=order_dict["id"],
            customer_id=order_dict["customer_id"],
            status=OrderStatus(order_dict["status"]),
            items=items,
            subtotal=order_dict["subtotal"],
            tax=order_dict["tax"],
            shipping=order_dict["shipping"],
            total=order_dict["total"],
            shipping_address=shipping_address,
            billing_address=billing_address,
            tracking_number=order_dict.get("tracking_number"),
            estimated_delivery=order_dict.get("estimated_delivery"),
            created_at=order_dict["created_at"],
            updated_at=order_dict["updated_at"]
        )
        
        # Calculate delivery estimate using existing logic
        delivery_estimate = order_status_agent.calculate_delivery_estimate(order_data)
        
        return {
            "estimated_date": delivery_estimate.estimated_date.isoformat() if delivery_estimate.estimated_date else None,
            "confidence": delivery_estimate.confidence,
            "factors": delivery_estimate.factors,
            "business_days": delivery_estimate.business_days
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Error calculating delivery estimate: {str(e)}"
        )


@router.post("/timeline")
async def generate_order_timeline(request: OrderTimelineRequest):
    """
    Generate order timeline events.
    
    This endpoint provides order timeline generation capabilities to the TypeScript
    LangGraph agent using the existing Python order status agent logic.
    """
    try:
        # Convert dict back to OrderData model (same logic as delivery estimate)
        from app.models import OrderData, OrderItem, Address, OrderStatus
        
        order_dict = request.order_data
        
        # Parse order items
        items = []
        for item_data in order_dict.get("items", []):
            item = OrderItem(
                product_id=item_data["product_id"],
                name=item_data["name"],
                sku=item_data["sku"],
                quantity=item_data["quantity"],
                price=item_data["price"],
                variant=item_data.get("variant"),
                image=item_data.get("image")
            )
            items.append(item)
        
        # Parse addresses
        shipping_address = Address(**order_dict["shipping_address"])
        billing_address = Address(**order_dict["billing_address"])
        
        # Create OrderData object
        order_data = OrderData(
            id=order_dict["id"],
            customer_id=order_dict["customer_id"],
            status=OrderStatus(order_dict["status"]),
            items=items,
            subtotal=order_dict["subtotal"],
            tax=order_dict["tax"],
            shipping=order_dict["shipping"],
            total=order_dict["total"],
            shipping_address=shipping_address,
            billing_address=billing_address,
            tracking_number=order_dict.get("tracking_number"),
            estimated_delivery=order_dict.get("estimated_delivery"),
            created_at=order_dict["created_at"],
            updated_at=order_dict["updated_at"]
        )
        
        # Generate timeline using existing logic
        timeline = order_status_agent.generate_order_timeline(order_data)
        
        return timeline
        
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Error generating order timeline: {str(e)}"
        )


@router.post("/langgraph-process")
async def process_order_with_langgraph(request: LangGraphOrderRequest):
    """
    Process order query using Python LangGraph agent with generative UI.
    
    This endpoint uses LangGraph orchestration in Python to handle the complete
    order status workflow including UI component generation.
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
        
        # Process with LangGraph agent
        result = await langgraph_order_agent.process_order_query(
            request.message,
            conversation_messages
        )
        
        return result
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing order query with LangGraph: {str(e)}"
        )


@router.get("/health")
async def health_check():
    """Health check endpoint for the order status agent API."""
    return {
        "status": "healthy",
        "service": "order_status_agent_api",
        "version": "1.0.0",
        "langgraph_enabled": True
    }