"""
Product Information Agent with Python LangGraph StateGraph
Handles product search, recommendations, and inventory with WooCommerce and Neo4j Graphiti
"""

import logging
from typing import Dict, List, Optional, Any, TypedDict, Annotated
from datetime import datetime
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
    CustomerContext, MessageRole
)
from app.models.woocommerce_models import WooCommerceProduct

logger = logging.getLogger(__name__)


class ProductAgentState(TypedDict):
    """State for the LangGraph Product Information Agent."""
    messages: Annotated[List[BaseMessage], add_messages]
    ui_components: List[Dict[str, Any]]
    search_query: Optional[Dict[str, Any]]
    search_results: Optional[List[Dict[str, Any]]]
    recommendations: Optional[List[Dict[str, Any]]]
    customer_context: Optional[Dict[str, Any]]
    current_step: str
    search_intent: Optional[str]
    product_categories: Optional[List[str]]
    price_range: Optional[Dict[str, float]]
    confidence_score: float
    error_message: Optional[str]


class ProductSearchQuery(BaseModel):
    """Product search query model."""
    keywords: List[str] = []
    category: Optional[str] = None
    brand: Optional[str] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    features: List[str] = []
    sort_by: str = "relevance"
    limit: int = 10


class ProductRecommendationContext(BaseModel):
    """Product recommendation context."""
    customer_id: Optional[str] = None
    current_product_id: Optional[str] = None
    order_history: List[str] = []
    browsing_history: List[str] = []
    recommendation_type: str = "general"


class LangGraphProductAgent:
    """LangGraph-based Product Information Agent with WooCommerce and Neo4j integration."""
    
    def __init__(self):
        self.graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph state graph for product information processing."""
        
        workflow = StateGraph(ProductAgentState)
        
        # Add nodes
        workflow.add_node("parse_search_intent", self._parse_search_intent_node)
        workflow.add_node("search_products", self._search_products_node)
        workflow.add_node("get_recommendations", self._get_recommendations_node)
        workflow.add_node("check_inventory", self._check_inventory_node)
        workflow.add_node("analyze_with_neo4j", self._analyze_with_neo4j_node)
        workflow.add_node("generate_product_ui", self._generate_product_ui_node)
        workflow.add_node("handle_specific_product", self._handle_specific_product_node)
        workflow.add_node("error_handler", self._error_handler_node)
        
        # Define edges and routing
        workflow.add_edge(START, "parse_search_intent")
        workflow.add_conditional_edges(
            "parse_search_intent",
            self._route_after_intent_parsing,
            {
                "search": "search_products",
                "specific_product": "handle_specific_product",
                "recommendations": "get_recommendations",
                "error": "error_handler"
            }
        )
        workflow.add_edge("search_products", "check_inventory")
        workflow.add_edge("get_recommendations", "analyze_with_neo4j")
        workflow.add_edge("handle_specific_product", "check_inventory")
        workflow.add_edge("check_inventory", "analyze_with_neo4j")
        workflow.add_edge("analyze_with_neo4j", "generate_product_ui")
        workflow.add_edge("generate_product_ui", END)
        workflow.add_edge("error_handler", END)
        
        return workflow.compile()
    
    async def _parse_search_intent_node(
        self, 
        state: ProductAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Parse search intent from user message."""
        try:
            last_message = state["messages"][-1]
            if not isinstance(last_message, HumanMessage):
                return {
                    "current_step": "error",
                    "error_message": "Expected human message"
                }
            
            # Use OpenRouter to parse search intent
            system_prompt = """You are a product search intent analyzer for e-commerce.

Analyze customer messages and extract search intent. Respond with JSON containing:
- intent: "search", "specific_product", "recommendations", or "browse"
- keywords: array of search keywords
- category: product category if mentioned (Electronics, Clothing, Books, etc.)
- brand: brand name if mentioned
- min_price: minimum price if mentioned
- max_price: maximum price if mentioned
- features: array of specific features mentioned
- sort_preference: "price_low", "price_high", "rating", "popularity", or "relevance"

Examples:
- "Show me wireless headphones under $100" → search intent with keywords, category, price
- "I need recommendations for running shoes" → recommendations intent
- "Tell me about the iPhone 15" → specific_product intent
- "What's popular in electronics?" → browse intent with category

Be precise and extract only clearly mentioned information."""

            response = await openrouter_service.process_with_fallback(
                prompt=f"Customer message: {last_message.content}",
                system_message=system_prompt,
                structured_output=ProductSearchQuery,
                max_tokens=250,
                temperature=0.1
            )
            
            if response.success and response.structured_data:
                search_data = response.structured_data
                
                # Determine intent based on parsed data
                intent = "search"  # default
                if "recommend" in last_message.content.lower() or "suggest" in last_message.content.lower():
                    intent = "recommendations"
                elif len(search_data.get("keywords", [])) == 1 and not search_data.get("category"):
                    intent = "specific_product"
                
                logger.info(f"Parsed search intent: {intent}, data: {search_data}")
                
                return {
                    "search_query": search_data,
                    "search_intent": intent,
                    "confidence_score": response.confidence_score,
                    "current_step": "intent_parsed"
                }
            else:
                return {
                    "current_step": "error",
                    "error_message": f"Failed to parse search intent: {response.error}"
                }
                
        except Exception as e:
            logger.error(f"Error in parse_search_intent_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _search_products_node(
        self, 
        state: ProductAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Search products based on query using WooCommerce API."""
        try:
            search_query = state.get("search_query", {})
            
            if not search_query:
                return {
                    "current_step": "error",
                    "error_message": "No search query available"
                }
            
            # Perform product search using WooCommerce API
            search_results = await self._perform_woocommerce_product_search(search_query)
            
            logger.info(f"Found {len(search_results)} products for search")
            
            return {
                "search_results": search_results,
                "current_step": "products_found"
            }
            
        except Exception as e:
            logger.error(f"Error in search_products_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _perform_woocommerce_product_search(self, search_query: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Perform product search using WooCommerce API."""
        try:
            keywords = search_query.get("keywords", [])
            min_price = search_query.get("min_price")
            max_price = search_query.get("max_price")
            limit = search_query.get("limit", 10)
            
            # Build search string from keywords
            search_string = " ".join(keywords) if keywords else None
            
            # Search products using WooCommerce API
            wc_products = await woocommerce_client.search_products(
                search=search_string,
                limit=limit
            )
            
            # Convert WooCommerce products to our format
            search_results = []
            for wc_product in wc_products:
                product_data = self._convert_wc_product_to_dict(wc_product)
                
                # Apply price filtering
                if min_price and product_data["price"] < min_price:
                    continue
                if max_price and product_data["price"] > max_price:
                    continue
                
                search_results.append(product_data)
            
            logger.info(f"WooCommerce search returned {len(search_results)} products")
            return search_results
            
        except Exception as e:
            logger.error(f"Error in WooCommerce product search: {e}")
            # Return empty results on error
            return []
    
    def _convert_wc_product_to_dict(self, wc_product: WooCommerceProduct) -> Dict[str, Any]:
        """Convert WooCommerce product to our internal format."""
        
        # Extract images
        images = []
        if wc_product.images:
            images = [img.src for img in wc_product.images]
        
        # Extract categories
        categories = []
        if wc_product.categories:
            categories = [cat.name for cat in wc_product.categories]
        
        # Extract tags
        tags = []
        if wc_product.tags:
            tags = [tag.name for tag in wc_product.tags]
        
        # Extract attributes as features
        features = []
        if wc_product.attributes:
            for attr in wc_product.attributes:
                if attr.options:
                    features.extend(attr.options)
        
        # Calculate stock level
        stock_quantity = wc_product.stock_quantity or 0
        stock_level = "high" if stock_quantity > 20 else "medium" if stock_quantity > 5 else "low"
        
        return {
            "id": str(wc_product.id),
            "name": wc_product.name,
            "description": wc_product.description or wc_product.short_description or "",
            "price": float(wc_product.price) if wc_product.price else 0.0,
            "compare_at_price": float(wc_product.regular_price) if wc_product.regular_price and wc_product.regular_price != wc_product.price else None,
            "sku": wc_product.sku or f"WC-{wc_product.id}",
            "inventory": stock_quantity,
            "images": images,
            "categories": categories,
            "tags": tags,
            "brand": self._extract_brand_from_product(wc_product),
            "features": features,
            "in_stock": wc_product.in_stock,
            "stock_level": stock_level,
            "rating": wc_product.average_rating or 0.0,
            "review_count": wc_product.rating_count or 0,
            "permalink": wc_product.permalink
        }
    
    def _extract_brand_from_product(self, wc_product: WooCommerceProduct) -> str:
        """Extract brand from WooCommerce product attributes or meta data."""
        
        # Check attributes for brand
        if wc_product.attributes:
            for attr in wc_product.attributes:
                if attr.name.lower() in ["brand", "manufacturer", "make"]:
                    return attr.options[0] if attr.options else "Unknown"
        
        # Check categories for brand-like names
        if wc_product.categories:
            for cat in wc_product.categories:
                # Simple heuristic: if category name looks like a brand (capitalized, short)
                if len(cat.name) <= 20 and cat.name.istitle():
                    return cat.name
        
        return "Unknown"
    
    async def _get_recommendations_node(
        self, 
        state: ProductAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Get product recommendations using WooCommerce API."""
        try:
            customer_context = state.get("customer_context", {})
            search_query = state.get("search_query", {})
            
            # Get popular products from WooCommerce (sorted by popularity)
            wc_products = await woocommerce_client.search_products(
                limit=10
            )
            
            # Convert to our format
            recommendations = []
            for wc_product in wc_products:
                product_data = self._convert_wc_product_to_dict(wc_product)
                recommendations.append(product_data)
            
            # Filter by category if specified
            category = search_query.get("category", "").lower()
            if category:
                recommendations = [
                    p for p in recommendations 
                    if category in [cat.lower() for cat in p["categories"]]
                ]
            
            # Sort by rating and review count
            recommendations.sort(key=lambda x: (x["rating"], x["review_count"]), reverse=True)
            recommendations = recommendations[:5]  # Top 5 recommendations
            
            logger.info(f"Generated {len(recommendations)} recommendations from WooCommerce")
            
            return {
                "recommendations": recommendations,
                "current_step": "recommendations_generated"
            }
            
        except Exception as e:
            logger.error(f"Error in get_recommendations_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _handle_specific_product_node(
        self, 
        state: ProductAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Handle specific product inquiries using WooCommerce API."""
        try:
            search_query = state.get("search_query", {})
            keywords = search_query.get("keywords", [])
            
            if not keywords:
                return {
                    "current_step": "error",
                    "error_message": "No product specified"
                }
            
            # Search for specific product by name using WooCommerce API
            product_name = " ".join(keywords)
            
            # Use WooCommerce search to find the specific product
            wc_products = await woocommerce_client.search_products(
                search=product_name,
                limit=5
            )
            
            if wc_products:
                # Convert the first matching product
                specific_product = self._convert_wc_product_to_dict(wc_products[0])
                
                return {
                    "search_results": [specific_product],
                    "current_step": "specific_product_found"
                }
            else:
                return {
                    "current_step": "error",
                    "error_message": f"Product '{product_name}' not found"
                }
                
        except Exception as e:
            logger.error(f"Error in handle_specific_product_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _check_inventory_node(
        self, 
        state: ProductAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Check inventory status for products."""
        try:
            search_results = state.get("search_results", [])
            recommendations = state.get("recommendations", [])
            
            products_to_check = search_results or recommendations
            
            # Update inventory status (mock implementation)
            for product in products_to_check:
                # In real implementation, this would check WooCommerce inventory
                inventory = product.get("inventory", 0)
                product["in_stock"] = inventory > 0
                product["stock_level"] = "high" if inventory > 20 else "medium" if inventory > 5 else "low"
            
            logger.info(f"Checked inventory for {len(products_to_check)} products")
            
            return {
                "search_results": search_results,
                "recommendations": recommendations,
                "current_step": "inventory_checked"
            }
            
        except Exception as e:
            logger.error(f"Error in check_inventory_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _analyze_with_neo4j_node(
        self, 
        state: ProductAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Analyze products with Neo4j Graphiti for enhanced recommendations."""
        try:
            # Implement Neo4j Graphiti integration for personalized recommendations
            from app.services.neo4j_graphiti import neo4j_graphiti_service
            
            try:
                # Get personalized recommendations from Neo4j
                neo4j_recommendations = await neo4j_graphiti_service.get_product_recommendations(
                    customer_id=customer_id,
                    category=search_intent.get("category"),
                    limit=5
                )
                
                if neo4j_recommendations:
                    logger.info(f"Neo4j recommendations: {len(neo4j_recommendations)} products")
                    # Enhance recommendations with Neo4j insights
                    for rec in neo4j_recommendations:
                        rec["source"] = "neo4j_personalized"
                        rec["personalization_score"] = rec.get("confidence", 0.5)
                    
                    recommendations.extend(neo4j_recommendations)
                
            except Exception as e:
                logger.warning(f"Neo4j recommendations failed: {e}")
                # Continue with WooCommerce-only recommendations
            # This would analyze customer behavior, product relationships, and purchase patterns
            
            search_results = state.get("search_results", [])
            recommendations = state.get("recommendations", [])
            customer_context = state.get("customer_context", {})
            
            # Mock Neo4j analysis
            neo4j_insights = {
                "customer_preferences": ["electronics", "premium_brands"],
                "trending_products": ["PROD001", "PROD003"],
                "cross_sell_opportunities": ["PROD002"],
                "price_sensitivity": "medium",
                "brand_loyalty": ["AudioTech", "FitTech"]
            }
            
            # Enhance products with Neo4j insights
            products_to_enhance = search_results or recommendations
            for product in products_to_enhance:
                product["neo4j_insights"] = {
                    "trending": product["id"] in neo4j_insights["trending_products"],
                    "cross_sell": product["id"] in neo4j_insights["cross_sell_opportunities"],
                    "matches_preferences": any(
                        pref in product["categories"][0].lower() 
                        for pref in neo4j_insights["customer_preferences"]
                    )
                }
            
            logger.info(f"Enhanced products with Neo4j insights")
            
            return {
                "search_results": search_results,
                "recommendations": recommendations,
                "neo4j_insights": neo4j_insights,
                "current_step": "neo4j_analyzed"
            }
            
        except Exception as e:
            logger.error(f"Error in analyze_with_neo4j_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _generate_product_ui_node(
        self, 
        state: ProductAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Generate UI components for product display."""
        try:
            search_results = state.get("search_results", [])
            recommendations = state.get("recommendations", [])
            search_intent = state.get("search_intent", "search")
            
            products_to_display = search_results or recommendations
            
            if not products_to_display:
                response_message = "I couldn't find any products matching your search. Try different keywords or browse our categories."
                ai_message = AIMessage(content=response_message)
                
                return {
                    "messages": [ai_message],
                    "current_step": "no_products_found"
                }
            
            # Generate appropriate response message
            if search_intent == "recommendations":
                response_message = f"Here are my top recommendations for you:"
            elif search_intent == "specific_product":
                response_message = f"Here's the product information you requested:"
            else:
                response_message = f"I found {len(products_to_display)} products matching your search:"
            
            ai_message = AIMessage(content=response_message)
            
            # Generate UI components for each product
            ui_components = []
            
            for product in products_to_display[:3]:  # Show top 3 products
                ui_component = {
                    "name": "productInfo",
                    "props": {
                        "productId": product["id"],
                        "name": product["name"],
                        "description": product["description"],
                        "price": product["price"],
                        "compareAtPrice": product.get("compare_at_price"),
                        "sku": product["sku"],
                        "inStock": product["in_stock"],
                        "stockLevel": product.get("stock_level", "medium"),
                        "images": product["images"],
                        "categories": product["categories"],
                        "tags": product["tags"],
                        "brand": product["brand"],
                        "features": product["features"],
                        "rating": product["rating"],
                        "reviewCount": product["review_count"],
                        "trending": product.get("neo4j_insights", {}).get("trending", False),
                        "matchesPreferences": product.get("neo4j_insights", {}).get("matches_preferences", False)
                    }
                }
                ui_components.append(ui_component)
            
            # If there are more products, add a "view more" component
            if len(products_to_display) > 3:
                view_more_component = {
                    "name": "productCarousel",
                    "props": {
                        "totalProducts": len(products_to_display),
                        "displayedProducts": 3,
                        "searchQuery": state.get("search_query", {}),
                        "hasMore": True
                    }
                }
                ui_components.append(view_more_component)
            
            return {
                "messages": [ai_message],
                "ui_components": ui_components,
                "current_step": "ui_generated"
            }
            
        except Exception as e:
            logger.error(f"Error in generate_product_ui_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _error_handler_node(
        self, 
        state: ProductAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Handle errors and provide user-friendly responses."""
        try:
            error_message = state.get("error_message", "Unknown error occurred")
            current_step = state.get("current_step", "error")
            
            if "not found" in error_message.lower():
                response = "I couldn't find the product you're looking for. Try different keywords or browse our categories."
            elif "search" in error_message.lower():
                response = "I'm having trouble with your search. Could you try rephrasing your request?"
            else:
                response = "I'm sorry, I encountered an error while searching for products. Please try again or browse our categories."
            
            ai_message = AIMessage(content=response)
            
            return {
                "messages": [ai_message],
                "current_step": "error_handled"
            }
            
        except Exception as e:
            logger.error(f"Error in error_handler_node: {e}")
            ai_message = AIMessage(content="I'm experiencing technical difficulties. Please try browsing our categories.")
            return {
                "messages": [ai_message],
                "current_step": "critical_error"
            }
    
    def _route_after_intent_parsing(self, state: ProductAgentState) -> str:
        """Route after intent parsing."""
        current_step = state.get("current_step", "")
        search_intent = state.get("search_intent", "")
        
        if current_step == "intent_parsed":
            if search_intent == "recommendations":
                return "recommendations"
            elif search_intent == "specific_product":
                return "specific_product"
            else:
                return "search"
        else:
            return "error"
    
    async def process_product_query(
        self, 
        message: str, 
        conversation_history: List[BaseMessage] = None,
        customer_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Process a product information query using LangGraph.
        
        Args:
            message: User message about products
            conversation_history: Previous conversation messages
            customer_context: Customer context for personalization
            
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
                "search_query": None,
                "search_results": None,
                "recommendations": None,
                "customer_context": customer_context,
                "current_step": "start",
                "search_intent": None,
                "product_categories": None,
                "price_range": None,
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
                "search_results": result.get("search_results"),
                "recommendations": result.get("recommendations"),
                "current_step": result.get("current_step"),
                "confidence_score": result.get("confidence_score", 0.0)
            }
            
        except Exception as e:
            logger.error(f"Error processing product query: {e}")
            return {
                "success": False,
                "messages": [{
                    "role": "assistant",
                    "content": "I'm sorry, I encountered an error while searching for products. Please try again.",
                    "timestamp": datetime.now().isoformat()
                }],
                "ui_components": [],
                "error": str(e)
            }


# Global instance
product_info_agent = LangGraphProductAgent()