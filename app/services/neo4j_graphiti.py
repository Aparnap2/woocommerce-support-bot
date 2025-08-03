"""
Neo4j Graphiti integration for customer intelligence and interaction memory.
Handles current interaction memory while deleting previous data from graph database.
"""

import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
import json
import asyncio
from neo4j import AsyncGraphDatabase, AsyncDriver
from pydantic import BaseModel

from app.config import settings

logger = logging.getLogger(__name__)


class CustomerInteraction(BaseModel):
    """Customer interaction model for Neo4j storage."""
    interaction_id: str
    customer_id: int
    conversation_id: str
    timestamp: datetime
    interaction_type: str  # "order_inquiry", "refund_request", "product_search", etc.
    intent: str
    entities: Dict[str, Any]
    sentiment: str = "neutral"
    resolution_status: str = "pending"
    agent_type: str = "ai"
    satisfaction_score: Optional[float] = None


class CustomerProfile(BaseModel):
    """Customer profile model for Neo4j storage."""
    customer_id: int
    email: str
    first_name: str = ""
    last_name: str = ""
    total_orders: int = 0
    total_spent: float = 0.0
    avg_order_value: float = 0.0
    last_order_date: Optional[datetime] = None
    preferred_categories: List[str] = []
    support_tier: str = "standard"
    lifetime_value: float = 0.0
    churn_risk: float = 0.0


class ProductRelationship(BaseModel):
    """Product relationship model for recommendations."""
    product_a_id: int
    product_b_id: int
    relationship_type: str  # "frequently_bought_together", "similar", "complementary"
    strength: float
    created_at: datetime


class Neo4jGraphitiService:
    """Neo4j Graphiti service for customer intelligence and interaction memory."""
    
    def __init__(self):
        self.uri = settings.neo4j_uri
        self.username = settings.neo4j_username
        self.password = settings.neo4j_password
        self.database = settings.neo4j_database or "neo4j"
        self.driver: Optional[AsyncDriver] = None
        self.interaction_ttl = 86400  # 24 hours for interaction memory
    
    async def connect(self):
        """Connect to Neo4j database."""
        try:
            self.driver = AsyncGraphDatabase.driver(
                self.uri,
                auth=(self.username, self.password)
            )
            
            # Verify connectivity
            await self.driver.verify_connectivity()
            
            # Create indexes and constraints
            await self._create_schema()
            
            logger.info("Connected to Neo4j Graphiti successfully")
            
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            raise
    
    async def disconnect(self):
        """Disconnect from Neo4j database."""
        if self.driver:
            await self.driver.close()
            logger.info("Disconnected from Neo4j Graphiti")
    
    async def _create_schema(self):
        """Create Neo4j schema with indexes and constraints."""
        schema_queries = [
            # Constraints
            "CREATE CONSTRAINT customer_id_unique IF NOT EXISTS FOR (c:Customer) REQUIRE c.customer_id IS UNIQUE",
            "CREATE CONSTRAINT interaction_id_unique IF NOT EXISTS FOR (i:Interaction) REQUIRE i.interaction_id IS UNIQUE",
            "CREATE CONSTRAINT product_id_unique IF NOT EXISTS FOR (p:Product) REQUIRE p.product_id IS UNIQUE",
            
            # Indexes
            "CREATE INDEX customer_email_index IF NOT EXISTS FOR (c:Customer) ON (c.email)",
            "CREATE INDEX interaction_timestamp_index IF NOT EXISTS FOR (i:Interaction) ON (i.timestamp)",
            "CREATE INDEX interaction_conversation_index IF NOT EXISTS FOR (i:Interaction) ON (i.conversation_id)",
            "CREATE INDEX product_category_index IF NOT EXISTS FOR (p:Product) ON (p.categories)"
        ]
        
        async with self.driver.session(database=self.database) as session:
            for query in schema_queries:
                try:
                    await session.run(query)
                except Exception as e:
                    logger.warning(f"Schema query failed (may already exist): {query} - {e}")
    
    async def store_current_interaction(
        self, 
        interaction: CustomerInteraction,
        delete_previous: bool = True
    ) -> bool:
        """
        Store current interaction and optionally delete previous interactions.
        
        Args:
            interaction: Current interaction to store
            delete_previous: Whether to delete previous interactions for this customer
            
        Returns:
            True if successful, False otherwise
        """
        try:
            async with self.driver.session(database=self.database) as session:
                # Delete previous interactions if requested
                if delete_previous:
                    await self._delete_previous_interactions(session, interaction.customer_id)
                
                # Store current interaction
                query = """
                MERGE (c:Customer {customer_id: $customer_id})
                CREATE (i:Interaction {
                    interaction_id: $interaction_id,
                    customer_id: $customer_id,
                    conversation_id: $conversation_id,
                    timestamp: datetime($timestamp),
                    interaction_type: $interaction_type,
                    intent: $intent,
                    entities: $entities,
                    sentiment: $sentiment,
                    resolution_status: $resolution_status,
                    agent_type: $agent_type,
                    satisfaction_score: $satisfaction_score,
                    ttl: datetime($ttl)
                })
                CREATE (c)-[:HAS_INTERACTION]->(i)
                """
                
                # Set TTL for automatic cleanup
                ttl = datetime.now() + timedelta(seconds=self.interaction_ttl)
                
                await session.run(query, {
                    "customer_id": interaction.customer_id,
                    "interaction_id": interaction.interaction_id,
                    "conversation_id": interaction.conversation_id,
                    "timestamp": interaction.timestamp.isoformat(),
                    "interaction_type": interaction.interaction_type,
                    "intent": interaction.intent,
                    "entities": json.dumps(interaction.entities),
                    "sentiment": interaction.sentiment,
                    "resolution_status": interaction.resolution_status,
                    "agent_type": interaction.agent_type,
                    "satisfaction_score": interaction.satisfaction_score,
                    "ttl": ttl.isoformat()
                })
                
                logger.info(f"Stored interaction {interaction.interaction_id} for customer {interaction.customer_id}")
                return True
                
        except Exception as e:
            logger.error(f"Error storing interaction: {e}")
            return False
    
    async def _delete_previous_interactions(self, session, customer_id: int):
        """Delete previous interactions for a customer."""
        query = """
        MATCH (c:Customer {customer_id: $customer_id})-[:HAS_INTERACTION]->(i:Interaction)
        DETACH DELETE i
        """
        
        await session.run(query, {"customer_id": customer_id})
        logger.info(f"Deleted previous interactions for customer {customer_id}")
    
    async def get_current_interaction_context(self, customer_id: int) -> Optional[Dict[str, Any]]:
        """
        Get current interaction context for a customer.
        
        Args:
            customer_id: Customer ID
            
        Returns:
            Current interaction context or None
        """
        try:
            async with self.driver.session(database=self.database) as session:
                query = """
                MATCH (c:Customer {customer_id: $customer_id})-[:HAS_INTERACTION]->(i:Interaction)
                WHERE i.timestamp > datetime() - duration('PT24H')
                RETURN i
                ORDER BY i.timestamp DESC
                LIMIT 1
                """
                
                result = await session.run(query, {"customer_id": customer_id})
                record = await result.single()
                
                if record:
                    interaction = record["i"]
                    return {
                        "interaction_id": interaction["interaction_id"],
                        "conversation_id": interaction["conversation_id"],
                        "interaction_type": interaction["interaction_type"],
                        "intent": interaction["intent"],
                        "entities": json.loads(interaction["entities"]) if interaction["entities"] else {},
                        "sentiment": interaction["sentiment"],
                        "resolution_status": interaction["resolution_status"],
                        "timestamp": interaction["timestamp"]
                    }
                
                return None
                
        except Exception as e:
            logger.error(f"Error getting interaction context: {e}")
            return None
    
    async def update_customer_profile(self, profile: CustomerProfile) -> bool:
        """
        Update customer profile in Neo4j.
        
        Args:
            profile: Customer profile to update
            
        Returns:
            True if successful, False otherwise
        """
        try:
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
                    c.support_tier = $support_tier,
                    c.lifetime_value = $lifetime_value,
                    c.churn_risk = $churn_risk,
                    c.updated_at = datetime()
                """
                
                await session.run(query, {
                    "customer_id": profile.customer_id,
                    "email": profile.email,
                    "first_name": profile.first_name,
                    "last_name": profile.last_name,
                    "total_orders": profile.total_orders,
                    "total_spent": profile.total_spent,
                    "avg_order_value": profile.avg_order_value,
                    "last_order_date": profile.last_order_date.isoformat() if profile.last_order_date else None,
                    "preferred_categories": profile.preferred_categories,
                    "support_tier": profile.support_tier,
                    "lifetime_value": profile.lifetime_value,
                    "churn_risk": profile.churn_risk
                })
                
                logger.info(f"Updated customer profile for {profile.customer_id}")
                return True
                
        except Exception as e:
            logger.error(f"Error updating customer profile: {e}")
            return False
    
    async def get_product_recommendations(
        self, 
        customer_id: int, 
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Get product recommendations based on customer behavior and graph relationships.
        
        Args:
            customer_id: Customer ID
            limit: Maximum number of recommendations
            
        Returns:
            List of product recommendations
        """
        try:
            async with self.driver.session(database=self.database) as session:
                # Get recommendations based on customer's interaction history and similar customers
                query = """
                MATCH (c:Customer {customer_id: $customer_id})
                OPTIONAL MATCH (c)-[:HAS_INTERACTION]->(i:Interaction)
                WHERE i.interaction_type = 'product_search' OR i.interaction_type = 'order_inquiry'
                
                // Find similar customers based on interaction patterns
                OPTIONAL MATCH (other:Customer)-[:HAS_INTERACTION]->(other_i:Interaction)
                WHERE other.customer_id <> $customer_id
                AND other_i.interaction_type IN ['product_search', 'order_inquiry']
                
                // Get product relationships
                OPTIONAL MATCH (p1:Product)-[r:RELATED_TO]->(p2:Product)
                WHERE r.relationship_type IN ['frequently_bought_together', 'similar']
                
                // Return recommendations with scores
                RETURN DISTINCT p2.product_id as product_id,
                       p2.name as name,
                       p2.price as price,
                       p2.categories as categories,
                       r.strength as relationship_strength,
                       count(other_i) as popularity_score
                ORDER BY relationship_strength DESC, popularity_score DESC
                LIMIT $limit
                """
                
                result = await session.run(query, {
                    "customer_id": customer_id,
                    "limit": limit
                })
                
                recommendations = []
                async for record in result:
                    if record["product_id"]:
                        recommendations.append({
                            "product_id": record["product_id"],
                            "name": record["name"],
                            "price": record["price"],
                            "categories": record["categories"],
                            "recommendation_score": (record["relationship_strength"] or 0.5) * 0.7 + 
                                                  (record["popularity_score"] or 0) * 0.3,
                            "reason": "Based on your interests and similar customers"
                        })
                
                return recommendations
                
        except Exception as e:
            logger.error(f"Error getting product recommendations: {e}")
            return []
    
    async def analyze_customer_journey(self, customer_id: int) -> Dict[str, Any]:
        """
        Analyze customer journey patterns.
        
        Args:
            customer_id: Customer ID
            
        Returns:
            Customer journey analysis
        """
        try:
            async with self.driver.session(database=self.database) as session:
                query = """
                MATCH (c:Customer {customer_id: $customer_id})-[:HAS_INTERACTION]->(i:Interaction)
                WHERE i.timestamp > datetime() - duration('P30D')
                RETURN i.interaction_type as type,
                       i.intent as intent,
                       i.sentiment as sentiment,
                       i.resolution_status as status,
                       i.timestamp as timestamp
                ORDER BY i.timestamp ASC
                """
                
                result = await session.run(query, {"customer_id": customer_id})
                
                interactions = []
                sentiments = []
                resolution_statuses = []
                
                async for record in result:
                    interactions.append({
                        "type": record["type"],
                        "intent": record["intent"],
                        "sentiment": record["sentiment"],
                        "status": record["status"],
                        "timestamp": record["timestamp"]
                    })
                    
                    if record["sentiment"]:
                        sentiments.append(record["sentiment"])
                    
                    if record["status"]:
                        resolution_statuses.append(record["status"])
                
                # Calculate journey metrics
                journey_analysis = {
                    "total_interactions": len(interactions),
                    "interaction_types": list(set([i["type"] for i in interactions])),
                    "dominant_sentiment": max(set(sentiments), key=sentiments.count) if sentiments else "neutral",
                    "resolution_rate": len([s for s in resolution_statuses if s == "resolved"]) / len(resolution_statuses) if resolution_statuses else 0,
                    "journey_path": [i["type"] for i in interactions],
                    "avg_interactions_per_issue": len(interactions) / len(set([i["intent"] for i in interactions])) if interactions else 0
                }
                
                return journey_analysis
                
        except Exception as e:
            logger.error(f"Error analyzing customer journey: {e}")
            return {}
    
    async def cleanup_expired_interactions(self) -> int:
        """
        Clean up expired interactions based on TTL.
        
        Returns:
            Number of interactions cleaned up
        """
        try:
            async with self.driver.session(database=self.database) as session:
                query = """
                MATCH (i:Interaction)
                WHERE i.ttl < datetime()
                DETACH DELETE i
                RETURN count(i) as deleted_count
                """
                
                result = await session.run(query)
                record = await result.single()
                deleted_count = record["deleted_count"] if record else 0
                
                logger.info(f"Cleaned up {deleted_count} expired interactions")
                return deleted_count
                
        except Exception as e:
            logger.error(f"Error cleaning up expired interactions: {e}")
            return 0
    
    async def health_check(self) -> bool:
        """Check Neo4j connection health."""
        try:
            if not self.driver:
                return False
            
            async with self.driver.session(database=self.database) as session:
                result = await session.run("RETURN 1 as health")
                record = await result.single()
                return record["health"] == 1
                
        except Exception as e:
            logger.error(f"Neo4j health check failed: {e}")
            return False

    async def analyze_customer_refund_history(self, customer_id: str) -> Dict[str, Any]:
        """Analyze customer refund history for risk assessment."""
        try:
            async with self.driver.session(database=self.database) as session:
                # Get refund history from the last year
                result = await session.run("""
                    MATCH (c:Customer {customer_id: $customer_id})-[r:REQUESTED_REFUND]->(o:Order)
                    WHERE r.created_at > datetime() - duration({days: 365})
                    RETURN COUNT(r) as total_refunds, 
                           AVG(r.amount) as avg_refund_amount,
                           COLLECT(r.reason) as refund_reasons
                """, customer_id=customer_id)
                
                record = await result.single()
                if record:
                    total_refunds = record["total_refunds"]
                    avg_amount = record["avg_refund_amount"] or 0
                    reasons = record["refund_reasons"] or []
                    
                    # Calculate risk factors
                    suspicious_patterns = total_refunds > 5 or any(
                        reasons.count(reason) > 2 for reason in set(reasons)
                    )
                    
                    frequency = "high" if total_refunds > 3 else "low" if total_refunds <= 1 else "medium"
                    trust_score = max(0.1, 1.0 - (total_refunds * 0.1))
                    
                    return {
                        "total_refunds_last_year": total_refunds,
                        "refund_frequency": frequency,
                        "suspicious_patterns": suspicious_patterns,
                        "customer_trust_score": trust_score,
                        "avg_refund_amount": avg_amount,
                        "common_reasons": list(set(reasons)),
                        "recommendation": "approve" if trust_score > 0.7 else "review"
                    }
                else:
                    # No refund history found - new customer
                    return {
                        "total_refunds_last_year": 0,
                        "refund_frequency": "none",
                        "suspicious_patterns": False,
                        "customer_trust_score": 0.9,
                        "avg_refund_amount": 0,
                        "common_reasons": [],
                        "recommendation": "approve"
                    }
                
        except Exception as e:
            logger.error(f"Error analyzing customer refund history: {e}")
            # Return safe defaults on error
            return {
                "total_refunds_last_year": 1,
                "refund_frequency": "low",
                "suspicious_patterns": False,
                "customer_trust_score": 0.8,
                "avg_refund_amount": 0,
                "common_reasons": [],
                "recommendation": "approve"
            }

    async def get_product_recommendations(self, customer_id: str, category: Optional[str] = None, limit: int = 5) -> List[Dict[str, Any]]:
        """Get personalized product recommendations based on customer behavior."""
        try:
            async with self.driver.session(database=self.database) as session:
                # Get recommendations based on similar customers and past interactions
                query = """
                    MATCH (c:Customer {customer_id: $customer_id})-[r1:INTERACTED_WITH]->(p1:Product)
                    MATCH (other:Customer)-[r2:INTERACTED_WITH]->(p1)
                    MATCH (other)-[r3:INTERACTED_WITH]->(p2:Product)
                    WHERE c <> other AND p1 <> p2
                """
                
                if category:
                    query += " AND p2.category = $category"
                
                query += """
                    RETURN p2.product_id as product_id, 
                           p2.name as name,
                           p2.category as category,
                           p2.price as price,
                           COUNT(r3) as recommendation_score
                    ORDER BY recommendation_score DESC
                    LIMIT $limit
                """
                
                params = {"customer_id": customer_id, "limit": limit}
                if category:
                    params["category"] = category
                
                result = await session.run(query, **params)
                
                recommendations = []
                async for record in result:
                    recommendations.append({
                        "product_id": record["product_id"],
                        "name": record["name"],
                        "category": record["category"],
                        "price": record["price"],
                        "recommendation_score": record["recommendation_score"],
                        "confidence": min(0.95, record["recommendation_score"] * 0.1)
                    })
                
                return recommendations
                
        except Exception as e:
            logger.error(f"Error getting product recommendations: {e}")
            return []

    async def close(self):
        """Close the Neo4j driver connection."""
        if self.driver:
            await self.driver.close()
            logger.info("Neo4j driver connection closed")


# Global Neo4j Graphiti service instance
neo4j_graphiti_service = Neo4jGraphitiService()