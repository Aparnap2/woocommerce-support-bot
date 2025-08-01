"""Redis client configuration for session management and caching."""

import json
import logging
from typing import Any, Optional, Union
from redis.asyncio import Redis, ConnectionPool
from redis.exceptions import RedisError

from app.config import settings

logger = logging.getLogger(__name__)


class RedisClient:
    """Async Redis client wrapper for session management and caching."""
    
    def __init__(self):
        self._pool: Optional[ConnectionPool] = None
        self._redis: Optional[Redis] = None
    
    async def connect(self) -> None:
        """Initialize Redis connection pool."""
        try:
            self._pool = ConnectionPool.from_url(
                settings.redis_url,
                decode_responses=True,
                max_connections=20,
                retry_on_timeout=True,
            )
            self._redis = Redis(connection_pool=self._pool)
            
            # Test connection
            await self._redis.ping()
            logger.info("Redis connection established successfully")
            
        except RedisError as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise
    
    async def disconnect(self) -> None:
        """Close Redis connections."""
        if self._redis:
            await self._redis.close()
        if self._pool:
            await self._pool.disconnect()
        logger.info("Redis connection closed")
    
    async def set(
        self, 
        key: str, 
        value: Union[str, dict, list], 
        ttl: Optional[int] = None
    ) -> bool:
        """
        Set a key-value pair in Redis.
        
        Args:
            key: Redis key
            value: Value to store (will be JSON serialized if not string)
            ttl: Time to live in seconds
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            if not isinstance(value, str):
                value = json.dumps(value)
            
            if ttl:
                return await self._redis.setex(key, ttl, value)
            else:
                return await self._redis.set(key, value)
                
        except RedisError as e:
            logger.error(f"Redis SET error for key {key}: {e}")
            return False
    
    async def get(self, key: str, parse_json: bool = True) -> Optional[Any]:
        """
        Get a value from Redis.
        
        Args:
            key: Redis key
            parse_json: Whether to parse JSON response
            
        Returns:
            Value from Redis or None if not found
        """
        try:
            value = await self._redis.get(key)
            if value is None:
                return None
            
            if parse_json:
                try:
                    return json.loads(value)
                except json.JSONDecodeError:
                    return value
            return value
            
        except RedisError as e:
            logger.error(f"Redis GET error for key {key}: {e}")
            return None
    
    async def delete(self, key: str) -> bool:
        """
        Delete a key from Redis.
        
        Args:
            key: Redis key to delete
            
        Returns:
            bool: True if key was deleted, False otherwise
        """
        try:
            result = await self._redis.delete(key)
            return result > 0
        except RedisError as e:
            logger.error(f"Redis DELETE error for key {key}: {e}")
            return False
    
    async def exists(self, key: str) -> bool:
        """
        Check if a key exists in Redis.
        
        Args:
            key: Redis key to check
            
        Returns:
            bool: True if key exists, False otherwise
        """
        try:
            return await self._redis.exists(key) > 0
        except RedisError as e:
            logger.error(f"Redis EXISTS error for key {key}: {e}")
            return False
    
    async def set_session(
        self, 
        session_id: str, 
        session_data: dict, 
        ttl: int = 3600
    ) -> bool:
        """
        Store session data with automatic TTL.
        
        Args:
            session_id: Unique session identifier
            session_data: Session data to store
            ttl: Session TTL in seconds (default: 1 hour)
            
        Returns:
            bool: True if successful, False otherwise
        """
        session_key = f"session:{session_id}"
        return await self.set(session_key, session_data, ttl)
    
    async def get_session(self, session_id: str) -> Optional[dict]:
        """
        Retrieve session data.
        
        Args:
            session_id: Unique session identifier
            
        Returns:
            Session data dict or None if not found
        """
        session_key = f"session:{session_id}"
        return await self.get(session_key)
    
    async def delete_session(self, session_id: str) -> bool:
        """
        Delete session data.
        
        Args:
            session_id: Unique session identifier
            
        Returns:
            bool: True if session was deleted, False otherwise
        """
        session_key = f"session:{session_id}"
        return await self.delete(session_key)


# Global Redis client instance
redis_client = RedisClient()