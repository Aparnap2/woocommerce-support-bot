"""
Real Neo4j Operations - Replaces mock data with actual graph database operations.
Implements real-time customer behavior tracking, product recommendations, and predictive analytics.
"""

import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
import json
import asyncio
from neo4j import AsyncGraphDatabase, AsyncDriver
from pydantic import BaseModel
import uuid

from app.config import settings
from app.services.woocommerce_client import woocommerce_client
from app.services.wordpress_oauth import wordpress_oauth_service

logger = logging.getLogger(__name__)


class RealCustomerBehavior(BaseModel):
    """Real customer behavior tracking model."""
    customer_id: int
    session_id: str
    behavior_type: str  # "page_view", "product_view", "add_to_cart", "purchase", "search", "support_interaction"
    product_id: Optional[int] = None
    category: Optional[str] = None
    search_query: Optional[str] = None
    interaction_data: Dict[str, Any] = {}
    timestamp: datetime
    user_agent: Optional[str] = None
    ip_address: Optional[str] = None
    referrer: Optional[str] = None


class RealProductRecommendation(BaseModel):
    """Real product recommendation with graph-based scoring."""
    product_id: int
    name: str
    price: float
    category: str
    recommendation_score: float
    confidence: float
    reasoning: List[str]
    similar_customers: int
    interaction_strength: float


class RealCustomerInsight(BaseModel):
    """Real customer insight from graph analysis."""
    customer_id: int
    insight_type: str  # "churn_risk", "upsell_opportunity", "loyalty_score", "preference_shift"
    insight_value: float
    confidence: float
    supporting_data: Dict[str, Any]
    generated_at: datetime
    expires_at: datetime


class Neo4jRealOperationsService:
    """Real Neo4j operations service with actual graph database functionality."""
    
    def __init__(self):
        self.uri = settings.neo4j_uri
        self.username = settings.neo4j_username
        self.password = settings.neo4j_password
        self.database = settings.neo4j_database
        self.driver: Optional[AsyncDriver] = None
        
        # Real-time tracking settings
        self.behavior_batch_size = 100
        self.behavior_batch_timeout = 30  # seconds
        self.behavior_queue = []
        self.processing_task = None
    
    async def connect(self):
        """Connect to Neo4j and set up real-time processing."""
        try:
            self.driver = AsyncGraphDatabase.driver(
                self.uri,
                auth=(self.username, self.password)
            )
            
            await self.driver.verify_connectivity()
            await self._create_real_schema()
            await self._initialize_real_data()
            
            # Start real-time behavior processing
            self.processing_task = asyncio.create_task(self._process_behavior_queue())
            
            logger.info("Connected to Neo4j with real operations enabled")
            
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            raise
    
    async def disconnect(self):
        """Disconnect and cleanup."""
        if self.processing_task:
            self.processing_task.cancel()
        
        if self.driver:
            await self.driver.close()
            logger.info("Disconnected from Neo4j real operations")
    
    async def _create_real_schema(self):
        """Create comprehensive e-commerce graph schema."""
        schema_queries = [
            # Node constraints
            "CREATE CONSTRAINT customer_unique IF NOT EXISTS FOR (c:Customer) REQUIRE c.customer_id IS UNIQUE",
            "CREATE CONSTRAINT product_unique IF NOT EXISTS FOR (p:Product) REQUIRE p.product_id IS UNIQUE",
            "CREATE CONSTRAINT order_unique IF NOT EXISTS FOR (o:Order) REQUIRE o.order_id IS UNIQUE",
            "CREATE CONSTRAINT category_unique IF NOT EXISTS FOR (cat:Category) REQUIRE cat.name IS UNIQUE",
            "CREATE CONSTRAINT session_unique IF NOT EXISTS FOR (s:Session) REQUIRE s.session_id IS UNIQUE",
            
            # Performance indexes
            "CREATE INDEX customer_email_idx IF NOT EXISTS FOR (c:Customer) ON (c.email)",
            "CREATE INDEX product_category_idx IF NOT EXISTS FOR (p:Product) ON (p.category)",
            "CREATE INDEX product_price_idx IF NOT EXISTS FOR (p:Product) ON (p.price)",
            "CREATE INDEX behavior_timestamp_idx IF NOT EXISTS FOR (b:Behavior) ON (b.timestamp)",
            "CREATE INDEX order_date_idx IF NOT EXISTS FOR (o:Order) ON (o.created_at)",
            "CREATE INDEX session_timestamp_idx IF NOT EXISTS FOR (s:Session) ON (s.created_at)",
            
            # Composite indexes for complex queries
            "CREATE INDEX customer_behavior_idx IF NOT EXISTS FOR (b:Behavior) ON (b.customer_id, b.timestamp)",
            "CREATE INDEX product_recommendation_idx IF NOT EXISTS FOR (p:Product) ON (p.category, p.price)",
        ]
        
        async with self.driver.session(database=self.database) as session:
            for query in schema_queries:
                try:
                    await session.run(query)
                except Exception as e:
                    logger.warning(f"Schema query may already exist: {query} - {e}")
    
    async def _initialize_real_data(self):
        """Initialize real data from WooCommerce."""
        try:
            # Sync products from WooCommerce
            await self._sync_products_from_woocommerce()
            
            # Sync categories
            await self._sync_categories_from_woocommerce()
            
            logger.info("Initialized real data from WooCommerce")
            
        except Exception as e:
            logger.error(f"Error initializing real data: {e}")
    
    async def _sync_products_from_woocommerce(self):
        """Sync products from WooCommerce to Neo4j."""
        try:
            # Get products from WooCommerce (this would be a real API call)
            products = await woocommerce_client.search_products(limit=100)
            
            async with self.driver.session(database=self.database) as session:
                for product in products:
                    query = """
                    MERGE (p:Product {product_id: $product_id})
                    SET p.name = $name,
                        p.price = $price,
                        p.category = $category,
                        p.description = $description,
                        p.in_stock = $in_stock,
                        p.stock_quantity = $stock_quantity,
                        p.sku = $sku,
                        p.updated_at = datetime()
                    
                    // Create category relationship
                    MERGE (cat:Category {name: $category})
                    MERGE (p)-[:BELONGS_TO]->(cat)
                    """
                    
                    await session.run(query, {
                        "product_id": product.id,
                        "name": product.name,
                        "price": float(product.price),
                        "category": product.categories[0] if product.categories else "Uncategorized",
                        "description": product.description,
                        "in_stock": product.in_stock,
                        "stock_quantity": product.inventory,
                        "sku": product.sku
                    })
            
            logger.info(f"Synced {len(products)} products from WooCommerce")
            
        except Exception as e:
            logger.error(f"Error syncing products: {e}")
    
    async def _sync_categories_from_woocommerce(self):
        """Sync product categories and create relationships."""
        try:
            async with self.driver.session(database=self.database) as session:
                # Create category hierarchy and relationships
                query = """
                MATCH (p:Product)-[:BELONGS_TO]->(cat:Category)
                WITH cat, collect(p) as products
                SET cat.product_count = size(products),
                    cat.avg_price = avg([p IN products | p.price])
                
                // Create similar category relationships based on price ranges
                MATCH (cat1:Category), (cat2:Category)
                WHERE cat1 <> cat2 
                AND abs(cat1.avg_price - cat2.avg_price) < 50
                MERGE (cat1)-[:SIMILAR_PRICE_RANGE {strength: 1.0 - abs(cat1.avg_price - cat2.avg_price) / 100}]->(cat2)
                """
                
                await session.run(query)
                
        except Exception as e:
            logger.error(f"Error syncing categories: {e}")
    
    async def track_real_customer_behavior(self, behavior: RealCustomerBehavior) -> bool:
        """Track real customer behavior in real-time."""
        try:
            # Add to queue for batch processing
            self.behavior_queue.append(behavior)
            
            # Process immediately if queue is full
            if len(self.behavior_queue) >= self.behavior_batch_size:
                await self._process_behavior_batch()
            
            return True
            
        except Exception as e:
            logger.error(f"Error tracking customer behavior: {e}")
            return False
    
    async def _process_behavior_queue(self):
        """Process behavior queue in batches."""
        while True:
            try:
                await asyncio.sleep(self.behavior_batch_timeout)
                if self.behavior_queue:
                    await self._process_behavior_batch()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error processing behavior queue: {e}")
    
    async def _process_behavior_batch(self):
        """Process a batch of customer behaviors."""
        if not self.behavior_queue:
            return
        
        batch = self.behavior_queue.copy()
        self.behavior_queue.clear()
        
        try:
            async with self.driver.session(database=self.database) as session:
                for behavior in batch:
                    await self._store_single_behavior(session, behavior)
            
            logger.info(f"Processed {len(batch)} customer behaviors")
            
        except Exception as e:
            logger.error(f"Error processing behavior batch: {e}")
    
    async def _store_single_behavior(self, session, behavior: RealCustomerBehavior):
        """Store a single customer behavior."""
        query = """
        // Create or update customer
        MERGE (c:Customer {customer_id: $customer_id})
        
        // Create session
        MERGE (s:Session {session_id: $session_id})
        ON CREATE SET s.created_at = datetime($timestamp),
                      s.user_agent = $user_agent,
                      s.ip_address = $ip_address
        
        // Create behavior
        CREATE (b:Behavior {
            behavior_id: $behavior_id,
            behavior_type: $behavior_type,
            timestamp: datetime($timestamp),
            interaction_data: $interaction_data,
            referrer: $referrer
        })
        
        // Create relationships
        CREATE (c)-[:HAS_BEHAVIOR]->(b)
        CREATE (s)-[:CONTAINS_BEHAVIOR]->(b)
        """
        
        params = {
            "customer_id": behavior.customer_id,
            "session_id": behavior.session_id,
            "behavior_id": str(uuid.uuid4()),
            "behavior_type": behavior.behavior_type,
            "timestamp": behavior.timestamp.isoformat(),
            "interaction_data": json.dumps(behavior.interaction_data),
            "user_agent": behavior.user_agent,
            "ip_address": behavior.ip_address,
            "referrer": behavior.referrer
        }
        
        # Add product relationship if applicable
        if behavior.product_id:
            query += """
            // Link to product
            MATCH (p:Product {product_id: $product_id})
            CREATE (b)-[:INVOLVES_PRODUCT]->(p)
            
            // Update customer-product interaction strength
            MERGE (c)-[r:INTERACTED_WITH]->(p)
            ON CREATE SET r.strength = 1, r.first_interaction = datetime($timestamp)
            ON MATCH SET r.strength = r.strength + 1, r.last_interaction = datetime($timestamp)
            """
            params["product_id"] = behavior.product_id
        
        # Add search query relationship if applicable
        if behavior.search_query:
            query += """
            // Create search query node
            MERGE (sq:SearchQuery {query: $search_query})
            CREATE (b)-[:HAS_SEARCH_QUERY]->(sq)
            
            // Update customer search patterns
            MERGE (c)-[r:SEARCHED_FOR]->(sq)
            ON CREATE SET r.frequency = 1, r.first_search = datetime($timestamp)
            ON MATCH SET r.frequency = r.frequency + 1, r.last_search = datetime($timestamp)
            """
            params["search_query"] = behavior.search_query
        
        await session.run(query, params)
    
    async def get_real_product_recommendations(
        self, 
        customer_id: int, 
        limit: int = 5,
        category_filter: Optional[str] = None
    ) -> List[RealProductRecommendation]:
        """Get real product recommendations based on graph analysis."""
        try:
            async with self.driver.session(database=self.database) as session:
                # Complex recommendation query using multiple graph patterns
                query = """
                MATCH (c:Customer {customer_id: $customer_id})
                
                // Pattern 1: Products viewed by similar customers
                OPTIONAL MATCH (c)-[:INTERACTED_WITH]->(p1:Product)
                OPTIONAL MATCH (other:Customer)-[:INTERACTED_WITH]->(p1)
                OPTIONAL MATCH (other)-[r2:INTERACTED_WITH]->(p2:Product)
                WHERE other <> c AND p2 <> p1
                """
                
                if category_filter:
                    query += " AND p2.category = $category_filter"
                
                query += """
                WITH c, p2, sum(r2.strength) as collaborative_score
                
                // Pattern 2: Products in similar categories with good ratings
                OPTIONAL MATCH (c)-[:INTERACTED_WITH]->(viewed:Product)-[:BELONGS_TO]->(cat:Category)
                OPTIONAL MATCH (cat)<-[:BELONGS_TO]-(similar:Product)
                WHERE similar <> viewed
                """
                
                if category_filter:
                    query += " AND similar.category = $category_filter"
                
                query += """
                WITH c, p2, collaborative_score, similar, 
                     CASE WHEN similar IS NOT NULL THEN 1.0 ELSE 0.0 END as category_score
                
                // Pattern 3: Trending products (high recent interaction)
                OPTIONAL MATCH (trending:Product)<-[:INVOLVES_PRODUCT]-(b:Behavior)
                WHERE b.timestamp > datetime() - duration('P7D')
                """
                
                if category_filter:
                    query += " AND trending.category = $category_filter"
                
                query += """
                WITH c, 
                     COALESCE(p2, similar, trending) as recommended_product,
                     COALESCE(collaborative_score, 0) as collab_score,
                     COALESCE(category_score, 0) as cat_score,
                     count(b) as trend_score
                WHERE recommended_product IS NOT NULL
                
                // Calculate final recommendation score
                WITH recommended_product,
                     (collab_score * 0.5 + cat_score * 0.3 + trend_score * 0.2) as final_score,
                     collab_score, cat_score, trend_score
                
                RETURN DISTINCT 
                       recommended_product.product_id as product_id,
                       recommended_product.name as name,
                       recommended_product.price as price,
                       recommended_product.category as category,
                       final_score as recommendation_score,
                       CASE 
                         WHEN final_score > 10 THEN 0.95
                         WHEN final_score > 5 THEN 0.8
                         WHEN final_score > 2 THEN 0.6
                         ELSE 0.4
                       END as confidence,
                       collab_score, cat_score, trend_score
                ORDER BY final_score DESC
                LIMIT $limit
                """
                
                params = {"customer_id": customer_id, "limit": limit}
                if category_filter:
                    params["category_filter"] = category_filter
                
                result = await session.run(query, params)
                
                recommendations = []
                async for record in result:
                    reasoning = []
                    if record["collab_score"] > 0:
                        reasoning.append("Similar customers also liked this")
                    if record["cat_score"] > 0:
                        reasoning.append("Matches your category preferences")
                    if record["trend_score"] > 0:
                        reasoning.append("Trending product")
                    
                    recommendations.append(RealProductRecommendation(
                        product_id=record["product_id"],
                        name=record["name"],
                        price=record["price"],
                        category=record["category"],
                        recommendation_score=record["recommendation_score"],
                        confidence=record["confidence"],
                        reasoning=reasoning,
                        similar_customers=int(record["collab_score"]),
                        interaction_strength=record["cat_score"]
                    ))
                
                return recommendations
                
        except Exception as e:
            logger.error(f"Error getting real product recommendations: {e}")
            return []
    
    async def analyze_real_customer_insights(self, customer_id: int) -> List[RealCustomerInsight]:
        """Generate real customer insights using graph analytics."""
        try:
            insights = []
            
            async with self.driver.session(database=self.database) as session:
                # Churn risk analysis
                churn_query = """
                MATCH (c:Customer {customer_id: $customer_id})-[:HAS_BEHAVIOR]->(b:Behavior)
                WHERE b.timestamp > datetime() - duration('P30D')
                WITH c, count(b) as recent_behaviors, max(b.timestamp) as last_activity
                
                OPTIONAL MATCH (c)-[:INTERACTED_WITH]->(p:Product)
                WITH c, recent_behaviors, last_activity, count(p) as product_interactions
                
                RETURN recent_behaviors, 
                       duration.between(last_activity, datetime()).days as days_since_last_activity,
                       product_interactions
                """
                
                result = await session.run(churn_query, {"customer_id": customer_id})
                record = await result.single()
                
                if record:
                    recent_behaviors = record["recent_behaviors"]
                    days_inactive = record["days_since_last_activity"] or 0
                    product_interactions = record["product_interactions"]
                    
                    # Calculate churn risk
                    churn_risk = min(1.0, (days_inactive * 0.1) + (1.0 / max(1, recent_behaviors)) + (1.0 / max(1, product_interactions)))
                    
                    insights.append(RealCustomerInsight(
                        customer_id=customer_id,
                        insight_type="churn_risk",
                        insight_value=churn_risk,
                        confidence=0.8,
                        supporting_data={
                            "recent_behaviors": recent_behaviors,
                            "days_inactive": days_inactive,
                            "product_interactions": product_interactions
                        },
                        generated_at=datetime.now(),
                        expires_at=datetime.now() + timedelta(hours=24)
                    ))
                
                # Upsell opportunity analysis
                upsell_query = """
                MATCH (c:Customer {customer_id: $customer_id})-[:INTERACTED_WITH]->(p:Product)
                WITH c, avg(p.price) as avg_price_interest, max(p.price) as max_price_viewed
                
                MATCH (expensive:Product)
                WHERE expensive.price > max_price_viewed AND expensive.price < max_price_viewed * 1.5
                
                RETURN avg_price_interest, max_price_viewed, count(expensive) as upsell_opportunities
                """
                
                result = await session.run(upsell_query, {"customer_id": customer_id})
                record = await result.single()
                
                if record and record["upsell_opportunities"] > 0:
                    upsell_score = min(1.0, record["upsell_opportunities"] / 10.0)
                    
                    insights.append(RealCustomerInsight(
                        customer_id=customer_id,
                        insight_type="upsell_opportunity",
                        insight_value=upsell_score,
                        confidence=0.7,
                        supporting_data={
                            "avg_price_interest": record["avg_price_interest"],
                            "max_price_viewed": record["max_price_viewed"],
                            "opportunities": record["upsell_opportunities"]
                        },
                        generated_at=datetime.now(),
                        expires_at=datetime.now() + timedelta(hours=12)
                    ))
                
                # Loyalty score analysis
                loyalty_query = """
                MATCH (c:Customer {customer_id: $customer_id})-[:HAS_BEHAVIOR]->(b:Behavior)
                WHERE b.timestamp > datetime() - duration('P90D')
                WITH c, count(b) as total_behaviors, 
                     count(CASE WHEN b.behavior_type = 'purchase' THEN 1 END) as purchases,
                     count(CASE WHEN b.behavior_type = 'support_interaction' THEN 1 END) as support_interactions
                
                RETURN total_behaviors, purchases, support_interactions
                """
                
                result = await session.run(loyalty_query, {"customer_id": customer_id})
                record = await result.single()
                
                if record:
                    total_behaviors = record["total_behaviors"]
                    purchases = record["purchases"]
                    support_interactions = record["support_interactions"]
                    
                    # Calculate loyalty score
                    loyalty_score = min(1.0, (purchases * 0.4) + (total_behaviors * 0.01) - (support_interactions * 0.1))
                    loyalty_score = max(0.0, loyalty_score)
                    
                    insights.append(RealCustomerInsight(
                        customer_id=customer_id,
                        insight_type="loyalty_score",
                        insight_value=loyalty_score,
                        confidence=0.85,
                        supporting_data={
                            "total_behaviors": total_behaviors,
                            "purchases": purchases,
                            "support_interactions": support_interactions
                        },
                        generated_at=datetime.now(),
                        expires_at=datetime.now() + timedelta(hours=6)
                    ))
            
            return insights
            
        except Exception as e:
            logger.error(f"Error analyzing customer insights: {e}")
            return []
    
    async def update_real_customer_profile_from_woocommerce(self, customer_id: int) -> bool:
        """Update customer profile with real data from WooCommerce."""
        try:
            # Get customer data from WooCommerce
            customer = await woocommerce_client.get_customer(customer_id)
            if not customer:
                return False
            
            # Get customer orders
            orders = await woocommerce_client.get_customer_orders(customer_id, limit=50)
            
            # Calculate metrics
            total_spent = sum(order.total for order in orders)
            avg_order_value = total_spent / len(orders) if orders else 0
            last_order_date = max(order.date_created for order in orders) if orders else None
            
            # Extract preferred categories from order history
            category_counts = {}
            for order in orders:
                for item in order.line_items:
                    # This would need to be enhanced to get actual product categories
                    category = "General"  # Placeholder
                    category_counts[category] = category_counts.get(category, 0) + item.quantity
            
            preferred_categories = sorted(category_counts.keys(), key=category_counts.get, reverse=True)[:3]
            
            async with self.driver.session(database=self.database) as session:
                query = """
                MERGE (c:Customer {customer_id: $customer_id})
                SET c.email = $email,
                    c.first_name = $first_name,
                    c.last_name = $last_name,
                    c.total_orders = $total_orders,
                    c.total_spent = $total_spent,
                    c.avg_order_value = $avg_order_value,
                    c.last_order_date = datetime($last_order_date),
                    c.preferred_categories = $preferred_categories,
                    c.date_created = datetime($date_created),
                    c.updated_at = datetime()
                
                // Create order relationships
                WITH c
                UNWIND $order_ids as order_id
                MERGE (o:Order {order_id: order_id})
                MERGE (c)-[:PLACED_ORDER]->(o)
                """
                
                await session.run(query, {
                    "customer_id": customer_id,
                    "email": customer.email,
                    "first_name": customer.first_name,
                    "last_name": customer.last_name,
                    "total_orders": len(orders),
                    "total_spent": total_spent,
                    "avg_order_value": avg_order_value,
                    "last_order_date": last_order_date.isoformat() if last_order_date else None,
                    "preferred_categories": preferred_categories,
                    "date_created": customer.date_created,
                    "order_ids": [order.id for order in orders]
                })
            
            logger.info(f"Updated real customer profile for {customer_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating customer profile from WooCommerce: {e}")
            return False
    
    async def get_real_customer_journey_analysis(self, customer_id: int) -> Dict[str, Any]:
        """Analyze real customer journey using graph patterns."""
        try:
            async with self.driver.session(database=self.database) as session:
                query = """
                MATCH (c:Customer {customer_id: $customer_id})-[:HAS_BEHAVIOR]->(b:Behavior)
                WHERE b.timestamp > datetime() - duration('P30D')
                
                OPTIONAL MATCH (b)-[:INVOLVES_PRODUCT]->(p:Product)
                OPTIONAL MATCH (b)-[:HAS_SEARCH_QUERY]->(sq:SearchQuery)
                
                RETURN b.behavior_type as behavior_type,
                       b.timestamp as timestamp,
                       p.name as product_name,
                       p.category as product_category,
                       sq.query as search_query,
                       b.interaction_data as interaction_data
                ORDER BY b.timestamp ASC
                """
                
                result = await session.run(query, {"customer_id": customer_id})
                
                journey_steps = []
                behavior_counts = {}
                product_interests = {}
                search_patterns = []
                
                async for record in result:
                    behavior_type = record["behavior_type"]
                    timestamp = record["timestamp"]
                    product_name = record["product_name"]
                    product_category = record["product_category"]
                    search_query = record["search_query"]
                    
                    journey_steps.append({
                        "behavior_type": behavior_type,
                        "timestamp": timestamp,
                        "product_name": product_name,
                        "product_category": product_category,
                        "search_query": search_query
                    })
                    
                    behavior_counts[behavior_type] = behavior_counts.get(behavior_type, 0) + 1
                    
                    if product_category:
                        product_interests[product_category] = product_interests.get(product_category, 0) + 1
                    
                    if search_query:
                        search_patterns.append(search_query)
                
                # Analyze journey patterns
                journey_analysis = {
                    "total_interactions": len(journey_steps),
                    "journey_steps": journey_steps,
                    "behavior_distribution": behavior_counts,
                    "top_interests": sorted(product_interests.items(), key=lambda x: x[1], reverse=True)[:5],
                    "search_patterns": search_patterns,
                    "journey_stage": self._determine_journey_stage(behavior_counts),
                    "conversion_indicators": self._analyze_conversion_indicators(journey_steps),
                    "engagement_score": self._calculate_engagement_score(behavior_counts, len(journey_steps))
                }
                
                return journey_analysis
                
        except Exception as e:
            logger.error(f"Error analyzing customer journey: {e}")
            return {}
    
    def _determine_journey_stage(self, behavior_counts: Dict[str, int]) -> str:
        """Determine customer journey stage based on behavior patterns."""
        if behavior_counts.get("purchase", 0) > 0:
            return "customer"
        elif behavior_counts.get("add_to_cart", 0) > 0:
            return "consideration"
        elif behavior_counts.get("product_view", 0) > 0:
            return "interest"
        elif behavior_counts.get("search", 0) > 0:
            return "awareness"
        else:
            return "visitor"
    
    def _analyze_conversion_indicators(self, journey_steps: List[Dict]) -> Dict[str, Any]:
        """Analyze conversion indicators from journey steps."""
        indicators = {
            "multiple_product_views": len(set(step.get("product_name") for step in journey_steps if step.get("product_name"))) > 3,
            "return_visits": len(set(step.get("timestamp").date() for step in journey_steps if step.get("timestamp"))) > 1,
            "deep_engagement": len(journey_steps) > 10,
            "category_focus": len(set(step.get("product_category") for step in journey_steps if step.get("product_category"))) <= 2
        }
        
        conversion_score = sum(indicators.values()) / len(indicators)
        indicators["conversion_likelihood"] = conversion_score
        
        return indicators
    
    def _calculate_engagement_score(self, behavior_counts: Dict[str, int], total_interactions: int) -> float:
        """Calculate customer engagement score."""
        if total_interactions == 0:
            return 0.0
        
        # Weight different behaviors
        weights = {
            "purchase": 10,
            "add_to_cart": 5,
            "product_view": 2,
            "search": 1,
            "page_view": 0.5,
            "support_interaction": 3
        }
        
        weighted_score = sum(behavior_counts.get(behavior, 0) * weight for behavior, weight in weights.items())
        normalized_score = min(1.0, weighted_score / (total_interactions * 5))  # Normalize to 0-1
        
        return normalized_score
    
    async def health_check(self) -> bool:
        """Check Neo4j connection and real operations health."""
        try:
            if not self.driver:
                return False
            
            async with self.driver.session(database=self.database) as session:
                # Test basic connectivity
                result = await session.run("RETURN 1 as health")
                record = await result.single()
                
                if record["health"] != 1:
                    return False
                
                # Test real data existence
                result = await session.run("MATCH (c:Customer) RETURN count(c) as customer_count")
                record = await result.single()
                
                # Should have some real customer data
                return record["customer_count"] > 0
                
        except Exception as e:
            logger.error(f"Neo4j real operations health check failed: {e}")
            return False


# Global Neo4j real operations service instance
neo4j_real_operations_service = Neo4jRealOperationsService()