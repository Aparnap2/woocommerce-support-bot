"""
Neo4j Database Setup - Initialize real e-commerce graph database schema and data.
Sets up the complete graph structure for customer intelligence and behavior tracking.
"""

import logging
import asyncio
from typing import Dict, Any, List
from datetime import datetime, timedelta
import json

from app.services.neo4j_real_operations import neo4j_real_operations_service
from app.services.woocommerce_client import woocommerce_client
from app.config import settings

logger = logging.getLogger(__name__)


class Neo4jDatabaseSetup:
    """Setup and initialize Neo4j database for e-commerce operations."""
    
    def __init__(self):
        self.service = neo4j_real_operations_service
    
    async def initialize_complete_database(self) -> bool:
        """Initialize complete Neo4j database with real e-commerce schema and sample data."""
        try:
            logger.info("Starting Neo4j database initialization...")
            
            # Connect to Neo4j
            await self.service.connect()
            
            # Create comprehensive schema
            await self._create_comprehensive_schema()
            
            # Initialize with sample data for development
            await self._create_sample_data()
            
            # Set up automated cleanup tasks
            await self._setup_automated_cleanup()
            
            logger.info("Neo4j database initialization completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error initializing Neo4j database: {e}")
            return False
    
    async def _create_comprehensive_schema(self):
        """Create comprehensive e-commerce graph schema."""
        try:
            async with self.service.driver.session(database=self.service.database) as session:
                # Advanced schema queries
                schema_queries = [
                    # Node constraints and uniqueness
                    "CREATE CONSTRAINT customer_id_constraint IF NOT EXISTS FOR (c:Customer) REQUIRE c.customer_id IS UNIQUE",
                    "CREATE CONSTRAINT product_id_constraint IF NOT EXISTS FOR (p:Product) REQUIRE p.product_id IS UNIQUE",
                    "CREATE CONSTRAINT order_id_constraint IF NOT EXISTS FOR (o:Order) REQUIRE o.order_id IS UNIQUE",
                    "CREATE CONSTRAINT category_name_constraint IF NOT EXISTS FOR (cat:Category) REQUIRE cat.name IS UNIQUE",
                    "CREATE CONSTRAINT session_id_constraint IF NOT EXISTS FOR (s:Session) REQUIRE s.session_id IS UNIQUE",
                    "CREATE CONSTRAINT behavior_id_constraint IF NOT EXISTS FOR (b:Behavior) REQUIRE b.behavior_id IS UNIQUE",
                    "CREATE CONSTRAINT search_query_constraint IF NOT EXISTS FOR (sq:SearchQuery) REQUIRE sq.query IS UNIQUE",
                    
                    # Performance indexes
                    "CREATE INDEX customer_email_index IF NOT EXISTS FOR (c:Customer) ON (c.email)",
                    "CREATE INDEX customer_tier_index IF NOT EXISTS FOR (c:Customer) ON (c.support_tier)",
                    "CREATE INDEX product_category_index IF NOT EXISTS FOR (p:Product) ON (p.category)",
                    "CREATE INDEX product_price_index IF NOT EXISTS FOR (p:Product) ON (p.price)",
                    "CREATE INDEX product_stock_index IF NOT EXISTS FOR (p:Product) ON (p.in_stock)",
                    "CREATE INDEX behavior_timestamp_index IF NOT EXISTS FOR (b:Behavior) ON (b.timestamp)",
                    "CREATE INDEX behavior_type_index IF NOT EXISTS FOR (b:Behavior) ON (b.behavior_type)",
                    "CREATE INDEX order_status_index IF NOT EXISTS FOR (o:Order) ON (o.status)",
                    "CREATE INDEX order_date_index IF NOT EXISTS FOR (o:Order) ON (o.created_at)",
                    "CREATE INDEX session_timestamp_index IF NOT EXISTS FOR (s:Session) ON (s.created_at)",
                    
                    # Composite indexes for complex queries
                    "CREATE INDEX customer_behavior_composite IF NOT EXISTS FOR (b:Behavior) ON (b.customer_id, b.timestamp, b.behavior_type)",
                    "CREATE INDEX product_recommendation_composite IF NOT EXISTS FOR (p:Product) ON (p.category, p.price, p.in_stock)",
                    "CREATE INDEX customer_order_composite IF NOT EXISTS FOR (o:Order) ON (o.customer_id, o.created_at, o.status)",
                    
                    # Full-text search indexes
                    "CREATE FULLTEXT INDEX product_search_index IF NOT EXISTS FOR (p:Product) ON EACH [p.name, p.description]",
                    "CREATE FULLTEXT INDEX customer_search_index IF NOT EXISTS FOR (c:Customer) ON EACH [c.first_name, c.last_name, c.email]",
                ]
                
                for query in schema_queries:
                    try:
                        await session.run(query)
                        logger.debug(f"Executed schema query: {query}")
                    except Exception as e:
                        logger.warning(f"Schema query may already exist: {query} - {e}")
                
                logger.info("Comprehensive schema created successfully")
                
        except Exception as e:
            logger.error(f"Error creating comprehensive schema: {e}")
            raise
    
    async def _create_sample_data(self):
        """Create sample data for development and testing."""
        try:
            async with self.service.driver.session(database=self.service.database) as session:
                # Create sample categories
                categories = [
                    {"name": "Electronics", "description": "Electronic devices and accessories"},
                    {"name": "Clothing", "description": "Fashion and apparel"},
                    {"name": "Home & Garden", "description": "Home improvement and garden supplies"},
                    {"name": "Books", "description": "Books and educational materials"},
                    {"name": "Sports", "description": "Sports equipment and accessories"}
                ]
                
                for category in categories:
                    await session.run("""
                        MERGE (cat:Category {name: $name})
                        SET cat.description = $description,
                            cat.created_at = datetime(),
                            cat.product_count = 0,
                            cat.avg_price = 0.0
                    """, category)
                
                # Create sample products
                products = [
                    {
                        "product_id": 1001,
                        "name": "Wireless Bluetooth Headphones",
                        "description": "High-quality wireless headphones with noise cancellation",
                        "price": 99.99,
                        "category": "Electronics",
                        "sku": "WBH-001",
                        "in_stock": True,
                        "stock_quantity": 25
                    },
                    {
                        "product_id": 1002,
                        "name": "Cotton T-Shirt",
                        "description": "Comfortable 100% cotton t-shirt",
                        "price": 19.99,
                        "category": "Clothing",
                        "sku": "CTS-001",
                        "in_stock": True,
                        "stock_quantity": 50
                    },
                    {
                        "product_id": 1003,
                        "name": "Garden Hose",
                        "description": "50ft expandable garden hose",
                        "price": 29.99,
                        "category": "Home & Garden",
                        "sku": "GH-001",
                        "in_stock": True,
                        "stock_quantity": 15
                    },
                    {
                        "product_id": 1004,
                        "name": "Programming Book",
                        "description": "Learn Python programming",
                        "price": 39.99,
                        "category": "Books",
                        "sku": "PB-001",
                        "in_stock": True,
                        "stock_quantity": 30
                    },
                    {
                        "product_id": 1005,
                        "name": "Tennis Racket",
                        "description": "Professional tennis racket",
                        "price": 79.99,
                        "category": "Sports",
                        "sku": "TR-001",
                        "in_stock": True,
                        "stock_quantity": 12
                    }
                ]
                
                for product in products:
                    await session.run("""
                        MERGE (p:Product {product_id: $product_id})
                        SET p.name = $name,
                            p.description = $description,
                            p.price = $price,
                            p.category = $category,
                            p.sku = $sku,
                            p.in_stock = $in_stock,
                            p.stock_quantity = $stock_quantity,
                            p.created_at = datetime(),
                            p.updated_at = datetime()
                        
                        MERGE (cat:Category {name: $category})
                        MERGE (p)-[:BELONGS_TO]->(cat)
                    """, product)
                
                # Create product relationships
                relationships = [
                    {"product_a": 1001, "product_b": 1005, "type": "frequently_bought_together", "strength": 0.8},
                    {"product_a": 1002, "product_b": 1003, "type": "similar", "strength": 0.6},
                    {"product_a": 1004, "product_b": 1001, "type": "complementary", "strength": 0.7},
                ]
                
                for rel in relationships:
                    await session.run("""
                        MATCH (p1:Product {product_id: $product_a})
                        MATCH (p2:Product {product_id: $product_b})
                        MERGE (p1)-[r:RELATED_TO]->(p2)
                        SET r.relationship_type = $type,
                            r.strength = $strength,
                            r.created_at = datetime()
                    """, rel)
                
                # Create sample customers
                customers = [
                    {
                        "customer_id": 2001,
                        "email": "john.doe@example.com",
                        "first_name": "John",
                        "last_name": "Doe",
                        "support_tier": "premium"
                    },
                    {
                        "customer_id": 2002,
                        "email": "jane.smith@example.com",
                        "first_name": "Jane",
                        "last_name": "Smith",
                        "support_tier": "standard"
                    },
                    {
                        "customer_id": 2003,
                        "email": "bob.wilson@example.com",
                        "first_name": "Bob",
                        "last_name": "Wilson",
                        "support_tier": "standard"
                    }
                ]
                
                for customer in customers:
                    await session.run("""
                        MERGE (c:Customer {customer_id: $customer_id})
                        SET c.email = $email,
                            c.first_name = $first_name,
                            c.last_name = $last_name,
                            c.support_tier = $support_tier,
                            c.created_at = datetime(),
                            c.total_orders = 0,
                            c.total_spent = 0.0,
                            c.lifetime_value = 0.0,
                            c.churn_risk = 0.1
                    """, customer)
                
                # Create sample customer behaviors
                behaviors = [
                    {
                        "customer_id": 2001,
                        "behavior_type": "product_view",
                        "product_id": 1001,
                        "timestamp": (datetime.now() - timedelta(hours=2)).isoformat()
                    },
                    {
                        "customer_id": 2001,
                        "behavior_type": "add_to_cart",
                        "product_id": 1001,
                        "timestamp": (datetime.now() - timedelta(hours=1)).isoformat()
                    },
                    {
                        "customer_id": 2002,
                        "behavior_type": "search",
                        "search_query": "cotton shirt",
                        "timestamp": (datetime.now() - timedelta(hours=3)).isoformat()
                    },
                    {
                        "customer_id": 2002,
                        "behavior_type": "product_view",
                        "product_id": 1002,
                        "timestamp": (datetime.now() - timedelta(hours=2)).isoformat()
                    }
                ]
                
                for behavior in behaviors:
                    behavior_id = f"BEH-{behavior['customer_id']}-{datetime.now().timestamp()}"
                    
                    query = """
                    MATCH (c:Customer {customer_id: $customer_id})
                    CREATE (b:Behavior {
                        behavior_id: $behavior_id,
                        behavior_type: $behavior_type,
                        timestamp: datetime($timestamp),
                        interaction_data: '{}'
                    })
                    CREATE (c)-[:HAS_BEHAVIOR]->(b)
                    """
                    
                    params = {
                        "customer_id": behavior["customer_id"],
                        "behavior_id": behavior_id,
                        "behavior_type": behavior["behavior_type"],
                        "timestamp": behavior["timestamp"]
                    }
                    
                    if "product_id" in behavior:
                        query += """
                        MATCH (p:Product {product_id: $product_id})
                        CREATE (b)-[:INVOLVES_PRODUCT]->(p)
                        
                        MERGE (c)-[r:INTERACTED_WITH]->(p)
                        ON CREATE SET r.strength = 1, r.first_interaction = datetime($timestamp)
                        ON MATCH SET r.strength = r.strength + 1, r.last_interaction = datetime($timestamp)
                        """
                        params["product_id"] = behavior["product_id"]
                    
                    if "search_query" in behavior:
                        query += """
                        MERGE (sq:SearchQuery {query: $search_query})
                        CREATE (b)-[:HAS_SEARCH_QUERY]->(sq)
                        """
                        params["search_query"] = behavior["search_query"]
                    
                    await session.run(query, params)
                
                logger.info("Sample data created successfully")
                
        except Exception as e:
            logger.error(f"Error creating sample data: {e}")
            raise
    
    async def _setup_automated_cleanup(self):
        """Set up automated cleanup procedures."""
        try:
            async with self.service.driver.session(database=self.service.database) as session:
                # Create cleanup procedures
                cleanup_queries = [
                    # Procedure to clean up expired behaviors
                    """
                    CREATE OR REPLACE PROCEDURE cleanupExpiredBehaviors()
                    CALL {
                        MATCH (b:Behavior)
                        WHERE b.ttl < datetime()
                        DETACH DELETE b
                        RETURN count(b) as deleted_count
                    }
                    RETURN deleted_count
                    """,
                    
                    # Procedure to update customer metrics
                    """
                    CREATE OR REPLACE PROCEDURE updateCustomerMetrics()
                    CALL {
                        MATCH (c:Customer)-[:PLACED_ORDER]->(o:Order)
                        WITH c, count(o) as order_count, sum(o.total) as total_spent
                        SET c.total_orders = order_count,
                            c.total_spent = total_spent,
                            c.avg_order_value = total_spent / order_count,
                            c.updated_at = datetime()
                        RETURN count(c) as updated_customers
                    }
                    RETURN updated_customers
                    """
                ]
                
                for query in cleanup_queries:
                    try:
                        await session.run(query)
                    except Exception as e:
                        logger.warning(f"Cleanup procedure may already exist: {e}")
                
                logger.info("Automated cleanup procedures set up successfully")
                
        except Exception as e:
            logger.error(f"Error setting up automated cleanup: {e}")
    
    async def verify_database_setup(self) -> Dict[str, Any]:
        """Verify that the database is properly set up."""
        try:
            async with self.service.driver.session(database=self.service.database) as session:
                # Check node counts
                node_counts = {}
                node_types = ["Customer", "Product", "Category", "Behavior", "Order", "Session"]
                
                for node_type in node_types:
                    result = await session.run(f"MATCH (n:{node_type}) RETURN count(n) as count")
                    record = await result.single()
                    node_counts[node_type] = record["count"] if record else 0
                
                # Check relationship counts
                rel_result = await session.run("MATCH ()-[r]->() RETURN count(r) as total_relationships")
                rel_record = await rel_result.single()
                total_relationships = rel_record["total_relationships"] if rel_record else 0
                
                # Check indexes
                index_result = await session.run("SHOW INDEXES")
                indexes = []
                async for record in index_result:
                    indexes.append(record["name"])
                
                verification_result = {
                    "database_connected": True,
                    "node_counts": node_counts,
                    "total_relationships": total_relationships,
                    "total_indexes": len(indexes),
                    "sample_data_present": node_counts.get("Customer", 0) > 0 and node_counts.get("Product", 0) > 0,
                    "verification_timestamp": datetime.now().isoformat()
                }
                
                logger.info(f"Database verification completed: {verification_result}")
                return verification_result
                
        except Exception as e:
            logger.error(f"Error verifying database setup: {e}")
            return {
                "database_connected": False,
                "error": str(e),
                "verification_timestamp": datetime.now().isoformat()
            }


# Global database setup instance
neo4j_database_setup = Neo4jDatabaseSetup()


async def initialize_neo4j_database():
    """Initialize Neo4j database - can be called from startup."""
    return await neo4j_database_setup.initialize_complete_database()


async def verify_neo4j_setup():
    """Verify Neo4j database setup - can be called for health checks."""
    return await neo4j_database_setup.verify_database_setup()


if __name__ == "__main__":
    # Run database initialization
    async def main():
        print("Initializing Neo4j database...")
        success = await initialize_neo4j_database()
        
        if success:
            print("✅ Neo4j database initialized successfully")
            
            # Verify setup
            verification = await verify_neo4j_setup()
            print(f"📊 Verification results: {json.dumps(verification, indent=2)}")
        else:
            print("❌ Neo4j database initialization failed")
    
    asyncio.run(main())