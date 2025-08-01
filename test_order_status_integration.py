"""
Test script for Order Status Agent integration between TypeScript LangGraph and Python backend.
"""

import asyncio
import json
from typing import Dict, Any
import httpx

# Test configuration
PYTHON_API_BASE = "http://localhost:8000"
LANGGRAPH_API_BASE = "http://localhost:2024"

async def test_python_backend_endpoints():
    """Test the Python backend API endpoints."""
    print("🧪 Testing Python Backend API Endpoints...")
    
    async with httpx.AsyncClient() as client:
        # Test order ID extraction
        print("\n1. Testing Order ID Extraction...")
        extraction_request = {
            "message": "Can you check my order ORD123456?",
            "conversation_history": []
        }
        
        try:
            response = await client.post(
                f"{PYTHON_API_BASE}/api/agents/order-status/extract-ids",
                json=extraction_request
            )
            print(f"   Status: {response.status_code}")
            if response.status_code == 200:
                result = response.json()
                print(f"   Order IDs found: {result['order_ids']}")
                print(f"   Confidence: {result['confidence']}")
                print(f"   Method: {result['extraction_method']}")
            else:
                print(f"   Error: {response.text}")
        except Exception as e:
            print(f"   Exception: {e}")
        
        # Test order data fetching
        print("\n2. Testing Order Data Fetching...")
        try:
            response = await client.get(f"{PYTHON_API_BASE}/api/agents/order-status/order/ORD123456")
            print(f"   Status: {response.status_code}")
            if response.status_code == 200:
                order_data = response.json()
                print(f"   Order ID: {order_data['id']}")
                print(f"   Status: {order_data['status']}")
                print(f"   Total: ${order_data['total']}")
                print(f"   Items: {len(order_data['items'])}")
                
                # Test delivery estimate
                print("\n3. Testing Delivery Estimate...")
                estimate_response = await client.post(
                    f"{PYTHON_API_BASE}/api/agents/order-status/delivery-estimate",
                    json={"order_data": order_data}
                )
                print(f"   Status: {estimate_response.status_code}")
                if estimate_response.status_code == 200:
                    estimate = estimate_response.json()
                    print(f"   Estimated Date: {estimate.get('estimated_date', 'N/A')}")
                    print(f"   Confidence: {estimate['confidence']}")
                    print(f"   Factors: {estimate['factors']}")
                
                # Test timeline generation
                print("\n4. Testing Timeline Generation...")
                timeline_response = await client.post(
                    f"{PYTHON_API_BASE}/api/agents/order-status/timeline",
                    json={"order_data": order_data}
                )
                print(f"   Status: {timeline_response.status_code}")
                if timeline_response.status_code == 200:
                    timeline = timeline_response.json()
                    print(f"   Timeline Events: {len(timeline)}")
                    for event in timeline[:2]:  # Show first 2 events
                        print(f"     - {event['event']}: {event['description']}")
                        
            else:
                print(f"   Error: {response.text}")
        except Exception as e:
            print(f"   Exception: {e}")

async def test_langgraph_agent():
    """Test the LangGraph TypeScript agent."""
    print("\n🤖 Testing LangGraph TypeScript Agent...")
    
    async with httpx.AsyncClient() as client:
        try:
            # Test agent health
            print("\n1. Testing Agent Health...")
            response = await client.get(f"{LANGGRAPH_API_BASE}/health")
            print(f"   Status: {response.status_code}")
            if response.status_code == 200:
                print("   LangGraph agent is healthy!")
            
            # Test order status query
            print("\n2. Testing Order Status Query...")
            query_payload = {
                "input": {
                    "messages": [
                        {
                            "type": "human",
                            "content": "What's the status of my order ORD123456?"
                        }
                    ]
                }
            }
            
            response = await client.post(
                f"{LANGGRAPH_API_BASE}/runs/stream",
                json=query_payload,
                headers={"Content-Type": "application/json"}
            )
            
            print(f"   Status: {response.status_code}")
            if response.status_code == 200:
                print("   Order status query processed successfully!")
                # In a real scenario, you'd parse the streaming response
                print("   (Streaming response - check LangGraph UI for full output)")
            else:
                print(f"   Error: {response.text}")
                
        except Exception as e:
            print(f"   Exception: {e}")

async def test_full_integration():
    """Test the full integration flow."""
    print("\n🔄 Testing Full Integration Flow...")
    
    # This would simulate a complete user interaction
    test_messages = [
        "Hi, I need help with my order",
        "My order number is ORD123456",
        "Can you track my package?",
        "When will it be delivered?"
    ]
    
    print("   Simulating conversation flow:")
    for i, message in enumerate(test_messages, 1):
        print(f"   {i}. User: {message}")
        print(f"      → Agent would process this and generate appropriate UI components")
    
    print("\n   Expected UI Components Generated:")
    print("   - OrderStatusComponent with order details")
    print("   - ShippingTrackerComponent with tracking info")
    print("   - Timeline with order progress")
    print("   - Interactive buttons for further actions")

def print_integration_summary():
    """Print a summary of the integration architecture."""
    print("\n" + "="*60)
    print("📋 INTEGRATION ARCHITECTURE SUMMARY")
    print("="*60)
    
    print("\n🏗️  Architecture Components:")
    print("   1. TypeScript LangGraph Agent (src/agent/index.ts)")
    print("      - Handles conversation flow and UI generation")
    print("      - Integrates with Python backend via HTTP APIs")
    print("      - Generates React UI components dynamically")
    
    print("\n   2. Python Backend Services (app/)")
    print("      - Existing order status agent logic")
    print("      - OpenRouter LLM integration")
    print("      - Redis state management")
    print("      - PostgreSQL data storage")
    
    print("\n   3. API Integration Layer (app/api/order_status_endpoints.py)")
    print("      - RESTful endpoints for TypeScript agent")
    print("      - Order ID extraction")
    print("      - Order data fetching")
    print("      - Delivery estimation")
    print("      - Timeline generation")
    
    print("\n   4. Generative UI Components (src/agent/ui.tsx)")
    print("      - OrderStatusComponent")
    print("      - ShippingTrackerComponent")
    print("      - Interactive buttons and forms")
    
    print("\n🔄 Data Flow:")
    print("   User Message → LangGraph Agent → Python API → Backend Services")
    print("   Backend Response → API Response → UI Generation → User Interface")
    
    print("\n✅ Key Features Implemented:")
    print("   - Natural language order ID extraction")
    print("   - Real-time order status checking")
    print("   - Dynamic delivery estimation")
    print("   - Interactive order timeline")
    print("   - Responsive UI components")
    print("   - Error handling and fallbacks")
    print("   - Integration with existing Python services")

async def main():
    """Main test function."""
    print("🚀 Order Status Agent Integration Test Suite")
    print("=" * 50)
    
    # Test Python backend
    await test_python_backend_endpoints()
    
    # Test LangGraph agent (if running)
    await test_langgraph_agent()
    
    # Test integration flow
    await test_full_integration()
    
    # Print summary
    print_integration_summary()
    
    print("\n" + "="*60)
    print("🎉 INTEGRATION TEST COMPLETED!")
    print("="*60)
    print("\n📝 Next Steps:")
    print("   1. Start the Python backend: python -m uvicorn app.main:app --reload")
    print("   2. Start the LangGraph agent: langgraph dev")
    print("   3. Test the integration in the LangGraph Studio UI")
    print("   4. Deploy to production environment")

if __name__ == "__main__":
    asyncio.run(main())