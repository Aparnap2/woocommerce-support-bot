"""Test suite for Product Information Agent."""

import asyncio
import pytest
from datetime import datetime

from app.agents.product_info_agent import (
    ProductInfoAgent, ProductSearchQuery, SearchType, SortOption,
    RecommendationContext, ProductInfoResponse
)
from app.models import (
    EcommerceAgentState, Message, MessageRole, CustomerContext, 
    CustomerTier, OrderSummary
)


class TestProductInfoAgent:
    """Test cases for Product Information Agent."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.agent = ProductInfoAgent()
        
        # Create test state
        self.test_state = EcommerceAgentState()
        self.test_state.customer_context = CustomerContext(
            customer_id="CUST001",
            email="test@example.com",
            name="Test Customer",
            support_tier=CustomerTier.STANDARD,
            order_history=[
                OrderSummary(
                    order_id="ORD123",
                    total=99.99,
                    status="delivered",
                    created_at=datetime.now(),
                    item_count=1
                )
            ]
        )

    def test_fallback_parse_search_basic_keywords(self):
        """Test basic keyword extraction from search query."""
        message = "show me wireless headphones"
        query = self.agent._fallback_parse_search(message)
        
        assert "wireless" in query.keywords
        assert "headphones" in query.keywords
        assert query.search_type == SearchType.KEYWORD

    def test_fallback_parse_search_with_price(self):
        """Test price range extraction from search query."""
        message = "find headphones under $100"
        query = self.agent._fallback_parse_search(message)
        
        assert "headphones" in query.keywords
        assert query.max_price == 100.0
        assert query.min_price is None

    def test_fallback_parse_search_price_range(self):
        """Test price range extraction."""
        message = "show products from $50 to $150"
        query = self.agent._fallback_parse_search(message)
        
        assert query.min_price == 50.0
        assert query.max_price == 150.0

    def test_fallback_parse_search_sorting(self):
        """Test sorting preference detection."""
        message = "show me cheapest headphones"
        query = self.agent._fallback_parse_search(message)
        
        assert query.sort_by == SortOption.PRICE_LOW_HIGH
        assert "headphones" in query.keywords

    def test_matches_search_criteria_keywords(self):
        """Test product matching with keywords."""
        product = self.agent.mock_products["PROD001"]  # Wireless Bluetooth Headphones
        
        query = ProductSearchQuery(
            keywords=["wireless", "headphones"],
            search_type=SearchType.KEYWORD
        )
        
        assert self.agent._matches_search_criteria(product, query) is True

    def test_matches_search_criteria_price_range(self):
        """Test product matching with price range."""
        product = self.agent.mock_products["PROD001"]  # $99.99
        
        # Should match
        query = ProductSearchQuery(
            keywords=["headphones"],
            min_price=50.0,
            max_price=150.0
        )
        assert self.agent._matches_search_criteria(product, query) is True
        
        # Should not match - too expensive
        query = ProductSearchQuery(
            keywords=["headphones"],
            max_price=50.0
        )
        assert self.agent._matches_search_criteria(product, query) is False

    def test_matches_search_criteria_category(self):
        """Test product matching with category."""
        product = self.agent.mock_products["PROD001"]  # Electronics category
        
        query = ProductSearchQuery(
            keywords=["headphones"],
            category="electronics"
        )
        
        assert self.agent._matches_search_criteria(product, query) is True

    def test_sort_products_by_price(self):
        """Test product sorting by price."""
        products = list(self.agent.mock_products.values())
        
        # Sort by price low to high
        sorted_products = self.agent._sort_products(products, SortOption.PRICE_LOW_HIGH)
        prices = [p.price for p in sorted_products]
        assert prices == sorted(prices)
        
        # Sort by price high to low
        sorted_products = self.agent._sort_products(products, SortOption.PRICE_HIGH_LOW)
        prices = [p.price for p in sorted_products]
        assert prices == sorted(prices, reverse=True)

    def test_sort_products_by_rating(self):
        """Test product sorting by rating."""
        products = list(self.agent.mock_products.values())
        
        sorted_products = self.agent._sort_products(products, SortOption.RATING)
        ratings = [p.reviews.average_rating if p.reviews else 0 for p in sorted_products]
        assert ratings == sorted(ratings, reverse=True)

    def test_find_similar_products(self):
        """Test finding similar products."""
        product = self.agent.mock_products["PROD001"]  # Wireless Bluetooth Headphones
        similar = self.agent._find_similar_products(product)
        
        # Should find products with overlapping categories/tags
        assert len(similar) >= 0
        for similar_product in similar:
            assert similar_product.id != product.id

    def test_find_complementary_products(self):
        """Test finding complementary products."""
        product = self.agent.mock_products["PROD001"]  # Headphones
        complementary = self.agent._find_complementary_products(product)
        
        # Should find products that complement headphones
        assert len(complementary) >= 0
        for comp_product in complementary:
            assert comp_product.id != product.id

    def test_get_trending_products(self):
        """Test getting trending products."""
        trending = self.agent._get_trending_products()
        
        assert len(trending) > 0
        # Should be sorted by review count (descending)
        review_counts = [p.reviews.total_reviews if p.reviews else 0 for p in trending]
        assert review_counts == sorted(review_counts, reverse=True)

    def test_get_popular_products(self):
        """Test getting popular products."""
        popular = self.agent._get_popular_products()
        
        assert len(popular) > 0
        # Should be sorted by rating * review count
        scores = [(p.reviews.average_rating if p.reviews else 0) * (p.reviews.total_reviews if p.reviews else 0) for p in popular]
        assert scores == sorted(scores, reverse=True)

    @pytest.mark.asyncio
    async def test_search_products_basic(self):
        """Test basic product search."""
        query = ProductSearchQuery(
            keywords=["headphones"],
            search_type=SearchType.KEYWORD
        )
        
        result = await self.agent.search_products(query)
        
        assert result.total_count >= 0
        assert len(result.products) <= query.limit
        assert result.search_time_ms >= 0
        
        # Should find headphones
        if result.products:
            headphone_found = any("headphone" in p.name.lower() for p in result.products)
            assert headphone_found

    @pytest.mark.asyncio
    async def test_search_products_with_filters(self):
        """Test product search with filters."""
        query = ProductSearchQuery(
            keywords=["headphones"],
            max_price=100.0,
            sort_by=SortOption.PRICE_LOW_HIGH
        )
        
        result = await self.agent.search_products(query)
        
        # All results should be under $100
        for product in result.products:
            assert product.price <= 100.0
        
        # Should be sorted by price
        if len(result.products) > 1:
            prices = [p.price for p in result.products]
            assert prices == sorted(prices)

    @pytest.mark.asyncio
    async def test_search_products_no_results(self):
        """Test product search with no results."""
        query = ProductSearchQuery(
            keywords=["nonexistent", "product"],
            search_type=SearchType.KEYWORD
        )
        
        result = await self.agent.search_products(query)
        
        assert result.total_count == 0
        assert len(result.products) == 0
        assert len(result.suggestions) > 0

    @pytest.mark.asyncio
    async def test_generate_recommendations_general(self):
        """Test general product recommendations."""
        context = RecommendationContext(
            customer_id="CUST001",
            recommendation_type="general"
        )
        
        result = await self.agent.generate_recommendations(context, self.test_state.customer_context)
        
        assert len(result.products) > 0
        assert result.confidence > 0
        assert result.reasoning is not None
        assert result.recommendation_type == "general"

    @pytest.mark.asyncio
    async def test_generate_recommendations_similar(self):
        """Test similar product recommendations."""
        context = RecommendationContext(
            current_product_id="PROD001",
            recommendation_type="similar"
        )
        
        result = await self.agent.generate_recommendations(context)
        
        assert result.recommendation_type == "similar"
        # Should not include the original product
        product_ids = [p.id for p in result.products]
        assert "PROD001" not in product_ids

    @pytest.mark.asyncio
    async def test_generate_recommendations_trending(self):
        """Test trending product recommendations."""
        context = RecommendationContext(
            recommendation_type="trending"
        )
        
        result = await self.agent.generate_recommendations(context)
        
        assert result.recommendation_type == "trending"
        assert len(result.products) > 0

    def test_generate_product_info_component(self):
        """Test product info UI component generation."""
        # Create mock search result
        products = [self.agent.mock_products["PROD001"]]
        query = ProductSearchQuery(keywords=["headphones"])
        
        from app.agents.product_info_agent import ProductSearchResult
        search_result = ProductSearchResult(
            products=products,
            total_count=1,
            search_query=query,
            search_time_ms=100,
            suggestions=[],
            filters_applied={}
        )
        
        ui_component = self.agent.generate_product_info_component(search_result)
        
        assert ui_component.name.value == "productInfo"
        assert "products" in ui_component.props
        assert len(ui_component.props["products"]) == 1
        assert ui_component.props["totalCount"] == 1
        assert ui_component.props["searchTimeMs"] == 100

    def test_generate_product_carousel_component(self):
        """Test product carousel UI component generation."""
        products = list(self.agent.mock_products.values())[:3]
        
        ui_component = self.agent.generate_product_carousel_component(products, "Featured Products")
        
        assert ui_component.name.value == "productCarousel"
        assert ui_component.props["title"] == "Featured Products"
        assert len(ui_component.props["products"]) == 3

    @pytest.mark.asyncio
    async def test_process_product_search_query_success(self):
        """Test successful product search query processing."""
        message = "show me wireless headphones"
        
        response = await self.agent.process_product_search_query(message, self.test_state)
        
        assert response.products_found is True
        assert response.search_result is not None
        assert response.ui_component is not None
        assert len(response.suggested_actions) > 0
        assert "headphones" in response.message.lower() or "found" in response.message.lower()

    @pytest.mark.asyncio
    async def test_process_product_search_query_no_results(self):
        """Test product search query with no results."""
        message = "find nonexistent impossible product"
        
        response = await self.agent.process_product_search_query(message, self.test_state)
        
        assert response.products_found is False
        assert response.search_result is not None
        assert len(response.search_result.suggestions) > 0
        assert len(response.suggested_actions) > 0

    @pytest.mark.asyncio
    async def test_get_product_by_id(self):
        """Test getting product by ID."""
        product = await self.agent.get_product_by_id("PROD001")
        
        assert product is not None
        assert product.id == "PROD001"
        assert product.name == "Wireless Bluetooth Headphones"

    @pytest.mark.asyncio
    async def test_get_product_by_id_not_found(self):
        """Test getting non-existent product by ID."""
        product = await self.agent.get_product_by_id("NONEXISTENT")
        
        assert product is None

    @pytest.mark.asyncio
    async def test_check_inventory_product(self):
        """Test inventory check for product."""
        inventory = await self.agent.check_inventory("PROD001")
        
        assert "available" in inventory
        assert "quantity" in inventory
        assert "product_id" in inventory
        assert inventory["product_id"] == "PROD001"

    @pytest.mark.asyncio
    async def test_check_inventory_variant(self):
        """Test inventory check for product variant."""
        inventory = await self.agent.check_inventory("PROD001", "VAR001")
        
        assert "available" in inventory
        assert "quantity" in inventory
        assert "variant_id" in inventory
        assert inventory["variant_id"] == "VAR001"

    @pytest.mark.asyncio
    async def test_check_inventory_not_found(self):
        """Test inventory check for non-existent product."""
        inventory = await self.agent.check_inventory("NONEXISTENT")
        
        assert inventory["available"] is False
        assert "error" in inventory

    def test_get_product_actions(self):
        """Test getting suggested product actions."""
        product = self.agent.mock_products["PROD001"]
        actions = self.agent._get_product_actions(product)
        
        assert len(actions) > 0
        assert any("View details" in action for action in actions)
        assert any("Add to cart" in action for action in actions)

    def test_get_product_actions_no_product(self):
        """Test getting actions when no product provided."""
        actions = self.agent._get_product_actions(None)
        
        assert len(actions) > 0
        assert any("search" in action.lower() for action in actions)


def run_tests():
    """Run all tests."""
    import sys
    
    # Run the tests
    test_instance = TestProductInfoAgent()
    
    # Setup
    test_instance.setup_method()
    
    # Run synchronous tests
    sync_tests = [
        test_instance.test_fallback_parse_search_basic_keywords,
        test_instance.test_fallback_parse_search_with_price,
        test_instance.test_fallback_parse_search_price_range,
        test_instance.test_fallback_parse_search_sorting,
        test_instance.test_matches_search_criteria_keywords,
        test_instance.test_matches_search_criteria_price_range,
        test_instance.test_matches_search_criteria_category,
        test_instance.test_sort_products_by_price,
        test_instance.test_sort_products_by_rating,
        test_instance.test_find_similar_products,
        test_instance.test_find_complementary_products,
        test_instance.test_get_trending_products,
        test_instance.test_get_popular_products,
        test_instance.test_generate_product_info_component,
        test_instance.test_generate_product_carousel_component,
        test_instance.test_get_product_actions,
        test_instance.test_get_product_actions_no_product,
    ]
    
    # Run async tests
    async_tests = [
        test_instance.test_search_products_basic,
        test_instance.test_search_products_with_filters,
        test_instance.test_search_products_no_results,
        test_instance.test_generate_recommendations_general,
        test_instance.test_generate_recommendations_similar,
        test_instance.test_generate_recommendations_trending,
        test_instance.test_process_product_search_query_success,
        test_instance.test_process_product_search_query_no_results,
        test_instance.test_get_product_by_id,
        test_instance.test_get_product_by_id_not_found,
        test_instance.test_check_inventory_product,
        test_instance.test_check_inventory_variant,
        test_instance.test_check_inventory_not_found,
    ]
    
    print("Running Product Information Agent tests...")
    
    # Run synchronous tests
    failed_tests = []
    for test in sync_tests:
        try:
            test()
            print(f"✓ {test.__name__}")
        except Exception as e:
            print(f"✗ {test.__name__}: {e}")
            failed_tests.append(test.__name__)
    
    # Run asynchronous tests
    async def run_async_tests():
        for test in async_tests:
            try:
                await test()
                print(f"✓ {test.__name__}")
            except Exception as e:
                print(f"✗ {test.__name__}: {e}")
                failed_tests.append(test.__name__)
    
    asyncio.run(run_async_tests())
    
    print(f"\nTest Results: {len(sync_tests) + len(async_tests) - len(failed_tests)}/{len(sync_tests) + len(async_tests)} passed")
    
    if failed_tests:
        print(f"Failed tests: {failed_tests}")
        return False
    else:
        print("All tests passed!")
        return True


if __name__ == "__main__":
    success = run_tests()
    exit(0 if success else 1)