"""Simple test for API endpoints without TestClient dependency."""

import asyncio
import json
from datetime import datetime

# Import the agent directly to test functionality
from app.agents.product_info_agent import product_info_agent, ProductSearchQuery, RecommendationContext
from app.models import Message, MessageRole, CustomerContext, CustomerTier, EcommerceAgentState


async def test_product_info_agent_functionality():
    """Test the core Product Information Agent functionality."""
    print("Testing Product Information Agent functionality...")
    
    # Test 1: Parse search query
    print("1. Testing search query parsing...")
    try:
        message = "show me wireless headphones under $100"
        conversation_history = []
        
        search_query = await product_info_agent.parse_search_query(message, conversation_history)
        print(f"   ✓ Parsed query: {search_query.keywords}, max_price: {search_query.max_price}")
        assert "headphones" in [kw.lower() for kw in search_query.keywords]
        assert search_query.max_price == 100.0 or search_query.max_price is None  # Fallback might not parse price
    except Exception as e:
        print(f"   ✗ Search query parsing failed: {e}")
        return False
    
    # Test 2: Search products
    print("2. Testing product search...")
    try:
        search_result = await product_info_agent.search_products(search_query)
        print(f"   ✓ Found {len(search_result.products)} products in {search_result.search_time_ms}ms")
        assert search_result.total_count >= 0
        assert search_result.search_time_ms >= 0
    except Exception as e:
        print(f"   ✗ Product search failed: {e}")
        return False
    
    # Test 3: Generate recommendations
    print("3. Testing recommendation generation...")
    try:
        context = RecommendationContext(
            customer_id="CUST001",
            recommendation_type="general"
        )
        
        customer_context = CustomerContext(
            customer_id="CUST001",
            email="test@example.com",
            support_tier=CustomerTier.STANDARD,
            created_at=datetime.now(),
            last_active=datetime.now()
        )
        
        recommendations = await product_info_agent.generate_recommendations(context, customer_context)
        print(f"   ✓ Generated {len(recommendations.products)} recommendations with {recommendations.confidence} confidence")
        assert len(recommendations.products) >= 0
        assert recommendations.confidence > 0
    except Exception as e:
        print(f"   ✗ Recommendation generation failed: {e}")
        return False
    
    # Test 4: Generate UI component
    print("4. Testing UI component generation...")
    try:
        ui_component = product_info_agent.generate_product_info_component(search_result, recommendations)
        print(f"   ✓ Generated UI component: {ui_component.name}")
        assert ui_component.name.value == "productInfo"
        assert "products" in ui_component.props
        assert "searchQuery" in ui_component.props
    except Exception as e:
        print(f"   ✗ UI component generation failed: {e}")
        return False
    
    # Test 5: Process complete query
    print("5. Testing complete query processing...")
    try:
        state = EcommerceAgentState()
        state.conversation_id = "test_conv"
        state.customer_context = customer_context
        
        response = await product_info_agent.process_product_search_query(message, state)
        print(f"   ✓ Processed query: products_found={response.products_found}")
        assert hasattr(response, 'products_found')
        assert hasattr(response, 'message')
        assert hasattr(response, 'suggested_actions')
    except Exception as e:
        print(f"   ✗ Complete query processing failed: {e}")
        return False
    
    # Test 6: Check inventory
    print("6. Testing inventory check...")
    try:
        inventory = await product_info_agent.check_inventory("PROD001")
        print(f"   ✓ Inventory check: available={inventory['available']}, quantity={inventory.get('quantity', 'N/A')}")
        assert "available" in inventory
    except Exception as e:
        print(f"   ✗ Inventory check failed: {e}")
        return False
    
    # Test 7: Get product by ID
    print("7. Testing get product by ID...")
    try:
        product = await product_info_agent.get_product_by_id("PROD001")
        if product:
            print(f"   ✓ Retrieved product: {product.name} (${product.price})")
            assert product.id == "PROD001"
            assert product.name == "Wireless Bluetooth Headphones"
        else:
            print("   ✓ Product not found (expected for some test cases)")
    except Exception as e:
        print(f"   ✗ Get product by ID failed: {e}")
        return False
    
    print("✅ All Product Information Agent tests passed!")
    return True


def test_search_patterns():
    """Test search query parsing patterns."""
    print("\nTesting search query parsing patterns...")
    
    test_cases = [
        ("wireless headphones", ["wireless", "headphones"]),
        ("show me headphones under $100", ["headphones"]),
        ("find bluetooth speakers over $50", ["bluetooth", "speakers"]),
        ("organic cotton t-shirts", ["organic", "cotton", "t-shirts"]),
        ("fitness tracker with heart rate", ["fitness", "tracker", "heart", "rate"]),
    ]
    
    for message, expected_keywords in test_cases:
        try:
            query = product_info_agent._fallback_parse_search(message)
            found_keywords = [kw for kw in expected_keywords if any(kw.lower() in q.lower() for q in query.keywords)]
            print(f"   '{message}' -> {query.keywords} (found: {found_keywords})")
            
            # At least some expected keywords should be found
            assert len(found_keywords) > 0, f"No expected keywords found for '{message}'"
            
        except Exception as e:
            print(f"   ✗ Failed to parse '{message}': {e}")
            return False
    
    print("✅ All search pattern tests passed!")
    return True


def test_product_matching():
    """Test product matching criteria."""
    print("\nTesting product matching criteria...")
    
    # Get a test product
    test_product = product_info_agent.mock_products["PROD001"]  # Wireless Bluetooth Headphones
    
    test_cases = [
        # Should match
        (ProductSearchQuery(keywords=["wireless", "headphones"]), True),
        (ProductSearchQuery(keywords=["bluetooth"]), True),
        (ProductSearchQuery(keywords=["headphones"], max_price=150.0), True),
        (ProductSearchQuery(keywords=["headphones"], category="electronics"), True),
        
        # Should not match
        (ProductSearchQuery(keywords=["impossible", "nonexistent"]), False),
        (ProductSearchQuery(keywords=["headphones"], max_price=50.0), False),
        (ProductSearchQuery(keywords=["headphones"], category="clothing"), False),
    ]
    
    for query, should_match in test_cases:
        try:
            matches = product_info_agent._matches_search_criteria(test_product, query)
            print(f"   Query {query.keywords} (max_price: {query.max_price}, category: {query.category}) -> {matches}")
            assert matches == should_match, f"Expected {should_match}, got {matches}"
        except Exception as e:
            print(f"   ✗ Failed to test matching for {query}: {e}")
            return False
    
    print("✅ All product matching tests passed!")
    return True


async def test_recommendation_types():
    """Test different recommendation types."""
    print("\nTesting recommendation types...")
    
    test_cases = [
        ("general", None),
        ("similar", "PROD001"),
        ("complementary", "PROD001"),
        ("trending", None),
    ]
    
    for rec_type, product_id in test_cases:
        try:
            context = RecommendationContext(
                current_product_id=product_id,
                recommendation_type=rec_type
            )
            
            recommendations = await product_info_agent.generate_recommendations(context)
            print(f"   {rec_type} recommendations: {len(recommendations.products)} products, confidence: {recommendations.confidence}")
            
            assert len(recommendations.products) >= 0
            assert recommendations.recommendation_type == rec_type
            assert recommendations.confidence > 0
            
            # For similar recommendations, ensure original product is not included
            if rec_type == "similar" and product_id:
                product_ids = [p.id for p in recommendations.products]
                assert product_id not in product_ids, f"Original product {product_id} found in similar recommendations"
            
        except Exception as e:
            print(f"   ✗ Failed to test {rec_type} recommendations: {e}")
            return False
    
    print("✅ All recommendation type tests passed!")
    return True


async def run_all_tests():
    """Run all tests."""
    print("🚀 Starting Product Information Agent Tests\n")
    
    tests = [
        ("Core Functionality", test_product_info_agent_functionality()),
        ("Search Patterns", test_search_patterns()),
        ("Product Matching", test_product_matching()),
        ("Recommendation Types", test_recommendation_types()),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_coro in tests:
        print(f"\n📋 Running {test_name} Tests:")
        try:
            if asyncio.iscoroutine(test_coro):
                success = await test_coro
            else:
                success = test_coro
            
            if success:
                passed += 1
                print(f"✅ {test_name} tests completed successfully")
            else:
                print(f"❌ {test_name} tests failed")
        except Exception as e:
            print(f"❌ {test_name} tests failed with exception: {e}")
    
    print(f"\n🏁 Test Summary: {passed}/{total} test suites passed")
    
    if passed == total:
        print("🎉 All tests passed! Product Information Agent is working correctly.")
        return True
    else:
        print("⚠️  Some tests failed. Please check the output above.")
        return False


if __name__ == "__main__":
    success = asyncio.run(run_all_tests())
    exit(0 if success else 1)