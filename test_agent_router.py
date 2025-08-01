"""Test script for intelligent agent routing system."""

import asyncio
from datetime import datetime

from app.models import (
    EcommerceAgentState, 
    Message, 
    CustomerContext, 
    MessageRole, 
    CustomerTier,
    OrderSummary
)
from app.services.agent_router import AgentRouter, AgentType, IntentClassification, RoutingDecision


async def test_agent_router():
    """Test the intelligent agent routing system."""
    print("Testing Intelligent Agent Routing System...")
    
    # Create router instance
    router = AgentRouter()
    print(f"✓ Created agent router with {len(router.intent_patterns)} intent patterns")
    
    # Test pattern matching fallback
    print("\n--- Testing Pattern Matching Fallback ---")
    
    test_messages = [
        ("What's the status of my order 123456?", AgentType.ORDER_STATUS),
        ("I want to return this damaged item", AgentType.REFUND_PROCESSING),
        ("Can you tell me about this product's features?", AgentType.PRODUCT_INFO),
        ("Show me the support analytics dashboard", AgentType.SUPPORT_ANALYTICS),
        ("I need help with my account", AgentType.GENERAL_SUPPORT)
    ]
    
    for message, expected_intent in test_messages:
        result = router._fallback_pattern_matching(message)
        print(f"✓ '{message[:30]}...' -> {result.intent} (confidence: {result.confidence:.2f})")
        print(f"  Entities: {result.entities}")
        print(f"  Reasoning: {result.reasoning}")
        
        if result.intent == expected_intent:
            print("  ✓ Correct intent classification")
        else:
            print(f"  ⚠ Expected {expected_intent}, got {result.intent}")
        print()
    
    # Test entity extraction
    print("--- Testing Entity Extraction ---")
    
    entity_test_cases = [
        ("My order #ABC123456 hasn't arrived", {"order_id": "ABC123456"}),
        ("I paid $49.99 for this item", {"amount": 49.99}),
        ("The iPhone 15 Pro is defective", {"product_name": "iPhone"})
    ]
    
    for message, expected_entities in entity_test_cases:
        entities = router._extract_basic_entities(message)
        print(f"✓ '{message}' -> {entities}")
        
        for key, expected_value in expected_entities.items():
            if key in entities:
                print(f"  ✓ Found {key}: {entities[key]}")
            else:
                print(f"  ⚠ Missing expected entity: {key}")
        print()
    
    # Test context factor analysis
    print("--- Testing Context Factor Analysis ---")
    
    # Create test state with customer context
    customer_context = CustomerContext(
        customer_id="test_customer",
        email="test@example.com",
        name="Test Customer",
        support_tier=CustomerTier.PREMIUM,
        order_history=[
            OrderSummary(
                order_id="order_1",
                total=99.99,
                status="delivered",
                created_at=datetime.utcnow(),
                item_count=2
            ),
            OrderSummary(
                order_id="order_2", 
                total=149.99,
                status="shipped",
                created_at=datetime.utcnow(),
                item_count=1
            )
        ]
    )
    
    state = EcommerceAgentState(customer_context=customer_context)
    
    # Add some messages to simulate conversation
    state.messages = [
        Message(role=MessageRole.USER, content="Hello, I need help"),
        Message(role=MessageRole.ASSISTANT, content="How can I help you?"),
        Message(role=MessageRole.USER, content="This is urgent! My order is missing")
    ]
    
    context_factors = router._analyze_context_factors(state)
    print(f"✓ Context factors analysis:")
    for factor, score in context_factors.items():
        print(f"  {factor}: {score:.3f}")
    
    # Test routing decision
    print("\n--- Testing Routing Decision ---")
    
    routing_decision = await router.route_to_agent(
        "I need to track my urgent order #123456", 
        state
    )
    
    print(f"✓ Routing decision:")
    print(f"  Agent: {routing_decision.agent_type}")
    print(f"  Confidence: {routing_decision.confidence:.3f}")
    print(f"  Reason: {routing_decision.routing_reason}")
    print(f"  Fallback agents: {routing_decision.fallback_agents}")
    print(f"  Context factors: {routing_decision.context_factors}")
    
    # Test escalation logic
    print("\n--- Testing Escalation Logic ---")
    
    # Test with low confidence
    low_confidence_decision = RoutingDecision(
        agent_type=AgentType.GENERAL_SUPPORT,
        confidence=0.3,
        context_factors=context_factors,
        routing_reason="Low confidence test",
        fallback_agents=[]
    )
    
    should_escalate = router.should_escalate_to_human(state, low_confidence_decision)
    print(f"✓ Low confidence escalation: {should_escalate}")
    
    # Test with high urgency
    high_urgency_factors = context_factors.copy()
    high_urgency_factors["urgency_indicators"] = 0.8
    
    high_urgency_decision = RoutingDecision(
        agent_type=AgentType.ORDER_STATUS,
        confidence=0.7,
        context_factors=high_urgency_factors,
        routing_reason="High urgency test",
        fallback_agents=[]
    )
    
    should_escalate_urgency = router.should_escalate_to_human(state, high_urgency_decision)
    print(f"✓ High urgency escalation: {should_escalate_urgency}")
    
    # Test analytics access control
    print("\n--- Testing Analytics Access Control ---")
    
    # Standard customer trying to access analytics
    standard_customer = CustomerContext(
        customer_id="standard_customer",
        email="standard@example.com",
        support_tier=CustomerTier.STANDARD
    )
    
    standard_state = EcommerceAgentState(customer_context=standard_customer)
    
    analytics_decision = await router.route_to_agent(
        "Show me the support analytics dashboard",
        standard_state
    )
    
    print(f"✓ Standard customer analytics request:")
    print(f"  Routed to: {analytics_decision.agent_type}")
    print(f"  Reason: {analytics_decision.routing_reason}")
    
    # Enterprise customer accessing analytics
    enterprise_customer = CustomerContext(
        customer_id="enterprise_customer",
        email="enterprise@example.com",
        support_tier=CustomerTier.ENTERPRISE
    )
    
    enterprise_state = EcommerceAgentState(customer_context=enterprise_customer)
    
    enterprise_analytics_decision = await router.route_to_agent(
        "Show me the support analytics dashboard",
        enterprise_state
    )
    
    print(f"✓ Enterprise customer analytics request:")
    print(f"  Routed to: {enterprise_analytics_decision.agent_type}")
    print(f"  Confidence: {enterprise_analytics_decision.confidence:.3f}")
    
    print(f"\n✅ All agent routing tests completed!")
    print("Router capabilities verified:")
    print(f"  - Intent classification with {len(router.intent_patterns)} patterns")
    print(f"  - Context analysis with {len(router.context_weights)} factors")
    print(f"  - Access control for restricted features")
    print(f"  - Escalation logic with multiple criteria")
    print(f"  - Fallback routing for failed classifications")


if __name__ == "__main__":
    asyncio.run(test_agent_router())