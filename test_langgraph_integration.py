"""Test suite for LangGraph TypeScript agent integration with Python backend."""

import asyncio
import pytest
from datetime import datetime

try:
    from fastapi.testclient import TestClient
except ImportError:
    # Fallback for older FastAPI versions
    from starlette.testclient import TestClient

from app.main import app
from app.agents.product_info_agent import ProductSearchQuery, RecommendationContext
from app.models import Message, MessageRole, CustomerContext, CustomerTier


class TestLangGraphIntegration:
    """Test cases for LangGraph TypeScript agent integration."""
    
    def setup_method(self):
        """Set up test fixtures."""
        try:
            self.client = TestClient(app)
        except TypeError:
            # Try alternative initialization
            from starlette.testclient import TestClient as StarletteTestClient
            self.client = StarletteTestClient(app)
        
        # Test data
        self.test_message = "show me wireless headphones under $100"
        self.test_conversation_history = [
            {
                "id": "msg_1",
                "role": "user",
                "content": "Hi, I'm looking for electronics",
                "timestamp": datetime.now().isoformat(),
                "metadata": {}
            }
        ]
        self.test_customer_context = {
            "customer_id": "CUST001",
            "email": "test@example.com",
            "name": "Test Customer",
            "support_tier": "standard",
            "order_history": [],
            "preferences": {
                "communication_channel": "chat",
                "language": "en",
                "timezone": "UTC",
                "ui_theme": "auto"
            },
            "created_at": datetime.now().isoformat(),
            "last_active": datetime.now().isoformat()
        }

    def test_parse_search_endpoint(self):
        """Test the parse search query endpoint."""
        request_data = {
            "message": self.test_message,
            "conversation_history": self.test_conversation_history
        }
        
        response = self.client.post("/api/parse-search", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure
        assert "keywords" in data
        assert "search_type" in data
        assert "sort_by" in data
        assert "limit" in data
        
        # Verify parsed content
        assert isinstance(data["keywords"], list)
        assert len(data["keywords"]) > 0
        assert "headphones" in [kw.lower() for kw in data["keywords"]]

    def test_search_products_endpoint(self):
        """Test the search products endpoint."""
        search_query = {
            "keywords": ["wireless", "headphones"],
            "category": None,
            "brand": None,
            "min_price": None,
            "max_price": 100.0,
            "features": [],
            "sort_by": "relevance",
            "limit": 10,
            "search_type": "keyword"
        }
        
        request_data = {
            "search_query": search_query
        }
        
        response = self.client.post("/api/search-products", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure
        assert "products" in data
        assert "total_count" in data
        assert "search_query" in data
        assert "search_time_ms" in data
        assert "suggestions" in data
        assert "filters_applied" in data
        
        # Verify search results
        assert isinstance(data["products"], list)
        assert data["total_count"] >= 0
        assert data["search_time_ms"] >= 0

    def test_generate_recommendations_endpoint(self):
        """Test the generate recommendations endpoint."""
        context = {
            "customer_id": "CUST001",
            "current_product_id": None,
            "order_history": [],
            "browsing_history": [],
            "recommendation_type": "general"
        }
        
        request_data = {
            "context": context,
            "customer_context": self.test_customer_context
        }
        
        response = self.client.post("/api/generate-recommendations", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure
        assert "products" in data
        assert "recommendation_type" in data
        assert "confidence" in data
        assert "reasoning" in data
        assert "context" in data
        
        # Verify recommendations
        assert isinstance(data["products"], list)
        assert data["confidence"] > 0
        assert data["recommendation_type"] == "general"

    def test_check_inventory_endpoint(self):
        """Test the check inventory endpoint."""
        request_data = {
            "product_id": "PROD001",
            "variant_id": None
        }
        
        response = self.client.post("/api/check-inventory", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure
        assert "available" in data
        assert "quantity" in data
        assert "product_id" in data
        assert "last_updated" in data
        
        # Verify inventory data
        assert isinstance(data["available"], bool)
        assert isinstance(data["quantity"], int)
        assert data["product_id"] == "PROD001"

    def test_check_inventory_with_variant_endpoint(self):
        """Test the check inventory endpoint with variant."""
        request_data = {
            "product_id": "PROD001",
            "variant_id": "VAR001"
        }
        
        response = self.client.post("/api/check-inventory", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure
        assert "available" in data
        assert "quantity" in data
        assert "variant_id" in data
        assert "last_updated" in data
        
        # Verify inventory data
        assert data["variant_id"] == "VAR001"

    def test_get_product_by_id_endpoint(self):
        """Test the get product by ID endpoint."""
        response = self.client.get("/api/product/PROD001")
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure
        assert "id" in data
        assert "name" in data
        assert "description" in data
        assert "price" in data
        assert "sku" in data
        assert "inventory" in data
        assert "images" in data
        assert "variants" in data
        assert "categories" in data
        assert "tags" in data
        
        # Verify product data
        assert data["id"] == "PROD001"
        assert data["name"] == "Wireless Bluetooth Headphones"
        assert data["price"] == 99.99

    def test_get_product_by_id_not_found(self):
        """Test the get product by ID endpoint with non-existent product."""
        response = self.client.get("/api/product/NONEXISTENT")
        
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data
        assert data["detail"] == "Product not found"

    def test_process_product_query_endpoint(self):
        """Test the complete product query processing endpoint."""
        request_data = {
            "message": self.test_message,
            "conversation_id": "conv_123",
            "customer_context": self.test_customer_context
        }
        
        response = self.client.post("/api/process-product-query", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure
        assert "message" in data
        assert "products_found" in data
        assert "search_result" in data
        assert "suggested_actions" in data
        
        # Verify processing result
        assert isinstance(data["products_found"], bool)
        assert isinstance(data["suggested_actions"], list)

    def test_parse_search_with_empty_message(self):
        """Test parse search with empty message."""
        request_data = {
            "message": "",
            "conversation_history": []
        }
        
        response = self.client.post("/api/parse-search", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Should still return valid structure even with empty message
        assert "keywords" in data
        assert "search_type" in data

    def test_search_products_with_no_results(self):
        """Test search products with query that returns no results."""
        search_query = {
            "keywords": ["nonexistent", "impossible", "product"],
            "category": None,
            "brand": None,
            "min_price": None,
            "max_price": None,
            "features": [],
            "sort_by": "relevance",
            "limit": 10,
            "search_type": "keyword"
        }
        
        request_data = {
            "search_query": search_query
        }
        
        response = self.client.post("/api/search-products", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Should return empty results with suggestions
        assert data["total_count"] == 0
        assert len(data["products"]) == 0
        assert len(data["suggestions"]) > 0

    def test_generate_recommendations_similar_products(self):
        """Test generate recommendations for similar products."""
        context = {
            "customer_id": "CUST001",
            "current_product_id": "PROD001",
            "order_history": [],
            "browsing_history": [],
            "recommendation_type": "similar"
        }
        
        request_data = {
            "context": context,
            "customer_context": None
        }
        
        response = self.client.post("/api/generate-recommendations", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify similar recommendations
        assert data["recommendation_type"] == "similar"
        assert data["confidence"] > 0
        
        # Should not include the original product
        product_ids = [p["id"] for p in data["products"]]
        assert "PROD001" not in product_ids

    def test_check_inventory_nonexistent_product(self):
        """Test check inventory for non-existent product."""
        request_data = {
            "product_id": "NONEXISTENT",
            "variant_id": None
        }
        
        response = self.client.post("/api/check-inventory", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Should return unavailable with error
        assert data["available"] is False
        assert "error" in data

    def test_api_error_handling(self):
        """Test API error handling with invalid data."""
        # Test with invalid search query structure
        request_data = {
            "search_query": {
                "invalid_field": "invalid_value"
            }
        }
        
        response = self.client.post("/api/search-products", json=request_data)
        
        assert response.status_code == 500
        data = response.json()
        assert "detail" in data

    def test_conversation_history_parsing(self):
        """Test conversation history parsing with various message formats."""
        # Test with valid and invalid messages mixed
        conversation_history = [
            {
                "id": "msg_1",
                "role": "user",
                "content": "Valid message",
                "timestamp": datetime.now().isoformat(),
                "metadata": {}
            },
            {
                "invalid": "message"  # This should be skipped
            },
            {
                "id": "msg_2",
                "role": "assistant",
                "content": "Another valid message",
                "timestamp": datetime.now().isoformat(),
                "metadata": {}
            }
        ]
        
        request_data = {
            "message": "test message",
            "conversation_history": conversation_history
        }
        
        response = self.client.post("/api/parse-search", json=request_data)
        
        assert response.status_code == 200
        # Should succeed despite invalid message in history

    def test_customer_context_parsing(self):
        """Test customer context parsing with various formats."""
        # Test with minimal customer context
        minimal_context = {
            "customer_id": "CUST001",
            "email": "test@example.com",
            "created_at": datetime.now().isoformat(),
            "last_active": datetime.now().isoformat()
        }
        
        request_data = {
            "context": {
                "customer_id": "CUST001",
                "recommendation_type": "general"
            },
            "customer_context": minimal_context
        }
        
        response = self.client.post("/api/generate-recommendations", json=request_data)
        
        assert response.status_code == 200
        # Should succeed with minimal context

    def test_health_check_endpoint(self):
        """Test the health check endpoint."""
        response = self.client.get("/health")
        
        # Note: This might fail if services aren't running, but structure should be correct
        data = response.json()
        
        assert "status" in data
        assert "services" in data
        assert "version" in data
        
        services = data["services"]
        assert "database" in services
        assert "redis" in services
        assert "openrouter" in services

    def test_root_endpoint(self):
        """Test the root endpoint."""
        response = self.client.get("/")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "name" in data
        assert "version" in data
        assert "status" in data
        assert "message" in data
        
        assert data["status"] == "running"


def run_integration_tests():
    """Run all integration tests."""
    print("Running LangGraph Integration tests...")
    
    test_instance = TestLangGraphIntegration()
    
    # List of all test methods
    tests = [
        test_instance.test_parse_search_endpoint,
        test_instance.test_search_products_endpoint,
        test_instance.test_generate_recommendations_endpoint,
        test_instance.test_check_inventory_endpoint,
        test_instance.test_check_inventory_with_variant_endpoint,
        test_instance.test_get_product_by_id_endpoint,
        test_instance.test_get_product_by_id_not_found,
        test_instance.test_process_product_query_endpoint,
        test_instance.test_parse_search_with_empty_message,
        test_instance.test_search_products_with_no_results,
        test_instance.test_generate_recommendations_similar_products,
        test_instance.test_check_inventory_nonexistent_product,
        test_instance.test_api_error_handling,
        test_instance.test_conversation_history_parsing,
        test_instance.test_customer_context_parsing,
        test_instance.test_health_check_endpoint,
        test_instance.test_root_endpoint,
    ]
    
    failed_tests = []
    
    for test in tests:
        try:
            test_instance.setup_method()
            test()
            print(f"✓ {test.__name__}")
        except Exception as e:
            print(f"✗ {test.__name__}: {e}")
            failed_tests.append(test.__name__)
    
    print(f"\nIntegration Test Results: {len(tests) - len(failed_tests)}/{len(tests)} passed")
    
    if failed_tests:
        print(f"Failed tests: {failed_tests}")
        return False
    else:
        print("All integration tests passed!")
        return True


if __name__ == "__main__":
    success = run_integration_tests()
    exit(0 if success else 1)