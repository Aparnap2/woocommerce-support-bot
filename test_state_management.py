"""Test script for agent state management functionality."""

import asyncio
from datetime import datetime

from app.models import (
    EcommerceAgentState,
    Message,
    UIMessage,
    CustomerContext,
    MessageRole,
    UIComponentType,
    StateReducers,
    CustomerTier
)


async def test_state_management():
    """Test the agent state management functionality."""
    print("Testing Agent State Management...")
    
    # Create initial state
    state = EcommerceAgentState()
    print(f"✓ Created initial state with conversation_id: {state.conversation_id}")
    
    # Test adding messages
    user_message = Message(
        role=MessageRole.USER,
        content="What's the status of my order 123456?"
    )
    
    assistant_message = Message(
        role=MessageRole.ASSISTANT,
        content="Let me check your order status for you."
    )
    
    # Add messages using reducers
    state = StateReducers.add_message(state, user_message)
    state = StateReducers.add_message(state, assistant_message)
    print(f"✓ Added messages. Total messages: {len(state.messages)}")
    
    # Test adding UI component
    ui_component = UIMessage(
        name=UIComponentType.ORDER_STATUS,
        props={
            "orderId": "123456",
            "status": "shipped",
            "tracking": "1Z999AA1234567890",
            "estimatedDelivery": "2024-02-15"
        }
    )
    
    state = StateReducers.add_ui_component(state, ui_component)
    print(f"✓ Added UI component. Total UI components: {len(state.ui)}")
    
    # Test customer context
    customer_context = CustomerContext(
        customer_id="cust_123",
        email="customer@example.com",
        name="John Doe",
        support_tier=CustomerTier.PREMIUM
    )
    
    state = StateReducers.update_customer_context(state, customer_context)
    print(f"✓ Updated customer context for: {state.customer_context.name}")
    
    # Test state summary
    summary = StateReducers.get_conversation_summary(state)
    print(f"✓ Conversation summary: {summary}")
    
    # Test updating UI component
    state = StateReducers.update_ui_component(
        state, 
        ui_component.id, 
        {"status": "delivered", "deliveredAt": datetime.utcnow().isoformat()}
    )
    print("✓ Updated UI component status")
    
    # Test message update
    state = StateReducers.update_last_message(
        state, 
        "Great! Your order has been delivered successfully.",
        {"delivery_confirmed": True}
    )
    print("✓ Updated last message")
    
    print(f"\nFinal state summary:")
    print(f"- Messages: {len(state.messages)}")
    print(f"- UI Components: {len(state.ui)}")
    print(f"- Customer: {state.customer_context.name if state.customer_context else 'None'}")
    print(f"- Last updated: {state.updated_at}")
    
    print("\n✅ All state management tests passed!")


if __name__ == "__main__":
    asyncio.run(test_state_management())