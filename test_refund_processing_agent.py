"""Test suite for Refund Processing Agent functionality."""

import asyncio
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock

from app.agents.refund_processing_agent import (
    RefundProcessingAgent, RefundReason, RefundMethod, RefundStatus
)
from app.models import (
    EcommerceAgentState, Message, MessageRole, CustomerContext, 
    OrderData, OrderStatus, OrderItem, Address
)


class TestRefundProcessingAgent:
    """Test cases for Refund Processing Agent."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.agent = RefundProcessingAgent()
        
        # Sample order data
        self.sample_order = OrderData(
            id="ORD123456",
            customer_id="CUST001",
            status=OrderStatus.DELIVERED,
            items=[
                OrderItem(
                    product_id="PROD001",
                    name="Wireless Headphones",
                    sku="WH-001",
                    quantity=1,
                    price=99.99
                )
            ],
            subtotal=99.99,
            tax=8.00,
            shipping=9.99,
            total=117.98,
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
            created_at=datetime.now() - timedelta(days=5),
            updated_at=datetime.now() - timedelta(days=2)
        )
        
        self.sample_state = EcommerceAgentState(
            messages=[
                Message(
                    role=MessageRole.USER,
                    content="I want to return my order"
                )
            ],
            customer_context=CustomerContext(
                customer_id="CUST001",
                email="test@example.com"
            )
        )

    @pytest.mark.asyncio
    async def test_analyze_refund_eligibility_auto_approvable(self):
        """Test refund eligibility analysis for auto-approvable case."""
        result = await self.agent.analyze_refund_eligibility(
            self.sample_order,
            RefundReason.DAMAGED_ITEM
        )
        
        assert result.eligible is True
        assert result.auto_approvable is True
        assert result.confidence > 0.7
        assert "auto-approval" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_analyze_refund_eligibility_manual_review(self):
        """Test refund eligibility requiring manual review."""
        # Create high-value order
        high_value_order = self.sample_order.model_copy()
        high_value_order.total = 1000.00
        
        result = await self.agent.analyze_refund_eligibility(
            high_value_order,
            RefundReason.CHANGED_MIND
        )
        
        assert result.eligible is True
        assert result.auto_approvable is False
        assert "manual review" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_analyze_refund_eligibility_not_eligible(self):
        """Test refund eligibility for ineligible order."""
        # Create already refunded order
        refunded_order = self.sample_order.model_copy()
        refunded_order.status = OrderStatus.REFUNDED
        
        result = await self.agent.analyze_refund_eligibility(
            refunded_order,
            RefundReason.DAMAGED_ITEM
        )
        
        assert result.eligible is False
        assert result.auto_approvable is False
        assert "already refunded" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_analyze_refund_eligibility_expired_window(self):
        """Test refund eligibility for expired time window."""
        # Create old order
        old_order = self.sample_order.model_copy()
        old_order.created_at = datetime.now() - timedelta(days=45)
        
        result = await self.agent.analyze_refund_eligibility(
            old_order,
            RefundReason.DAMAGED_ITEM
        )
        
        assert result.eligible is False
        assert "expired" in result.reason.lower()

    def test_pattern_extract_refund_details_damaged(self):
        """Test pattern-based extraction for damaged item."""
        message = "My headphones arrived damaged and broken"
        details = self.agent._pattern_extract_refund_details(message, self.sample_order)
        
        assert details["reason"] == RefundReason.DAMAGED_ITEM.value
        assert "damaged" in details["reason_description"].lower()
        assert details["urgency_level"] in ["low", "medium", "high"]

    def test_pattern_extract_refund_details_wrong_item(self):
        """Test pattern-based extraction for wrong item."""
        message = "You sent me the wrong item, this is not what I ordered"
        details = self.agent._pattern_extract_refund_details(message, self.sample_order)
        
        assert details["reason"] == RefundReason.WRONG_ITEM.value

    def test_pattern_extract_refund_details_with_method(self):
        """Test extraction with preferred refund method."""
        message = "Item is defective, please refund to my original credit card"
        details = self.agent._pattern_extract_refund_details(message, self.sample_order)
        
        assert details["reason"] == RefundReason.DEFECTIVE.value
        assert details["preferred_method"] == RefundMethod.ORIGINAL_PAYMENT.value

    def test_pattern_extract_refund_details_urgent(self):
        """Test extraction with urgency indicators."""
        message = "This is urgent! The item is broken and I need a refund ASAP"
        details = self.agent._pattern_extract_refund_details(message, self.sample_order)
        
        assert details["urgency_level"] == "high"

    @pytest.mark.asyncio
    async def test_create_refund_request_auto_approved(self):
        """Test creating auto-approved refund request."""
        refund_details = {
            "reason": RefundReason.DAMAGED_ITEM.value,
            "reason_description": "Item arrived damaged",
            "preferred_method": RefundMethod.ORIGINAL_PAYMENT.value,
            "items_affected": [],
            "urgency_level": "medium"
        }
        
        eligibility = await self.agent.analyze_refund_eligibility(
            self.sample_order,
            RefundReason.DAMAGED_ITEM
        )
        
        refund_request = self.agent.create_refund_request(
            self.sample_order,
            refund_details,
            eligibility
        )
        
        assert refund_request.order_id == self.sample_order.id
        assert refund_request.status == RefundStatus.APPROVED
        assert refund_request.auto_approved is True
        assert refund_request.amount == self.sample_order.total
        assert refund_request.method == RefundMethod.ORIGINAL_PAYMENT

    @pytest.mark.asyncio
    async def test_create_refund_request_pending_review(self):
        """Test creating refund request requiring review."""
        refund_details = {
            "reason": RefundReason.CHANGED_MIND.value,
            "reason_description": "Changed my mind about the purchase",
            "preferred_method": None,
            "items_affected": [],
            "urgency_level": "low"
        }
        
        eligibility = await self.agent.analyze_refund_eligibility(
            self.sample_order,
            RefundReason.CHANGED_MIND
        )
        
        refund_request = self.agent.create_refund_request(
            self.sample_order,
            refund_details,
            eligibility
        )
        
        assert refund_request.status == RefundStatus.PENDING
        assert refund_request.auto_approved is False

    def test_generate_refund_processor_component(self):
        """Test UI component generation for refund processor."""
        refund_details = {
            "reason": RefundReason.DAMAGED_ITEM.value,
            "reason_description": "Item arrived damaged",
            "preferred_method": RefundMethod.ORIGINAL_PAYMENT.value,
            "items_affected": [],
            "urgency_level": "medium"
        }
        
        # Create a mock eligibility result
        eligibility = Mock()
        eligibility.auto_approvable = True
        
        refund_request = self.agent.create_refund_request(
            self.sample_order,
            refund_details,
            eligibility
        )
        
        ui_component = self.agent.generate_refund_processor_component(refund_request)
        
        assert ui_component.name.value == "refundProcessor"
        assert ui_component.props["orderId"] == self.sample_order.id
        assert ui_component.props["amount"] == self.sample_order.total
        assert ui_component.props["canAutoApprove"] is True
        assert ui_component.props["refundMethod"] == RefundMethod.ORIGINAL_PAYMENT.value

    def test_calculate_completion_date(self):
        """Test completion date calculation."""
        refund_request = Mock()
        refund_request.method = RefundMethod.STORE_CREDIT
        refund_request.return_shipping_required = False
        refund_request.auto_approved = True
        
        completion_date = self.agent._calculate_completion_date(refund_request)
        
        # Store credit should be immediate (0 days)
        assert completion_date.date() == datetime.now().date()

    def test_calculate_completion_date_with_return(self):
        """Test completion date calculation with return shipping."""
        refund_request = Mock()
        refund_request.method = RefundMethod.ORIGINAL_PAYMENT
        refund_request.return_shipping_required = True
        refund_request.auto_approved = True
        
        completion_date = self.agent._calculate_completion_date(refund_request)
        
        # Should be 5 days (original payment) + 3 days (return shipping)
        expected_date = datetime.now() + timedelta(days=8)
        assert completion_date.date() == expected_date.date()

    def test_get_available_actions_pending(self):
        """Test available actions for pending refund."""
        refund_request = Mock()
        refund_request.status = RefundStatus.PENDING
        
        actions = self.agent._get_available_actions(refund_request)
        
        action_ids = [action["id"] for action in actions]
        assert "approve" in action_ids
        assert "reject" in action_ids
        assert "contact_support" in action_ids

    def test_get_available_actions_approved_with_return(self):
        """Test available actions for approved refund requiring return."""
        refund_request = Mock()
        refund_request.status = RefundStatus.APPROVED
        refund_request.return_shipping_required = True
        refund_request.return_label_generated = False
        
        actions = self.agent._get_available_actions(refund_request)
        
        action_ids = [action["id"] for action in actions]
        assert "generate_label" in action_ids
        assert "track_refund" in action_ids

    def test_generate_return_shipping_label(self):
        """Test return shipping label generation."""
        refund_request = Mock()
        refund_request.return_label_generated = False
        
        label_info = self.agent.generate_return_shipping_label(refund_request)
        
        assert "label_id" in label_info
        assert "tracking_number" in label_info
        assert "carrier" in label_info
        assert "instructions" in label_info
        assert len(label_info["instructions"]) > 0
        assert refund_request.return_label_generated is True

    @pytest.mark.asyncio
    async def test_process_refund_request_no_order_data(self):
        """Test processing refund request without order data."""
        message = "I want to return my order"
        
        response = await self.agent.process_refund_request(message, self.sample_state)
        
        assert response.refund_processed is False
        assert "order number" in response.message.lower()
        assert len(response.next_steps) > 0

    @pytest.mark.asyncio
    async def test_process_refund_request_success(self):
        """Test successful refund request processing."""
        message = "My headphones arrived damaged, please refund to my credit card"
        
        response = await self.agent.process_refund_request(
            message, 
            self.sample_state, 
            self.sample_order
        )
        
        assert response.refund_processed is True
        assert "approved" in response.message.lower()
        assert response.refund_request is not None
        assert response.ui_component is not None
        assert len(response.next_steps) > 0
        assert response.estimated_completion is not None

    def test_get_refund_status(self):
        """Test getting refund status by ID."""
        # Create a refund request first
        refund_details = {
            "reason": RefundReason.DAMAGED_ITEM.value,
            "reason_description": "Item damaged",
            "preferred_method": RefundMethod.ORIGINAL_PAYMENT.value,
            "items_affected": [],
            "urgency_level": "medium"
        }
        
        eligibility = Mock()
        eligibility.auto_approvable = True
        
        refund_request = self.agent.create_refund_request(
            self.sample_order,
            refund_details,
            eligibility
        )
        
        # Test retrieval
        retrieved = self.agent.get_refund_status(refund_request.id)
        assert retrieved is not None
        assert retrieved.id == refund_request.id

    def test_get_refund_status_not_found(self):
        """Test getting refund status for non-existent ID."""
        result = self.agent.get_refund_status("NONEXISTENT")
        assert result is None

    def test_update_refund_status(self):
        """Test updating refund status."""
        # Create a refund request first
        refund_details = {
            "reason": RefundReason.DAMAGED_ITEM.value,
            "reason_description": "Item damaged",
            "preferred_method": RefundMethod.ORIGINAL_PAYMENT.value,
            "items_affected": [],
            "urgency_level": "medium"
        }
        
        eligibility = Mock()
        eligibility.auto_approvable = False
        
        refund_request = self.agent.create_refund_request(
            self.sample_order,
            refund_details,
            eligibility
        )
        
        # Test status update
        success = self.agent.update_refund_status(refund_request.id, RefundStatus.APPROVED)
        assert success is True
        
        # Verify update
        updated = self.agent.get_refund_status(refund_request.id)
        assert updated.status == RefundStatus.APPROVED


if __name__ == "__main__":
    # Run basic tests
    async def run_basic_tests():
        agent = RefundProcessingAgent()
        
        # Create sample order
        sample_order = OrderData(
            id="ORD123456",
            customer_id="CUST001",
            status=OrderStatus.DELIVERED,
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
            tax=8.00,
            shipping=9.99,
            total=117.98,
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
            created_at=datetime.now() - timedelta(days=5),
            updated_at=datetime.now() - timedelta(days=2)
        )
        
        # Test eligibility analysis
        print("Testing refund eligibility analysis...")
        eligibility = await agent.analyze_refund_eligibility(sample_order, RefundReason.DAMAGED_ITEM)
        print(f"Eligible: {eligibility.eligible}, Auto-approvable: {eligibility.auto_approvable}")
        print(f"Reason: {eligibility.reason}")
        
        # Test pattern extraction
        print("\nTesting pattern extraction...")
        details = agent._pattern_extract_refund_details("My item arrived damaged", sample_order)
        print(f"Extracted reason: {details['reason']}")
        print(f"Urgency level: {details['urgency_level']}")
        
        # Test refund request creation
        print("\nTesting refund request creation...")
        refund_request = agent.create_refund_request(sample_order, details, eligibility)
        print(f"Refund ID: {refund_request.id}")
        print(f"Status: {refund_request.status}")
        print(f"Auto-approved: {refund_request.auto_approved}")
        
        # Test UI component generation
        print("\nTesting UI component generation...")
        ui_component = agent.generate_refund_processor_component(refund_request)
        print(f"Component: {ui_component.name}")
        print(f"Props keys: {list(ui_component.props.keys())}")
        
        # Test return label generation
        if refund_request.return_shipping_required:
            print("\nTesting return label generation...")
            label_info = agent.generate_return_shipping_label(refund_request)
            print(f"Label ID: {label_info['label_id']}")
            print(f"Tracking: {label_info['tracking_number']}")
        
        print("\nAll basic tests completed!")
    
    asyncio.run(run_basic_tests())