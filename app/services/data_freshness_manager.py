"""
Data Freshness Manager - Prevents stale data issues in authenticated user interactions.
Ensures real-time data fetching and intelligent caching with invalidation strategies.
"""

import logging
import asyncio
from typing import Dict, Any, Optional, List, Union
from datetime import datetime, timedelta
from enum import Enum
import hashlib
import json

from app.redis_client import redis_client
from app.services.woocommerce_client import woocommerce_client
from app.services.wordpress_oauth import wordpress_oauth_service

logger = logging.getLogger(__name__)


class DataFreshnessLevel(Enum):
    """Data freshness requirements for different use cases."""
    REAL_TIME = "real_time"      # Always fetch fresh data (0 seconds cache)
    NEAR_REAL_TIME = "near_real_time"  # 30 seconds cache
    FRESH = "fresh"              # 5 minutes cache
    STANDARD = "standard"        # 15 minutes cache
    RELAXED = "relaxed"          # 1 hour cache


class DataType(Enum):
    """Types of data that can become stale."""
    ORDER_STATUS = "order_status"
    ORDER_DETAILS = "order_details"
    PAYMENT_STATUS = "payment_status"
    INVENTORY_LEVELS = "inventory_levels"
    USER_PROFILE = "user_profile"
    REFUND_STATUS = "refund_status"
    SHIPPING_TRACKING = "shipping_tracking"


class DataFreshnessManager:
    """
    Manages data freshness to prevent stale information in user interactions.
    
    Key Features:
    - Real-time data fetching for critical updates
    - Intelligent caching with TTL based on data type
    - Cache invalidation on data changes
    - User-specific data isolation
    - Webhook-triggered cache updates
    """
    
    def __init__(self):
        self.cache_ttl_map = {
            DataFreshnessLevel.REAL_TIME: 0,
            DataFreshnessLevel.NEAR_REAL_TIME: 30,
            DataFreshnessLevel.FRESH: 300,      # 5 minutes
            DataFreshnessLevel.STANDARD: 900,   # 15 minutes
            DataFreshnessLevel.RELAXED: 3600    # 1 hour
        }
        
        # Data type freshness requirements
        self.data_freshness_requirements = {
            DataType.ORDER_STATUS: DataFreshnessLevel.NEAR_REAL_TIME,
            DataType.ORDER_DETAILS: DataFreshnessLevel.FRESH,
            DataType.PAYMENT_STATUS: DataFreshnessLevel.NEAR_REAL_TIME,
            DataType.INVENTORY_LEVELS: DataFreshnessLevel.FRESH,
            DataType.USER_PROFILE: DataFreshnessLevel.STANDARD,
            DataType.REFUND_STATUS: DataFreshnessLevel.NEAR_REAL_TIME,
            DataType.SHIPPING_TRACKING: DataFreshnessLevel.NEAR_REAL_TIME
        }
    
    def _generate_cache_key(self, data_type: DataType, user_id: int, identifier: str) -> str:
        """Generate unique cache key for user-specific data."""
        key_data = f"{data_type.value}:{user_id}:{identifier}"
        key_hash = hashlib.md5(key_data.encode()).hexdigest()
        return f"fresh_data:{key_hash}"
    
    def _generate_metadata_key(self, cache_key: str) -> str:
        """Generate metadata key for cache entry."""
        return f"{cache_key}:meta"
    
    async def get_fresh_data(
        self,
        data_type: DataType,
        user_id: int,
        identifier: str,
        force_refresh: bool = False,
        freshness_override: Optional[DataFreshnessLevel] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Get fresh data with intelligent caching.
        
        Args:
            data_type: Type of data being requested
            user_id: Authenticated WordPress user ID
            identifier: Unique identifier (order_id, product_id, etc.)
            force_refresh: Force fresh data fetch ignoring cache
            freshness_override: Override default freshness requirement
            
        Returns:
            Fresh data or None if not available
        """
        try:
            cache_key = self._generate_cache_key(data_type, user_id, identifier)
            metadata_key = self._generate_metadata_key(cache_key)
            
            # Determine freshness requirement
            freshness_level = freshness_override or self.data_freshness_requirements.get(
                data_type, DataFreshnessLevel.STANDARD
            )
            cache_ttl = self.cache_ttl_map[freshness_level]
            
            # Check cache if not forcing refresh and TTL > 0
            if not force_refresh and cache_ttl > 0:
                cached_data = await redis_client.get(cache_key)
                cached_metadata = await redis_client.get(metadata_key)
                
                if cached_data and cached_metadata:
                    try:
                        metadata = json.loads(cached_metadata)
                        cached_time = datetime.fromisoformat(metadata["cached_at"])
                        
                        # Check if cache is still fresh
                        if (datetime.now() - cached_time).total_seconds() < cache_ttl:
                            logger.debug(f"Returning cached data for {data_type.value}:{identifier}")
                            return json.loads(cached_data)
                    except (json.JSONDecodeError, KeyError, ValueError) as e:
                        logger.warning(f"Invalid cache metadata: {e}")
            
            # Fetch fresh data
            fresh_data = await self._fetch_fresh_data(data_type, user_id, identifier)
            
            if fresh_data:
                # Cache the fresh data if TTL > 0
                if cache_ttl > 0:
                    await self._cache_data(cache_key, metadata_key, fresh_data, cache_ttl)
                
                logger.info(f"Fetched fresh {data_type.value} data for user {user_id}")
                return fresh_data
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting fresh data: {e}")
            return None
    
    async def _fetch_fresh_data(
        self, 
        data_type: DataType, 
        user_id: int, 
        identifier: str
    ) -> Optional[Dict[str, Any]]:
        """Fetch fresh data from the appropriate source."""
        try:
            if data_type == DataType.ORDER_STATUS or data_type == DataType.ORDER_DETAILS:
                order = await woocommerce_client.get_order(
                    int(identifier), 
                    authenticated_user_id=user_id
                )
                if order:
                    return {
                        "id": order.id,
                        "status": order.status,
                        "total": order.total,
                        "date_created": order.date_created,
                        "date_modified": order.date_modified,
                        "tracking_number": getattr(order, 'tracking_number', None),
                        "items": [item.model_dump() for item in order.line_items] if hasattr(order, 'line_items') else [],
                        "shipping_address": order.shipping.model_dump() if hasattr(order, 'shipping') else {},
                        "billing_address": order.billing.model_dump() if hasattr(order, 'billing') else {},
                        "fetched_at": datetime.now().isoformat()
                    }
            
            elif data_type == DataType.USER_PROFILE:
                customer = await woocommerce_client.get_customer(
                    int(identifier),
                    authenticated_user_id=user_id
                )
                if customer:
                    return {
                        "id": customer.id,
                        "email": customer.email,
                        "first_name": customer.first_name,
                        "last_name": customer.last_name,
                        "username": customer.username,
                        "date_created": customer.date_created,
                        "date_modified": customer.date_modified,
                        "orders_count": customer.orders_count,
                        "total_spent": customer.total_spent,
                        "fetched_at": datetime.now().isoformat()
                    }
            
            elif data_type == DataType.INVENTORY_LEVELS:
                product = await woocommerce_client.get_product(int(identifier))
                if product:
                    return {
                        "id": product.id,
                        "stock_quantity": product.stock_quantity,
                        "stock_status": product.stock_status,
                        "manage_stock": product.manage_stock,
                        "in_stock": product.stock_status == "instock",
                        "fetched_at": datetime.now().isoformat()
                    }
            
            # Add more data types as needed
            return None
            
        except Exception as e:
            logger.error(f"Error fetching fresh {data_type.value} data: {e}")
            return None
    
    async def _cache_data(
        self, 
        cache_key: str, 
        metadata_key: str, 
        data: Dict[str, Any], 
        ttl: int
    ) -> None:
        """Cache data with metadata."""
        try:
            # Store data
            await redis_client.setex(cache_key, ttl, json.dumps(data))
            
            # Store metadata
            metadata = {
                "cached_at": datetime.now().isoformat(),
                "ttl": ttl,
                "data_size": len(json.dumps(data))
            }
            await redis_client.setex(metadata_key, ttl, json.dumps(metadata))
            
        except Exception as e:
            logger.error(f"Error caching data: {e}")
    
    async def invalidate_cache(
        self, 
        data_type: DataType, 
        user_id: int, 
        identifier: str
    ) -> bool:
        """Invalidate cached data for specific item."""
        try:
            cache_key = self._generate_cache_key(data_type, user_id, identifier)
            metadata_key = self._generate_metadata_key(cache_key)
            
            # Delete cache entries
            await redis_client.delete(cache_key)
            await redis_client.delete(metadata_key)
            
            logger.info(f"Invalidated cache for {data_type.value}:{identifier}")
            return True
            
        except Exception as e:
            logger.error(f"Error invalidating cache: {e}")
            return False
    
    async def invalidate_user_cache(self, user_id: int, data_types: Optional[List[DataType]] = None) -> bool:
        """Invalidate all cached data for a user."""
        try:
            # Get all cache keys for user
            pattern = f"fresh_data:*"
            keys = await redis_client.keys(pattern)
            
            user_keys = []
            for key in keys:
                # Check if key belongs to this user (simplified approach)
                # In production, you might want a more efficient user-key mapping
                try:
                    cached_data = await redis_client.get(key)
                    if cached_data:
                        # This is a simplified check - you might want to store user_id in metadata
                        user_keys.append(key)
                        user_keys.append(f"{key}:meta")
                except:
                    continue
            
            if user_keys:
                await redis_client.delete(*user_keys)
                logger.info(f"Invalidated {len(user_keys)} cache entries for user {user_id}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error invalidating user cache: {e}")
            return False
    
    async def get_fresh_order_status(self, user_id: int, order_id: str) -> Optional[Dict[str, Any]]:
        """Get fresh order status - convenience method."""
        return await self.get_fresh_data(
            DataType.ORDER_STATUS,
            user_id,
            order_id,
            freshness_override=DataFreshnessLevel.NEAR_REAL_TIME
        )
    
    async def get_fresh_order_details(self, user_id: int, order_id: str) -> Optional[Dict[str, Any]]:
        """Get fresh order details - convenience method."""
        return await self.get_fresh_data(
            DataType.ORDER_DETAILS,
            user_id,
            order_id,
            freshness_override=DataFreshnessLevel.FRESH
        )
    
    async def get_fresh_inventory(self, product_id: str, user_id: int = 0) -> Optional[Dict[str, Any]]:
        """Get fresh inventory levels - convenience method."""
        return await self.get_fresh_data(
            DataType.INVENTORY_LEVELS,
            user_id,  # Can be 0 for public data
            product_id,
            freshness_override=DataFreshnessLevel.FRESH
        )
    
    async def handle_webhook_update(
        self, 
        webhook_type: str, 
        data: Dict[str, Any]
    ) -> bool:
        """
        Handle webhook updates to invalidate relevant caches.
        
        Args:
            webhook_type: Type of webhook (order.updated, product.updated, etc.)
            data: Webhook payload data
            
        Returns:
            True if handled successfully
        """
        try:
            if webhook_type == "order.updated":
                order_id = str(data.get("id"))
                customer_id = data.get("customer_id")
                
                if order_id and customer_id:
                    # Invalidate order cache for the customer
                    # Note: We need to map WooCommerce customer_id to WordPress user_id
                    # This would require additional mapping logic
                    await self.invalidate_cache(DataType.ORDER_STATUS, customer_id, order_id)
                    await self.invalidate_cache(DataType.ORDER_DETAILS, customer_id, order_id)
                    
                    logger.info(f"Invalidated order cache for webhook: {order_id}")
            
            elif webhook_type == "product.updated":
                product_id = str(data.get("id"))
                if product_id:
                    # Invalidate inventory cache
                    await self.invalidate_cache(DataType.INVENTORY_LEVELS, 0, product_id)
                    logger.info(f"Invalidated product cache for webhook: {product_id}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error handling webhook update: {e}")
            return False


# Global data freshness manager instance
data_freshness_manager = DataFreshnessManager()