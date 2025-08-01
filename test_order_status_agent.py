"""Test suite for Order Status Agent functionality."""

import asyncio
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

from app.agents.order_status_agent import OrderStatusAgent, OrderIdExtractionResult
from app.models import (
    EcommerceAgentState, Message, MessageRole, CustomerContext, 
    OrderData, OrderStatus, OrderItem, Address
)


class TestOrderStatusAgent:
    """Test cases for Order Status Agent."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.agent = OrderStatusAgent()
        self.sample_state = EcommerceAgentState(
            messages=[
                Message(
                    role=MessageRole.USER,
                    content="Hi, I want to check my order status"
                )
            ],
            customer_context=CustomerContext(
                customer_id="CUST001",
                email="test@example.com"
            )
        )

    def test_pattern_extract_order_ids_basic(self):
        """Test basic order ID extraction using patterns."""
        message = "Can you check my order ORD123456?"
        result = self.agent._pattern_extract_order_ids(message)
        
        assert len(result.order_ids) == 1
        assert "ORD123456" in result.order_ids
        assert result.confidence > 0.8
        assert result.extraction_method == "pattern_matching"

    def test_pattern_extract_order_ids_multiple_formats(self):
        """Test extraction of multiple order ID formats."""
        message = "I have orders ORD123456 and WC987654321, also tracking 1Z999AA1234567890"
        result = self.agent._pattern_extract_order_ids(message)
        
        assert len(result.order_ids) >= 2
        assert any("ORD123456" in id for id in result.order_ids)
        assert any("WC987654321" in id for id in result.order_ids)

    def test_pattern_extract_order_ids_no_match(self):
        """Test extraction when no order IDs are present."""
        message = "Hello, I need help with my account"
        result = self.agent._pattern_extract_order_ids(message)
        
        assert len(result.order_ids) == 0
        assert result.confidence == 0.0

    @pytest.mark.asyncio
    async def test_fetch_order_data_found(self):
        """Test fetching existing order data."""
        order_data = await self.agent.fetch_order_data("ORD123456")
        
        assert order_data is not None
        assert order_data.id == "ORD123456"
        assert order_data.status == OrderStatus.SHIPPED
        assert len(order_data.items) > 0

    @pytest.mark.asyncio
    async def test_fetch_order_data_not_found(self):
        """Test fetching non-existent order data."""
        order_data = await self.agent.fetch_order_data("NONEXISTENT")
        
        assert order_data is None

    def test_calculate_delivery_estimate_with_existing_estimate(self):
        """Test delivery calculation when order has existing estimate."""
        estimated_delivery = datetime.now() + timedelta(days=2)
        order_data = OrderData(
            id="TEST123",
            customer_id="CUST001",
            status=OrderStatus.SHIPPED,
            items=[],
            subtotal=100.0,
            tax=8.0,
            shipping=10.0,
            total=118.0,
            shipping_address=Address(
                street="123 Test St",
                city="Test City",
                state="TS",
                postal_code="12345",
                country="US"
            ),
            billing_address=Address(
                street="123 Test St",
                city="Test City",
                state="TS",
                postal_code="12345",
                country="US"
            ),
            estimated_delivery=estimated_delivery,
            created_at=datetime.now() - timedelta(days=1),
            updated_at=datetime.now()
        )
        
        estimate = self.agent.calculate_delivery_estimate(order_data)
        
        assert estimate.estimated_date == estimated_delivery
        assert estimate.confidence == "high"
        assert "Carrier-provided estimate" in estimate.factors

    def test_calculate_delivery_estimate_processing_order(self):
        """Test delivery calculation for processing order."""
        order_data = OrderData(
            id="TEST123",
            customer_id="CUST001",
            status=OrderStatus.PROCESSING,
            items=[],
            subtotal=100.0,
            tax=8.0,
            shipping=10.0,
            total=118.0,
            shipping_address=Address(
                street="123 Test St",
                city="Test City",
                state="TS",
                postal_code="12345",
                country="US"
            ),
            billing_address=Address(
                street="123 Test St",
                city="Test City",
                state="TS",
                postal_code="12345",
                country="US"
            ),
            created_at=datetime.now() - timedelta(days=1),
            updated_at=datetime.now()
        )
        
        estimate = self.agent.calculate_delivery_estimate(order_data)
        
        assert estimate.estimated_date is not None
        assert estimate.business_days == 5
        assert "Order being processed" in estimate.factors

    def test_add_business_days(self):
        """Test business days calculation excluding weekends."""
        # Start on a Monday
        start_date = datetime(2024, 1, 1)  # Monday
        result = self.agent._add_business_days(start_date, 5)
        
        # Should be the following Monday (skipping weekend)
        expected = datetime(2024, 1, 8)
        assert result.date() == expected.date()

    def test_generate_order_timeline(self):
        """Test order timeline generation."""
        order_data = OrderData(
            id="TEST123",
            customer_id="CUST001",
            status=OrderStatus.SHIPPED,
            items=[],
            subtotal=100.0,
            tax=8.0,
            shipping=10.0,
            total=118.0,
            shipping_address=Address(
                street="123 Test St",
                city="Test City",
                state="TS",
                postal_code="12345",
                country="US"
            ),
            billing_address=Address(
                street="123 Test St",
                city="Test City",
                state="TS",
                postal_code="12345",
                country="US"
            ),
            tracking_number="1Z999AA1234567890",
            created_at=datetime.now() - timedelta(days=2),
            updated_at=datetime.now() - timedelta(days=1)
        )
        
        timeline = self.agent.generate_order_timeline(order_data)
        
        assert len(timeline) >= 3  # Placed, Processing, Shipped
        assert timeline[0]["event"] == "Order Placed"
        assert timeline[0]["status"] == "completed"
        assert any(event["event"] == "Order Shipped" for event in timeline)

    def test_generate_order_status_component(self):
        """Test UI component generation."""
        order_data = OrderData(
            id="TEST123",
            customer_id="CUST001",
            status=OrderStatus.SHIPPED,
            items=[
                OrderItem(
                    product_id="PROD001",
                    name="Test Product",
                    sku="TEST-001",
                    quantity=1,
                    price=99.99
                )
            ],
            subtotal=99.99,
            tax=8.0,
            shipping=10.0,
            total=117.99,
            shipping_address=Address(
                street="123 Test St",
                city="Test City",
                state="TS",
                postal_code="12345",
                country="US"
            ),
            billing_address=Address(
                street="123 Test St",
                city="Test City",
                state="TS",
                postal_code="12345",
                country="US"
            ),
            tracking_number="1Z999AA1234567890",
            created_at=datetime.now() - timedelta(days=2),
            updated_at=datetime.now() - timedelta(days=1)
        )
        
        delivery_estimate = self.agent.calculate_delivery_estimate(order_data)
        ui_component = self.agent.generate_order_status_component(order_data, delivery_estimate)
        
        assert ui_component.name.value == "orderStatus"
        assert ui_component.props["orderId"] == "TEST123"
        assert ui_component.props["status"] == "shipped"
        assert ui_component.props["tracking"] == "1Z999AA1234567890"
        assert len(ui_component.props["items"]) == 1

    @pytest.mark.asyncio
    async def test_process_order_status_query_success(self):
        """Test successful order status query processing."""
        message = "What's the status of order ORD123456?"
        
        response = await self.agent.process_order_status_query(message, self.sample_state)
        
        assert response.order_found is True
        assert "ORD123456" in response.message
        assert response.order_data is not None
        assert response.ui_component is not None
        assert len(response.suggested_actions) > 0

    @pytest.mark.asyncio
    async def test_process_order_status_query_no_order_id(self):
        """Test query processing when no order ID is provided."""
        message = "I want to check my order status"
        
        response = await self.agent.process_order_status_query(message, self.sample_state)
        
        assert response.order_found is False
        assert "order number" in response.message.lower()
        assert response.order_data is None
        assert response.ui_component is None
        assert len(response.suggested_actions) > 0

    @pytest.mark.asyncio
    async def test_process_order_status_query_order_not_found(self):
        """Test query processing when order is not found."""
        message = "Check order NOTFOUND123"
        
        response = await self.agent.process_order_status_query(message, self.sample_state)
        
        assert response.order_found is False
        assert "couldn't find" in response.message.lower()
        assert response.order_data is None
        assert response.ui_component is None

    def test_get_suggested_actions_by_status(self):
        """Test suggested actions for different order statuses."""
        # Test pending order
        order_data = Mock()
        order_data.status = OrderStatus.PENDING
        actions = self.agent._get_suggested_actions(order_data)
        assert any("processed within" in action for action in actions)
        
        # Test shipped order
        order_data.status = OrderStatus.SHIPPED
        order_data.tracking_number = "123456"
        actions = self.agent._get_suggested_actions(order_data)
        assert any("track your package" in action.lower() for action in actions)
        
        # Test delivered order
        order_data.status = OrderStatus.DELIVERED
        actions = self.agent._get_suggested_actions(order_data)
        assert any("haven't received" in action.lower() for action in actions)


if __name__ == "__main__":
    # Run basic tests
    async def run_basic_tests():
        agent = OrderStatusAgent()
        
        # Test pattern extraction
        print("Testing pattern extraction...")
        result = agent._pattern_extract_order_ids("Check order ORD123456")
        print(f"Extracted IDs: {result.order_ids}, Confidence: {result.confidence}")
        
        # Test order fetching
        print("\nTesting order fetching...")
        order_data = await agent.fetch_order_data("ORD123456")
        if order_data:
            print(f"Found order: {order_data.id}, Status: {order_data.status}")
        else:
            print("Order not found")
        
        # Test delivery estimate
        if order_data:
            print("\nTesting delivery estimate...")
            estimate = agent.calculate_delivery_estimate(order_data)
            print(f"Estimate: {estimate.estimated_date}, Confidence: {estimate.confidence}")
        
        # Test full query processing
        print("\nTesting full query processing...")
        state = EcommerceAgentState(
            messages=[Message(role=MessageRole.USER, content="Test message")],
            customer_context=CustomerContext(customer_id="CUST001", email="test@example.com")
        )
        
        response = await agent.process_order_status_query("Check order ORD123456", state)
        print(f"Response: {response.message}")
        print(f"Order found: {response.order_found}")
        
        print("\nAll basic tests completed!")
    
    asyncio.run(run_basic_tests())