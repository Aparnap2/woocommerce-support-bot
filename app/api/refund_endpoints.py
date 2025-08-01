"""
API endpoints for Refund Processing Agent with Python LangGraph.
"""

from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from langchain_core.messages import HumanMessage, AIMessage

from app.agents.refund_processing_agent import refund_processing_agent
from app.models import CustomerContext

router = APIRouter(prefix="/api/agents/refund", tags=["Refund Processing Agent"])


class RefundProcessingRequest(BaseModel):
    """Request model for LangGraph refund processing."""
    message: str
    conversation_history: List[Dict[str, Any]] = []
    customer_context: Optional[Dict[str, Any]] = None


@router.post("/process")
async def process_refund_with_langgraph(request: RefundProcessingRequest):
    """
    Process refund request using Python LangGraph agent with autonomous approval.
    
    This endpoint uses LangGraph orchestration to handle the complete
    refund workflow including eligibility analysis, Neo4j history check,
    and UI component generation.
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
        
        # Process with LangGraph refund agent
        result = await refund_processing_agent.process_refund_query(
            request.message,
            conversation_messages
        )
        
        return result
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing refund request with LangGraph: {str(e)}"
        )


@router.get("/eligibility/{order_id}")
async def check_refund_eligibility(order_id: str):
    """
    Check refund eligibility for a specific order.
    
    This endpoint provides quick eligibility checking without full processing.
    """
    try:
        # Import here to avoid circular imports
        from app.agents.order_status_agent import order_status_agent
        
        # Fetch order data
        order_data = await order_status_agent.fetch_order_data(order_id)
        
        if not order_data:
            raise HTTPException(
                status_code=404,
                detail=f"Order {order_id} not found"
            )
        
        # Mock refund request for eligibility check
        mock_refund_request = {
            "order_id": order_id,
            "reason": "general",
            "amount": order_data.total
        }
        
        # Calculate eligibility using refund agent's logic
        eligibility = refund_processing_agent._calculate_refund_eligibility(
            order_data.model_dump(), 
            mock_refund_request
        )
        
        return eligibility.model_dump()
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error checking refund eligibility: {str(e)}"
        )


@router.get("/history/{customer_id}")
async def get_refund_history(customer_id: str):
    """
    Get customer refund history using Neo4j Graphiti insights.
    
    This endpoint provides refund patterns and history for risk assessment.
    """
    try:
        # TODO: Implement actual Neo4j Graphiti integration
        # Mock refund history for now
        refund_history = {
            "customer_id": customer_id,
            "total_refunds_last_year": 2,
            "total_refund_amount": 156.78,
            "refund_frequency": "low",
            "common_reasons": ["damaged_item", "wrong_item"],
            "suspicious_patterns": False,
            "customer_trust_score": 0.85,
            "last_refund_date": "2024-01-15",
            "recommendation": "approve"
        }
        
        return refund_history
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching refund history: {str(e)}"
        )


@router.get("/health")
async def health_check():
    """Health check endpoint for the refund processing agent API."""
    return {
        "status": "healthy",
        "service": "refund_processing_agent_api",
        "version": "1.0.0",
        "langgraph_enabled": True,
        "neo4j_integration": "planned"
    }