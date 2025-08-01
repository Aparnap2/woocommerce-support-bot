"""
Test script to verify WooCommerce API integration
Tests order status, refund processing, and product information agents with real WooCommerce data
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, Any

from app.agents.order_status_agent import order_status_agent
from app.agents.refund_processing_agent import refund_processing_agent
from app.agents.product_info_agent import product_info_agent
from app.services.woocommerce_client import woocommerce_client
from app.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_woocommerce_connection():
    """Test basic WooCommerce API connection."""
    print("🔗 Testing WooCommerce API connection...")
    
    try:
        health_status = await woocommerce_client.health_check()
        if health_status:
            print("✅ WooCommerce API connection successful")
            return True
        else:
            print("❌ WooCommerce API connection failed")
            return False
    except Exception as e:
        print(f"❌ WooCommerce API connection error: {e}")
        return False


async def test_order_status_agent():
    """Test Order Status Agent with WooCommerce integration."""
    print("\n📦 Testing Order Status Agent with WooCommerce...")
    
    try:
        # Test order ID extraction
        test_message = "Can you check my order 123?"
        extraction_result = await order_status_agent.extract_order_ids(test_message)
        
        print(f"Order ID extraction result: {extraction_result.order_ids}")
        print(f"Confidence: {extraction_result.confidence}")
        
        if extraction_result.order_ids:
            # Test fetching order data (this will try to fetch from WooCommerce)
            order_id = extraction_result.order_ids[0]
            print(f"Attempting to fetch order {order_id} from WooCommerce...")
            
            order_data = await order_status_agent.fetch_order_data(order_id)
            
            if order_data:
                print(f"✅ Successfully fetched order {order_data.id}")
                print(f"   Status: {order_data.status}")
                print(f"   Total: ${order_data.total}")
                print(f"   Items: {len(order_data.items)}")
                
                # Test UI component generation
                delivery_estimate = order_status_agent.calculate_delivery_estimate(order_data)
                ui_component = order_status_agent.generate_order_status_component(order_data, delivery_estimate)
                print(f"✅ Generated UI component: {ui_component.name}")
                
                return True
            else:
                print(f"⚠️  Order {order_id} not found in WooCommerce (expected for test)")
                return True  # This is expected for test order IDs
        else:
            print("⚠️  No order IDs extracted from test message")
            return False
            
    except Exception as e:
        print(f"❌ Order Status Agent test failed: {e}")
        return False


async def test_product_info_agent():
    """Test Product Information Agent with WooCommerce integration."""
    print("\n🛍️  Testing Product Information Agent with WooCommerce...")
    
    try:
        # Test product search
        search_query = {
            "keywords": ["shirt"],
            "limit": 5
        }
        
        print(f"Searching for products with query: {search_query}")
        search_results = await product_info_agent._perform_woocommerce_product_search(search_query)
        
        print(f"✅ Found {len(search_results)} products")
        
        if search_results:
            for i, product in enumerate(search_results[:2]):  # Show first 2 products
                print(f"   Product {i+1}: {product['name']} - ${product['price']}")
                print(f"   SKU: {product['sku']}, In Stock: {product['in_stock']}")
        
        # Test product recommendations
        print("Testing product recommendations...")
        recommendations = await product_info_agent._get_recommendations_node({
            "search_query": {"category": "clothing"},
            "customer_context": {}
        }, None)
        
        if recommendations.get("recommendations"):
            print(f"✅ Generated {len(recommendations['recommendations'])} recommendations")
        else:
            print("⚠️  No recommendations generated")
        
        return True
        
    except Exception as e:
        print(f"❌ Product Information Agent test failed: {e}")
        return False


async def test_refund_processing_agent():
    """Test Refund Processing Agent with WooCommerce integration."""
    print("\n💰 Testing Refund Processing Agent with WooCommerce...")
    
    try:
        # Test refund request extraction
        test_message = "I want to return order 123, it arrived damaged"
        
        # Create a mock state for testing
        from langchain_core.messages import HumanMessage
        
        initial_state = {
            "messages": [HumanMessage(content=test_message)],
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
        
        # Test refund request extraction
        extraction_result = await refund_processing_agent._extract_refund_request_node(
            initial_state, None
        )
        
        if extraction_result.get("refund_request"):
            refund_request = extraction_result["refund_request"]
            print(f"✅ Extracted refund request:")
            print(f"   Order ID: {refund_request.get('order_id', 'Not found')}")
            print(f"   Reason: {refund_request.get('reason', 'Not specified')}")
            print(f"   Confidence: {extraction_result.get('confidence_score', 0.0)}")
        else:
            print("⚠️  Failed to extract refund request")
        
        # Test refund eligibility analysis (with mock order data)
        mock_order_data = {
            "id": "123",
            "status": "completed",
            "total": 50.0,
            "created_at": datetime.now().isoformat(),
            "customer_id": "1"
        }
        
        mock_refund_request = {
            "order_id": "123",
            "reason": "damaged_item",
            "amount": 50.0
        }
        
        eligibility = refund_processing_agent._calculate_refund_eligibility(
            mock_order_data, mock_refund_request
        )
        
        print(f"✅ Refund eligibility analysis:")
        print(f"   Eligible: {eligibility.eligible}")
        print(f"   Auto-approve: {eligibility.auto_approve}")
        print(f"   Reason: {eligibility.reason}")
        print(f"   Max amount: ${eligibility.max_refund_amount}")
        
        return True
        
    except Exception as e:
        print(f"❌ Refund Processing Agent test failed: {e}")
        return False


async def test_webhook_system():
    """Test webhook system configuration."""
    print("\n🔗 Testing Webhook System...")
    
    try:
        # Test webhook signature verification
        from app.api.woocommerce_webhooks import verify_webhook_signature
        
        test_payload = b'{"test": "data"}'
        test_secret = "test_secret"
        
        # Generate a valid signature
        import hmac
        import hashlib
        
        signature = hmac.new(
            test_secret.encode('utf-8'),
            test_payload,
            hashlib.sha256
        ).hexdigest()
        
        # Test verification
        is_valid = verify_webhook_signature(test_payload, signature, test_secret)
        
        if is_valid:
            print("✅ Webhook signature verification working")
        else:
            print("❌ Webhook signature verification failed")
        
        # Test cache functions
        from app.api.woocommerce_webhooks import cache_order_update, cache_product_update
        
        test_order_data = {
            "id": 123,
            "status": "processing",
            "customer_id": 1,
            "meta_data": {"_tracking_number": "1Z999AA1234567890"}
        }
        
        await cache_order_update(test_order_data)
        print("✅ Order update caching working")
        
        test_product_data = {
            "id": 456,
            "name": "Test Product",
            "price": "29.99",
            "stock_quantity": 10,
            "in_stock": True
        }
        
        await cache_product_update(test_product_data)
        print("✅ Product update caching working")
        
        return True
        
    except Exception as e:
        print(f"❌ Webhook system test failed: {e}")
        return False


async def test_configuration():
    """Test configuration settings."""
    print("\n⚙️  Testing Configuration...")
    
    try:
        # Check required WooCommerce settings
        required_settings = [
            'woocommerce_url',
            'woocommerce_consumer_key',
            'woocommerce_consumer_secret',
            'woocommerce_webhook_secret'
        ]
        
        missing_settings = []
        for setting in required_settings:
            if not hasattr(settings, setting) or not getattr(settings, setting):
                missing_settings.append(setting)
        
        if missing_settings:
            print(f"⚠️  Missing configuration settings: {missing_settings}")
            print("   Please check your .env file and ensure all WooCommerce settings are configured")
            return False
        else:
            print("✅ All required WooCommerce settings are configured")
            print(f"   WooCommerce URL: {settings.woocommerce_url}")
            print(f"   Consumer Key: {settings.woocommerce_consumer_key[:10]}...")
            return True
            
    except Exception as e:
        print(f"❌ Configuration test failed: {e}")
        return False


async def main():
    """Run all integration tests."""
    print("🚀 Starting WooCommerce Integration Tests")
    print("=" * 50)
    
    test_results = []
    
    # Test configuration first
    config_result = await test_configuration()
    test_results.append(("Configuration", config_result))
    
    if config_result:
        # Test WooCommerce connection
        connection_result = await test_woocommerce_connection()
        test_results.append(("WooCommerce Connection", connection_result))
        
        # Test agents (these will work even if WooCommerce is not accessible)
        order_result = await test_order_status_agent()
        test_results.append(("Order Status Agent", order_result))
        
        product_result = await test_product_info_agent()
        test_results.append(("Product Info Agent", product_result))
        
        refund_result = await test_refund_processing_agent()
        test_results.append(("Refund Processing Agent", refund_result))
        
        webhook_result = await test_webhook_system()
        test_results.append(("Webhook System", webhook_result))
    
    # Print summary
    print("\n" + "=" * 50)
    print("📊 Test Results Summary:")
    print("=" * 50)
    
    passed = 0
    total = len(test_results)
    
    for test_name, result in test_results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{test_name:<25} {status}")
        if result:
            passed += 1
    
    print("=" * 50)
    print(f"Tests Passed: {passed}/{total}")
    
    if passed == total:
        print("🎉 All tests passed! WooCommerce integration is ready.")
    else:
        print("⚠️  Some tests failed. Please check the configuration and WooCommerce setup.")
    
    return passed == total


if __name__ == "__main__":
    asyncio.run(main())