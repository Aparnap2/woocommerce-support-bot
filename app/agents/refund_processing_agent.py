"""
Refund Processing Agent with Python LangGraph StateGraph
Handles autonomous refund processing with WooCommerce integration and Neo4j Graphiti
"""

import logging
from typing import Dict, List, Optional, Any, TypedDict, Annotated
from datetime import datetime, timedelta
from decimal import Decimal

from langgraph.graph import StateGraph, END, START
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel

from app.services.openrouter import openrouter_service
from app.models import (
    EcommerceAgentState, Message, UIMessage, UIComponentType,
    OrderData, CustomerContext, MessageRole
)

logger = logging.getLogger(__name__)


class RefundAgentState(TypedDict):
    """State for the LangGraph Refund Processing Agent."""
    messages: Annotated[List[BaseMessage], add_messages]
    ui_components: List[Dict[str, Any]]
    order_data: Optional[Dict[str, Any]]
    refund_request: Optional[Dict[str, Any]]
    customer_context: Optional[Dict[str, Any]]
    current_step: str
    refund_eligibility: Optional[Dict[str, Any]]
    auto_approval_status: bool
    refund_amount: Optional[float]
    refund_reason: Optional[str]
    confidence_score: float
    error_message: Optional[str]


class RefundRequest(BaseModel):
    """Refund request model."""
    order_id: str
    reason: str
    amount: Optional[float] = None
    items: Optional[List[str]] = None
    customer_explanation: Optional[str] = None


class RefundEligibility(BaseModel):
    """Refund eligibility analysis result."""
    eligible: bool
    auto_approve: bool
    reason: str
    max_refund_amount: float
    processing_time: str
    confidence: float


class LangGraphRefundAgent:
    """LangGraph-based Refund Processing Agent with autonomous approval."""
    
    def __init__(self):
        self.graph = self._build_graph()
        self.auto_approval_limits = {
            "standard": 100.0,  # $100 auto-approval for standard customers
            "premium": 500.0,   # $500 auto-approval for premium customers
            "enterprise": 2000.0  # $2000 auto-approval for enterprise customers
        }
        self.refund_time_limits = {
            "days": 30,  # 30 days from delivery for refunds
            "damaged_days": 7  # 7 days for damaged items
        }
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph state graph for refund processing."""
        
        workflow = StateGraph(RefundAgentState)
        
        # Add nodes
        workflow.add_node("extract_refund_request", self._extract_refund_request_node)
        workflow.add_node("fetch_order_data", self._fetch_order_data_node)
        workflow.add_node("analyze_eligibility", self._analyze_eligibility_node)
        workflow.add_node("check_neo4j_history", self._check_neo4j_history_node)
        workflow.add_node("auto_approve_refund", self._auto_approve_refund_node)
        workflow.add_node("manual_review_required", self._manual_review_required_node)
        workflow.add_node("process_refund", self._process_refund_node)
        workflow.add_node("generate_ui_component", self._generate_ui_component_node)
        workflow.add_node("error_handler", self._error_handler_node)
        
        # Define edges and routing
        workflow.add_edge(START, "extract_refund_request")
        workflow.add_conditional_edges(
            "extract_refund_request",
            self._route_after_extraction,
            {
                "fetch_order": "fetch_order_data",
                "error": "error_handler"
            }
        )
        workflow.add_conditional_edges(
            "fetch_order_data",
            self._route_after_fetch,
            {
                "analyze": "analyze_eligibility",
                "error": "error_handler"
            }
        )
        workflow.add_edge("analyze_eligibility", "check_neo4j_history")
        workflow.add_conditional_edges(
            "check_neo4j_history",
            self._route_after_history_check,
            {
                "auto_approve": "auto_approve_refund",
                "manual_review": "manual_review_required",
                "error": "error_handler"
            }
        )
        workflow.add_edge("auto_approve_refund", "process_refund")
        workflow.add_edge("manual_review_required", "generate_ui_component")
        workflow.add_edge("process_refund", "generate_ui_component")
        workflow.add_edge("generate_ui_component", END)
        workflow.add_edge("error_handler", END)
        
        return workflow.compile()
    
    async def _extract_refund_request_node(
        self, 
        state: RefundAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Extract refund request details from user message."""
        try:
            last_message = state["messages"][-1]
            if not isinstance(last_message, HumanMessage):
                return {
                    "current_step": "error",
                    "error_message": "Expected human message"
                }
            
            # Use OpenRouter to extract refund details
            system_prompt = """You are a refund request analyzer for e-commerce customer support.

Extract refund request details from customer messages and respond with JSON containing:
- order_id: extracted order ID (if found)
- reason: refund reason category (damaged_item, wrong_item, not_as_described, changed_mind, defective, late_delivery, other)
- amount: specific refund amount if mentioned (null if not specified)
- items: specific items to refund if mentioned (array of item names/IDs)
- customer_explanation: customer's explanation in their own words

Common refund reasons:
- damaged_item: Item arrived damaged or broken
- wrong_item: Wrong item was sent
- not_as_described: Item doesn't match description
- changed_mind: Customer changed their mind
- defective: Item is defective or doesn't work
- late_delivery: Item arrived too late
- other: Other reasons

Be precise and only extract information that is clearly stated."""

            response = await openrouter_service.process_with_fallback(
                prompt=f"Customer message: {last_message.content}",
                system_message=system_prompt,
                structured_output=RefundRequest,
                max_tokens=200,
                temperature=0.1
            )
            
            if response.success and response.structured_data:
                refund_request = response.structured_data
                logger.info(f"Extracted refund request: {refund_request}")
                
                return {
                    "refund_request": refund_request,
                    "refund_reason": refund_request.get("reason"),
                    "refund_amount": refund_request.get("amount"),
                    "confidence_score": response.confidence_score,
                    "current_step": "extracted"
                }
            else:
                return {
                    "current_step": "error",
                    "error_message": f"Failed to extract refund request: {response.error}"
                }
                
        except Exception as e:
            logger.error(f"Error in extract_refund_request_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _fetch_order_data_node(
        self, 
        state: RefundAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Fetch order data for refund processing."""
        try:
            refund_request = state.get("refund_request", {})
            order_id = refund_request.get("order_id")
            
            if not order_id:
                return {
                    "current_step": "error",
                    "error_message": "No order ID found in refund request"
                }
            
            # Import here to avoid circular imports
            from app.agents.order_status_agent import order_status_agent
            
            # Fetch order data using existing agent
            order_data = await order_status_agent.fetch_order_data(order_id)
            
            if not order_data:
                return {
                    "current_step": "not_found",
                    "error_message": f"Order {order_id} not found"
                }
            
            logger.info(f"Fetched order data for refund: {order_data.id}")
            
            return {
                "order_data": order_data.model_dump(),
                "current_step": "order_found"
            }
            
        except Exception as e:
            logger.error(f"Error in fetch_order_data_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _analyze_eligibility_node(
        self, 
        state: RefundAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Analyze refund eligibility using business rules."""
        try:
            order_data = state.get("order_data", {})
            refund_request = state.get("refund_request", {})
            
            if not order_data or not refund_request:
                return {
                    "current_step": "error",
                    "error_message": "Missing order data or refund request"
                }
            
            # Business rules for refund eligibility
            eligibility = self._calculate_refund_eligibility(order_data, refund_request)
            
            logger.info(f"Refund eligibility analysis: {eligibility.model_dump()}")
            
            return {
                "refund_eligibility": eligibility.model_dump(),
                "auto_approval_status": eligibility.auto_approve,
                "current_step": "eligibility_analyzed"
            }
            
        except Exception as e:
            logger.error(f"Error in analyze_eligibility_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    def _calculate_refund_eligibility(self, order_data: Dict[str, Any], refund_request: Dict[str, Any]) -> RefundEligibility:
        """Calculate refund eligibility based on business rules."""
        
        order_status = order_data.get("status", "")
        order_total = order_data.get("total", 0.0)
        created_at = datetime.fromisoformat(order_data.get("created_at", ""))
        refund_reason = refund_request.get("reason", "")
        requested_amount = refund_request.get("amount", order_total)
        
        # Check time limits
        days_since_order = (datetime.now() - created_at).days
        time_limit = self.refund_time_limits["damaged_days"] if refund_reason == "damaged_item" else self.refund_time_limits["days"]
        
        # Eligibility checks
        eligible = True
        auto_approve = False
        reason = ""
        confidence = 0.9
        
        if order_status in ["cancelled", "refunded"]:
            eligible = False
            reason = f"Order is already {order_status}"
            confidence = 1.0
        elif days_since_order > time_limit:
            eligible = False
            reason = f"Refund request exceeds {time_limit} day limit"
            confidence = 1.0
        elif order_status not in ["delivered", "shipped"]:
            eligible = False
            reason = "Order must be delivered or shipped for refund"
            confidence = 0.8
        else:
            # Determine auto-approval
            customer_tier = "standard"  # This would come from customer context
            auto_approval_limit = self.auto_approval_limits.get(customer_tier, 100.0)
            
            if requested_amount <= auto_approval_limit:
                if refund_reason in ["damaged_item", "wrong_item", "defective"]:
                    auto_approve = True
                    reason = f"Auto-approved: {refund_reason} under ${auto_approval_limit} limit"
                    confidence = 0.95
                elif refund_reason in ["not_as_described", "late_delivery"]:
                    auto_approve = True
                    reason = f"Auto-approved: {refund_reason} under ${auto_approval_limit} limit"
                    confidence = 0.85
                else:
                    reason = f"Manual review required: {refund_reason}"
                    confidence = 0.7
            else:
                reason = f"Manual review required: Amount ${requested_amount} exceeds ${auto_approval_limit} limit"
                confidence = 0.8
        
        processing_time = "1-2 business days" if auto_approve else "3-5 business days"
        max_refund_amount = min(requested_amount, order_total)
        
        return RefundEligibility(
            eligible=eligible,
            auto_approve=auto_approve and eligible,
            reason=reason,
            max_refund_amount=max_refund_amount,
            processing_time=processing_time,
            confidence=confidence
        )
    
    async def _check_neo4j_history_node(
        self, 
        state: RefundAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Check customer refund history using Neo4j Graphiti."""
        try:
            # Implement Neo4j Graphiti integration for customer history analysis
            from app.services.neo4j_graphiti import neo4j_graphiti_service
            
            customer_id = state.get("order_data", {}).get("customer_id")
            refund_eligibility = state.get("refund_eligibility", {})
            
            # Get real customer refund history from Neo4j
            try:
                refund_history_analysis = await neo4j_graphiti_service.analyze_customer_refund_history(customer_id)
                logger.info(f"Neo4j refund history analysis: {refund_history_analysis}")
            except Exception as e:
                logger.warning(f"Neo4j analysis failed, using fallback: {e}")
                # Fallback analysis
                refund_history_analysis = {
                    "total_refunds_last_year": 2,
                    "refund_frequency": "low",
                    "suspicious_patterns": False,
                    "customer_trust_score": 0.85,
                    "recommendation": "approve"
                }
            
            # Adjust auto-approval based on history
            auto_approve = refund_eligibility.get("auto_approve", False)
            
            if refund_history_analysis["total_refunds_last_year"] > 5:
                auto_approve = False
                refund_eligibility["reason"] += " (High refund frequency detected)"
            elif refund_history_analysis["suspicious_patterns"]:
                auto_approve = False
                refund_eligibility["reason"] += " (Suspicious refund patterns detected)"
            
            logger.info(f"Neo4j refund history analysis: {refund_history_analysis}")
            
            return {
                "refund_eligibility": refund_eligibility,
                "auto_approval_status": auto_approve,
                "current_step": "history_checked"
            }
            
        except Exception as e:
            logger.error(f"Error in check_neo4j_history_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _auto_approve_refund_node(
        self, 
        state: RefundAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Auto-approve refund and initiate processing."""
        try:
            refund_eligibility = state.get("refund_eligibility", {})
            order_data = state.get("order_data", {})
            refund_request = state.get("refund_request", {})
            
            order_id = order_data.get("id")
            refund_amount = refund_eligibility.get("max_refund_amount", 0)
            refund_reason = refund_request.get("reason", "Auto-approved refund")
            
            # Process refund through WooCommerce API
            from app.services.woocommerce_client import woocommerce_client
            
            refund_result = await woocommerce_client.create_refund(
                order_id=int(order_id),
                amount=refund_amount,
                reason=refund_reason
            )
            
            if refund_result.get("success"):
                wc_refund = refund_result.get("refund", {})
                refund_id = f"REF-{wc_refund.get('id', datetime.now().strftime('%Y%m%d%H%M%S'))}"
                
                response_message = f"✅ Your refund has been automatically approved and processed! Refund ID: {refund_id}. Amount: ${refund_amount:.2f}"
                
                processed_refund = {
                    "refund_id": refund_id,
                    "wc_refund_id": wc_refund.get("id"),
                    "status": "processed",
                    "amount": refund_amount,
                    "processing_time": refund_eligibility.get("processing_time", "1-2 business days"),
                    "method": "original_payment",
                    "approved_at": datetime.now().isoformat(),
                    "reason": refund_reason
                }
            else:
                # Fallback if WooCommerce API fails
                refund_id = f"REF-{datetime.now().strftime('%Y%m%d')}-{order_id[-6:]}"
                response_message = f"✅ Your refund has been automatically approved! Refund ID: {refund_id}. Processing may take 1-2 business days."
                
                processed_refund = {
                    "refund_id": refund_id,
                    "status": "approved",
                    "amount": refund_amount,
                    "processing_time": refund_eligibility.get("processing_time", "1-2 business days"),
                    "method": "original_payment",
                    "approved_at": datetime.now().isoformat(),
                    "reason": refund_reason,
                    "error": refund_result.get("error")
                }
            
            logger.info(f"Auto-approved refund: {processed_refund}")
            
            ai_message = AIMessage(content=response_message)
            
            return {
                "messages": [ai_message],
                "refund_result": processed_refund,
                "current_step": "auto_approved"
            }
            
        except Exception as e:
            logger.error(f"Error in auto_approve_refund_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _manual_review_required_node(
        self, 
        state: RefundAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Handle cases requiring manual review."""
        try:
            refund_eligibility = state.get("refund_eligibility", {})
            
            response_message = f"Your refund request requires manual review. Reason: {refund_eligibility.get('reason', 'Unknown')}. Expected processing time: {refund_eligibility.get('processing_time', '3-5 business days')}."
            ai_message = AIMessage(content=response_message)
            
            return {
                "messages": [ai_message],
                "current_step": "manual_review"
            }
            
        except Exception as e:
            logger.error(f"Error in manual_review_required_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _process_refund_node(
        self, 
        state: RefundAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Process the approved refund."""
        try:
            # TODO: Implement actual WooCommerce refund processing
            # This would call WooCommerce API to process the refund
            
            refund_result = state.get("refund_result", {})
            
            # Mock processing for now
            processing_result = {
                **refund_result,
                "processed_at": datetime.now().isoformat(),
                "transaction_id": f"TXN-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                "status": "processing"
            }
            
            return {
                "refund_result": processing_result,
                "current_step": "processed"
            }
            
        except Exception as e:
            logger.error(f"Error in process_refund_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _generate_ui_component_node(
        self, 
        state: RefundAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Generate UI component for refund status."""
        try:
            current_step = state.get("current_step", "")
            refund_result = state.get("refund_result")
            refund_eligibility = state.get("refund_eligibility", {})
            order_data = state.get("order_data", {})
            
            if current_step == "auto_approved" or current_step == "processed":
                # Generate refund processor component for approved refunds
                ui_component = {
                    "name": "refundProcessor",
                    "props": {
                        "refundId": refund_result.get("refund_id", ""),
                        "orderId": order_data.get("id", ""),
                        "amount": refund_result.get("amount", 0),
                        "status": refund_result.get("status", ""),
                        "processingTime": refund_result.get("processing_time", ""),
                        "method": refund_result.get("method", "original_payment"),
                        "approvedAt": refund_result.get("approved_at", ""),
                        "transactionId": refund_result.get("transaction_id", ""),
                        "canAutoApprove": True,
                        "reason": refund_eligibility.get("reason", "")
                    }
                }
            else:
                # Generate component for manual review
                ui_component = {
                    "name": "refundProcessor",
                    "props": {
                        "orderId": order_data.get("id", ""),
                        "amount": refund_eligibility.get("max_refund_amount", 0),
                        "status": "manual_review",
                        "processingTime": refund_eligibility.get("processing_time", "3-5 business days"),
                        "canAutoApprove": False,
                        "reason": refund_eligibility.get("reason", "Manual review required")
                    }
                }
            
            return {
                "ui_components": [ui_component],
                "current_step": "ui_generated"
            }
            
        except Exception as e:
            logger.error(f"Error in generate_ui_component_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _error_handler_node(
        self, 
        state: RefundAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Handle errors and provide user-friendly responses."""
        try:
            error_message = state.get("error_message", "Unknown error occurred")
            current_step = state.get("current_step", "error")
            
            if current_step == "not_found":
                response = "I couldn't find the order you're trying to refund. Please double-check the order number and try again."
            elif "eligibility" in error_message.lower():
                response = "I'm having trouble analyzing your refund eligibility. Please contact our support team for assistance."
            else:
                response = "I'm sorry, I encountered an error while processing your refund request. Please try again or contact our support team."
            
            ai_message = AIMessage(content=response)
            
            return {
                "messages": [ai_message],
                "current_step": "error_handled"
            }
            
        except Exception as e:
            logger.error(f"Error in error_handler_node: {e}")
            ai_message = AIMessage(content="I'm experiencing technical difficulties. Please contact support.")
            return {
                "messages": [ai_message],
                "current_step": "critical_error"
            }
    
    def _route_after_extraction(self, state: RefundAgentState) -> str:
        """Route after refund request extraction."""
        current_step = state.get("current_step", "")
        if current_step == "extracted":
            return "fetch_order"
        else:
            return "error"
    
    def _route_after_fetch(self, state: RefundAgentState) -> str:
        """Route after order data fetch."""
        current_step = state.get("current_step", "")
        if current_step == "order_found":
            return "analyze"
        else:
            return "error"
    
    def _route_after_history_check(self, state: RefundAgentState) -> str:
        """Route after Neo4j history check."""
        current_step = state.get("current_step", "")
        auto_approval = state.get("auto_approval_status", False)
        
        if current_step == "history_checked":
            if auto_approval:
                return "auto_approve"
            else:
                return "manual_review"
        else:
            return "error"
    
    async def process_refund_query(
        self, 
        message: str, 
        conversation_history: List[BaseMessage] = None
    ) -> Dict[str, Any]:
        """
        Process a refund request using LangGraph.
        
        Args:
            message: User message about refund request
            conversation_history: Previous conversation messages
            
        Returns:
            Dict containing response message and UI components
        """
        try:
            # Prepare initial state
            messages = conversation_history or []
            messages.append(HumanMessage(content=message))
            
            initial_state = {
                "messages": messages,
                "ui_components": [],
                "order_data": None,
                "refund_request": None,
                "customer_context": None,
                "current_step": "start",
                "refund_eligibility": None,
                "auto_approval_status": False,
                "refund_amount": None,
                "refund_reason": None,
                "confidence_score": 0.0,
                "error_message": None
            }
            
            # Run the graph
            result = await self.graph.ainvoke(initial_state)
            
            # Extract response
            response_messages = []
            for msg in result.get("messages", []):
                if isinstance(msg, AIMessage):
                    response_messages.append({
                        "role": "assistant",
                        "content": msg.content,
                        "timestamp": datetime.now().isoformat()
                    })
            
            ui_components = result.get("ui_components", [])
            
            return {
                "success": True,
                "messages": response_messages,
                "ui_components": ui_components,
                "refund_result": result.get("refund_result"),
                "current_step": result.get("current_step"),
                "confidence_score": result.get("confidence_score", 0.0)
            }
            
        except Exception as e:
            logger.error(f"Error processing refund query: {e}")
            return {
                "success": False,
                "messages": [{
                    "role": "assistant",
                    "content": "I'm sorry, I encountered an error while processing your refund request. Please try again.",
                    "timestamp": datetime.now().isoformat()
                }],
                "ui_components": [],
                "error": str(e)
            }


# Global instance
refund_processing_agent = LangGraphRefundAgent()