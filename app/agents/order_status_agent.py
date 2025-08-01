"""
Order Status Agent - Python Implementation with WooCommerce Integration
Handles order status queries, tracking, and delivery estimates
"""

import logging
import re
from typing import Dict, List, Optional, Any, TypedDict, Annotated
from datetime import datetime, timedelta
import json

from langgraph.graph import StateGraph, END, START
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel

from app.services.openrouter import openrouter_service
from app.services.woocommerce_client import woocommerce_client
from app.models import (
    EcommerceAgentState, Message, UIMessage, UIComponentType,
    OrderData, CustomerContext, MessageRole, OrderStatus, OrderItem, Address
)
from app.models.woocommerce_models import WooCommerceOrder

logger = logging.getLogger(__name__)


class OrderAgentState(TypedDict):
    """State for the LangGraph Order Status Agent."""
    messages: Annotated[List[BaseMessage], add_messages]
    ui_components: List[Dict[str, Any]]
    order_data: Optional[Dict[str, Any]]
    customer_context: Optional[Dict[str, Any]]
    current_step: str
    extracted_order_ids: List[str]
    confidence_score: float
    error_message: Optional[str]


class UIComponent(BaseModel):
    """UI Component model for generative UI."""
    name: str
    props: Dict[str, Any]
    metadata: Dict[str, Any] = {}


class LangGraphOrderAgent:
    """LangGraph-based Order Status Agent with generative UI."""
    
    def __init__(self):
        self.graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph state graph for order processing."""
        
        # Define the workflow
        workflow = StateGraph(OrderAgentState)
        
        # Add nodes
        workflow.add_node("extract_order_id", self._extract_order_id_node)
        workflow.add_node("fetch_order_data", self._fetch_order_data_node)
        workflow.add_node("generate_ui_component", self._generate_ui_component_node)
        workflow.add_node("handle_tracking_request", self._handle_tracking_request_node)
        workflow.add_node("error_handler", self._error_handler_node)
        
        # Define edges and routing
        workflow.add_edge(START, "extract_order_id")
        workflow.add_conditional_edges(
            "extract_order_id",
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
                "generate_ui": "generate_ui_component",
                "tracking": "handle_tracking_request",
                "error": "error_handler"
            }
        )
        workflow.add_edge("generate_ui_component", END)
        workflow.add_edge("handle_tracking_request", END)
        workflow.add_edge("error_handler", END)
        
        return workflow.compile()
    
    async def _extract_order_id_node(
        self, 
        state: OrderAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Extract order IDs from the user message."""
        try:
            last_message = state["messages"][-1]
            if not isinstance(last_message, HumanMessage):
                return {
                    "current_step": "error",
                    "error_message": "Expected human message"
                }
            
            # Convert to our Message format for existing agent
            messages = []
            for msg in state["messages"][:-1]:  # Exclude current message
                if isinstance(msg, HumanMessage):
                    role = MessageRole.USER
                elif isinstance(msg, AIMessage):
                    role = MessageRole.ASSISTANT
                else:
                    continue
                    
                messages.append(Message(
                    id=str(msg.id) if hasattr(msg, 'id') else "",
                    role=role,
                    content=msg.content,
                    timestamp=datetime.now().isoformat(),
                    metadata={}
                ))
            
            # Use existing order status agent for extraction
            extraction_result = await order_status_agent.extract_order_ids(
                last_message.content, 
                messages
            )
            
            logger.info(f"Extracted order IDs: {extraction_result.order_ids}")
            
            return {
                "extracted_order_ids": extraction_result.order_ids,
                "confidence_score": extraction_result.confidence,
                "current_step": "extracted" if extraction_result.order_ids else "no_ids"
            }
            
        except Exception as e:
            logger.error(f"Error in extract_order_id_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _fetch_order_data_node(
        self, 
        state: OrderAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Fetch order data for extracted order IDs."""
        try:
            order_ids = state.get("extracted_order_ids", [])
            if not order_ids:
                return {
                    "current_step": "error",
                    "error_message": "No order IDs to fetch"
                }
            
            # Try to fetch order data for each ID
            order_data = None
            for order_id in order_ids:
                order_data = await order_status_agent.fetch_order_data(order_id)
                if order_data:
                    break
            
            if not order_data:
                return {
                    "current_step": "not_found",
                    "error_message": f"Order(s) {', '.join(order_ids)} not found"
                }
            
            logger.info(f"Fetched order data for: {order_data.id}")
            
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
    
    async def _generate_ui_component_node(
        self, 
        state: OrderAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Generate UI components for the order status."""
        try:
            order_data_dict = state.get("order_data")
            if not order_data_dict:
                return {
                    "current_step": "error",
                    "error_message": "No order data available for UI generation"
                }
            
            # Convert back to OrderData model
            from app.models import OrderData, OrderItem, Address, OrderStatus
            
            # Parse order items
            items = []
            for item_data in order_data_dict.get("items", []):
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
            shipping_address = Address(**order_data_dict["shipping_address"])
            billing_address = Address(**order_data_dict["billing_address"])
            
            # Create OrderData object
            order_data = OrderData(
                id=order_data_dict["id"],
                customer_id=order_data_dict["customer_id"],
                status=OrderStatus(order_data_dict["status"]),
                items=items,
                subtotal=order_data_dict["subtotal"],
                tax=order_data_dict["tax"],
                shipping=order_data_dict["shipping"],
                total=order_data_dict["total"],
                shipping_address=shipping_address,
                billing_address=billing_address,
                tracking_number=order_data_dict.get("tracking_number"),
                estimated_delivery=order_data_dict.get("estimated_delivery"),
                created_at=order_data_dict["created_at"],
                updated_at=order_data_dict["updated_at"]
            )
            
            # Calculate delivery estimate
            delivery_estimate = order_status_agent.calculate_delivery_estimate(order_data)
            
            # Generate timeline
            timeline = order_status_agent.generate_order_timeline(order_data)
            
            # Generate UI component using existing logic
            ui_component = order_status_agent.generate_order_status_component(
                order_data, 
                delivery_estimate
            )
            
            # Add timeline to component props
            ui_component.props["timeline"] = timeline
            
            # Create response message
            status_messages = {
                "delivered": "🎉 Your order has been delivered!",
                "shipped": f"📦 Your order is on its way!{' Tracking: ' + order_data.tracking_number if order_data.tracking_number else ''}",
                "processing": "⚙️ Your order is being processed and will ship soon!",
                "pending": "⏳ Your order is confirmed and will be processed shortly.",
                "cancelled": "❌ This order has been cancelled.",
                "refunded": "💰 This order has been refunded."
            }
            
            response_message = f"I found your order {order_data.id}! Here's the current status: {status_messages.get(order_data.status.value, '')}"
            
            # Add AI response message
            ai_message = AIMessage(content=response_message)
            
            return {
                "messages": [ai_message],
                "ui_components": [ui_component.model_dump()],
                "current_step": "completed"
            }
            
        except Exception as e:
            logger.error(f"Error in generate_ui_component_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _handle_tracking_request_node(
        self, 
        state: OrderAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Handle tracking-specific requests."""
        try:
            order_data_dict = state.get("order_data")
            if not order_data_dict:
                return {
                    "current_step": "error",
                    "error_message": "No order data available for tracking"
                }
            
            tracking_number = order_data_dict.get("tracking_number")
            if not tracking_number:
                response_message = f"Order {order_data_dict['id']} doesn't have a tracking number yet. This usually means it's still being processed."
                ai_message = AIMessage(content=response_message)
                return {
                    "messages": [ai_message],
                    "current_step": "no_tracking"
                }
            
            # Generate tracking UI component
            tracking_component = UIComponent(
                name="shippingTracker",
                props={
                    "trackingNumber": tracking_number,
                    "carrier": "UPS",  # This would be determined from tracking number
                    "status": "Out for delivery",
                    "location": "Local delivery facility",
                    "estimatedDelivery": order_data_dict.get("estimated_delivery"),
                    "trackingEvents": [
                        {
                            "date": datetime.now().isoformat(),
                            "location": "Distribution Center",
                            "status": "Package received",
                            "description": "Package received at distribution center"
                        },
                        {
                            "date": datetime.now().isoformat(),
                            "location": "In Transit",
                            "status": "Out for delivery",
                            "description": "Package is out for delivery"
                        }
                    ]
                }
            )
            
            response_message = f"Here's the latest tracking information for your order {order_data_dict['id']}:"
            ai_message = AIMessage(content=response_message)
            
            return {
                "messages": [ai_message],
                "ui_components": [tracking_component.model_dump()],
                "current_step": "tracking_completed"
            }
            
        except Exception as e:
            logger.error(f"Error in handle_tracking_request_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _error_handler_node(
        self, 
        state: OrderAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Handle errors and provide user-friendly responses."""
        try:
            error_message = state.get("error_message", "Unknown error occurred")
            current_step = state.get("current_step", "error")
            
            if current_step == "no_ids":
                response = "I'd be happy to help you check your order status! Could you please provide your order number? It usually starts with letters like 'ORD' or 'WC' followed by numbers."
            elif current_step == "not_found":
                response = f"I couldn't find the order you're looking for. Please double-check the order number and try again. You can find your order number in your email confirmation."
            else:
                response = "I'm sorry, I encountered an error while checking your order status. Please try again or contact our support team for assistance."
            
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
    
    def _route_after_extraction(self, state: OrderAgentState) -> str:
        """Route after order ID extraction."""
        current_step = state.get("current_step", "")
        if current_step == "extracted":
            return "fetch_order"
        else:
            return "error"
    
    def _route_after_fetch(self, state: OrderAgentState) -> str:
        """Route after order data fetch."""
        current_step = state.get("current_step", "")
        last_message = state["messages"][-1] if state["messages"] else None
        
        if current_step == "order_found":
            # Check if this is a tracking request
            if (last_message and 
                isinstance(last_message, HumanMessage) and 
                any(word in last_message.content.lower() for word in ["track", "tracking", "package", "shipment"])):
                return "tracking"
            else:
                return "generate_ui"
        else:
            return "error"
    
    async def process_order_query(
        self, 
        message: str, 
        conversation_history: List[BaseMessage] = None
    ) -> Dict[str, Any]:
        """
        Process an order status query using LangGraph.
        
        Args:
            message: User message about order status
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
                "customer_context": None,
                "current_step": "start",
                "extracted_order_ids": [],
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
                "order_data": result.get("order_data"),
                "current_step": result.get("current_step"),
                "confidence_score": result.get("confidence_score", 0.0)
            }
            
        except Exception as e:
            logger.error(f"Error processing order query: {e}")
            return {
                "success": False,
                "messages": [{
                    "role": "assistant",
                    "content": "I'm sorry, I encountered an error while processing your request. Please try again.",
                    "timestamp": datetime.now().isoformat()
                }],
                "ui_components": [],
                "error": str(e)
            }


class OrderIdExtractionResult(BaseModel):
    """Result of order ID extraction."""
    order_ids: List[str]
    confidence: float
    extraction_method: str
    metadata: Dict[str, Any] = {}


class OrderStatusAgent:
    """Order Status Agent with WooCommerce integration."""
    
    def __init__(self):
        self.order_id_patterns = [
            r'\b(?:order|ord|wc)[-_#\s]*(\d{4,})\b',  # ORD123456, WC123456
            r'\b([A-Z]{2,4}\d{6,})\b',  # ABC123456
            r'\b(\d{8,})\b',  # 12345678
            r'\b([A-Z0-9]{8,})\b',  # Mixed alphanumeric
        ]
    
    def _pattern_extract_order_ids(self, message: str) -> OrderIdExtractionResult:
        """Extract order IDs using regex patterns."""
        order_ids = []
        confidence = 0.0
        
        message_upper = message.upper()
        
        for pattern in self.order_id_patterns:
            matches = re.findall(pattern, message_upper, re.IGNORECASE)
            for match in matches:
                if match not in order_ids:
                    order_ids.append(match)
        
        # Calculate confidence based on context
        if order_ids:
            context_words = ['order', 'ord', 'wc', 'tracking', 'shipment', 'purchase']
            context_score = sum(1 for word in context_words if word in message.lower())
            confidence = min(0.9, 0.6 + (context_score * 0.1))
        
        return OrderIdExtractionResult(
            order_ids=order_ids,
            confidence=confidence,
            extraction_method="pattern_matching"
        )
    
    async def extract_order_ids(self, message: str, conversation_history: List[Message] = None) -> OrderIdExtractionResult:
        """
        Extract order IDs from user message using multiple methods.
        
        Args:
            message: User message containing potential order IDs
            conversation_history: Previous conversation messages for context
            
        Returns:
            OrderIdExtractionResult with extracted IDs and confidence
        """
        try:
            # First try pattern matching
            pattern_result = self._pattern_extract_order_ids(message)
            
            if pattern_result.order_ids and pattern_result.confidence > 0.7:
                return pattern_result
            
            # If pattern matching fails or has low confidence, use LLM
            system_prompt = """You are an order ID extraction specialist for e-commerce customer support.

Extract order IDs from customer messages. Order IDs can be in various formats:
- ORD123456, WC123456 (with prefixes)
- 12345678 (numeric only, 6+ digits)
- ABC123456 (mixed alphanumeric)
- #123456 (with hash symbol)

Respond with JSON containing:
- order_ids: array of extracted order IDs (empty if none found)
- confidence: confidence score 0.0-1.0
- extraction_method: "llm_extraction"

Only extract clear order identifiers, not random numbers."""

            response = await openrouter_service.process_with_fallback(
                prompt=f"Customer message: {message}",
                system_message=system_prompt,
                structured_output=OrderIdExtractionResult,
                max_tokens=150,
                temperature=0.1
            )
            
            if response.success and response.structured_data:
                llm_result = response.structured_data
                
                # Combine results if both methods found IDs
                if pattern_result.order_ids:
                    combined_ids = list(set(pattern_result.order_ids + llm_result.get("order_ids", [])))
                    return OrderIdExtractionResult(
                        order_ids=combined_ids,
                        confidence=max(pattern_result.confidence, llm_result.get("confidence", 0.0)),
                        extraction_method="combined"
                    )
                
                return OrderIdExtractionResult(
                    order_ids=llm_result.get("order_ids", []),
                    confidence=llm_result.get("confidence", 0.0),
                    extraction_method="llm_extraction"
                )
            
            # Fallback to pattern result
            return pattern_result
            
        except Exception as e:
            logger.error(f"Error extracting order IDs: {e}")
            return OrderIdExtractionResult(
                order_ids=[],
                confidence=0.0,
                extraction_method="error"
            )
    
    async def fetch_order_data(self, order_id: str, authenticated_user_id: Optional[int] = None) -> Optional[OrderData]:
        """
        Fetch order data from WooCommerce API.
        
        Args:
            order_id: Order ID to fetch
            authenticated_user_id: WordPress user ID for access validation
            
        Returns:
            OrderData if found, None otherwise
        """
        try:
            # Try to parse order ID as integer for WooCommerce
            try:
                wc_order_id = int(order_id)
            except ValueError:
                # If not numeric, try to extract numeric part
                numeric_match = re.search(r'\d+', order_id)
                if numeric_match:
                    wc_order_id = int(numeric_match.group())
                else:
                    logger.warning(f"Could not parse order ID: {order_id}")
                    return None
            
            # Fetch from WooCommerce
            wc_order = await woocommerce_client.get_order(wc_order_id, authenticated_user_id)
            
            if not wc_order:
                logger.info(f"Order {order_id} not found in WooCommerce")
                return None
            
            # Convert WooCommerce order to our OrderData model
            order_data = self._convert_wc_order_to_order_data(wc_order)
            
            logger.info(f"Successfully fetched order {order_id} from WooCommerce")
            return order_data
            
        except Exception as e:
            logger.error(f"Error fetching order {order_id}: {e}")
            return None
    
    def _convert_wc_order_to_order_data(self, wc_order: WooCommerceOrder) -> OrderData:
        """Convert WooCommerce order to OrderData model."""
        
        # Convert line items to OrderItem
        items = []
        for line_item in wc_order.line_items:
            item = OrderItem(
                product_id=str(line_item.product_id),
                name=line_item.name,
                sku=line_item.sku or f"ITEM-{line_item.product_id}",
                quantity=line_item.quantity,
                price=float(line_item.price),
                variant=line_item.variation_id if line_item.variation_id > 0 else None,
                image=line_item.image.get("src") if line_item.image else None
            )
            items.append(item)
        
        # Convert addresses
        shipping_address = Address(
            first_name=wc_order.shipping.first_name,
            last_name=wc_order.shipping.last_name,
            company=wc_order.shipping.company,
            address_1=wc_order.shipping.address_1,
            address_2=wc_order.shipping.address_2,
            city=wc_order.shipping.city,
            state=wc_order.shipping.state,
            postcode=wc_order.shipping.postcode,
            country=wc_order.shipping.country
        )
        
        billing_address = Address(
            first_name=wc_order.billing.first_name,
            last_name=wc_order.billing.last_name,
            company=wc_order.billing.company,
            address_1=wc_order.billing.address_1,
            address_2=wc_order.billing.address_2,
            city=wc_order.billing.city,
            state=wc_order.billing.state,
            postcode=wc_order.billing.postcode,
            country=wc_order.billing.country
        )
        
        # Map WooCommerce status to our OrderStatus
        status_mapping = {
            "pending": OrderStatus.PENDING,
            "processing": OrderStatus.PROCESSING,
            "on-hold": OrderStatus.PENDING,
            "completed": OrderStatus.DELIVERED,
            "cancelled": OrderStatus.CANCELLED,
            "refunded": OrderStatus.REFUNDED,
            "failed": OrderStatus.CANCELLED
        }
        
        order_status = status_mapping.get(wc_order.status, OrderStatus.PENDING)
        
        # Extract tracking number from meta data or shipping lines
        tracking_number = None
        for meta in wc_order.meta_data:
            if meta.key in ["_tracking_number", "tracking_number", "_shipment_tracking"]:
                tracking_number = meta.value
                break
        
        # Calculate estimated delivery based on status and shipping method
        estimated_delivery = self._calculate_estimated_delivery(wc_order)
        
        return OrderData(
            id=str(wc_order.id),
            customer_id=str(wc_order.customer_id),
            status=order_status,
            items=items,
            subtotal=float(wc_order.total) - float(wc_order.total_tax) - float(wc_order.shipping_total),
            tax=float(wc_order.total_tax),
            shipping=float(wc_order.shipping_total),
            total=float(wc_order.total),
            shipping_address=shipping_address,
            billing_address=billing_address,
            tracking_number=tracking_number,
            estimated_delivery=estimated_delivery,
            created_at=wc_order.date_created,
            updated_at=wc_order.date_modified
        )
    
    def _calculate_estimated_delivery(self, wc_order: WooCommerceOrder) -> Optional[str]:
        """Calculate estimated delivery date based on order status and shipping method."""
        try:
            order_date = datetime.fromisoformat(wc_order.date_created.replace('Z', '+00:00'))
            
            # Default delivery estimates based on status
            if wc_order.status == "completed":
                return "Delivered"
            elif wc_order.status in ["cancelled", "refunded", "failed"]:
                return None
            
            # Estimate based on shipping method
            shipping_method = ""
            if wc_order.shipping_lines:
                shipping_method = wc_order.shipping_lines[0].method_title.lower()
            
            # Delivery time estimates
            if "express" in shipping_method or "overnight" in shipping_method:
                delivery_days = 1
            elif "priority" in shipping_method or "2-day" in shipping_method:
                delivery_days = 2
            elif "standard" in shipping_method:
                delivery_days = 5
            else:
                delivery_days = 7  # Default
            
            # Add processing time
            if wc_order.status == "pending":
                delivery_days += 2
            elif wc_order.status == "processing":
                delivery_days += 1
            
            estimated_date = order_date + timedelta(days=delivery_days)
            return estimated_date.strftime("%Y-%m-%d")
            
        except Exception as e:
            logger.error(f"Error calculating delivery estimate: {e}")
            return None
    
    def calculate_delivery_estimate(self, order_data: OrderData) -> str:
        """Calculate delivery estimate for UI display."""
        if order_data.status == OrderStatus.DELIVERED:
            return "Delivered"
        elif order_data.status in [OrderStatus.CANCELLED, OrderStatus.REFUNDED]:
            return "N/A"
        elif order_data.estimated_delivery:
            return f"Estimated: {order_data.estimated_delivery}"
        else:
            return "Calculating..."
    
    def generate_order_timeline(self, order_data: OrderData) -> List[Dict[str, Any]]:
        """Generate order timeline for UI display."""
        timeline = []
        
        # Order placed
        timeline.append({
            "date": order_data.created_at,
            "status": "Order Placed",
            "description": f"Order {order_data.id} was placed successfully",
            "completed": True
        })
        
        # Processing
        if order_data.status != OrderStatus.PENDING:
            timeline.append({
                "date": order_data.updated_at,
                "status": "Processing",
                "description": "Order is being prepared for shipment",
                "completed": True
            })
        
        # Shipped
        if order_data.status in [OrderStatus.SHIPPED, OrderStatus.DELIVERED]:
            timeline.append({
                "date": order_data.updated_at,
                "status": "Shipped",
                "description": f"Order shipped{' - Tracking: ' + order_data.tracking_number if order_data.tracking_number else ''}",
                "completed": True
            })
        
        # Delivered
        if order_data.status == OrderStatus.DELIVERED:
            timeline.append({
                "date": order_data.updated_at,
                "status": "Delivered",
                "description": "Order has been delivered successfully",
                "completed": True
            })
        
        return timeline
    
    def generate_order_status_component(self, order_data: OrderData, delivery_estimate: str) -> UIComponent:
        """Generate order status UI component."""
        return UIComponent(
            name="orderStatus",
            props={
                "orderId": order_data.id,
                "status": order_data.status.value,
                "tracking": order_data.tracking_number,
                "estimatedDelivery": delivery_estimate,
                "items": [
                    {
                        "name": item.name,
                        "quantity": item.quantity,
                        "price": item.price,
                        "image": item.image,
                        "sku": item.sku
                    }
                    for item in order_data.items
                ],
                "shippingAddress": {
                    "name": f"{order_data.shipping_address.first_name} {order_data.shipping_address.last_name}",
                    "address": f"{order_data.shipping_address.address_1}, {order_data.shipping_address.city}, {order_data.shipping_address.state} {order_data.shipping_address.postcode}",
                    "country": order_data.shipping_address.country
                },
                "total": order_data.total,
                "subtotal": order_data.subtotal,
                "tax": order_data.tax,
                "shipping": order_data.shipping
            }
        )


# Global instances
order_status_agent = OrderStatusAgent()
langgraph_order_agent = LangGraphOrderAgent()