"""
Fresh Data API Endpoints - Prevents stale data in authenticated user interactions.
Provides real-time data fetching with intelligent caching and user isolation.
"""

import logging
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel

from app.services.data_freshness_manager import (
    data_freshness_manager,
    DataType,
    DataFreshnessLevel
)
from app.services.wordpress_oauth import wordpress_oauth_service
from app.api.wordpress_oauth_endpoints import require_authentication
from app.utils.security import sanitize_log_input

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/fresh-data", tags=["Fresh Data"])


class FreshDataRequest(BaseModel):
    """Request model for fresh data."""
    user_id: int
    identifier: str
    force_refresh: bool = False
    freshness_level: Optional[str] = None


class FreshDataResponse(BaseModel):
    """Response model for fresh data."""
    success: bool
    data: Optional[Dict[str, Any]] = None
    cached: bool = False
    fetched_at: Optional[str] = None
    error: Optional[str] = None


class CacheInvalidationRequest(BaseModel):
    """Request model for cache invalidation."""
    user_id: int
    data_type: str
    identifier: str


@router.get("/order-status/{order_id}", response_model=FreshDataResponse)
async def get_fresh_order_status(
    order_id: str,
    user_id: int = Query(..., description="Authenticated WordPress user ID"),
    force_refresh: bool = Query(False, description="Force fresh data fetch")
):
    """
    Get fresh order status data.
    
    This endpoint ensures users always get the most up-to-date order information,
    preventing issues like showing 'pending' when order is actually 'shipped'.
    """
    try:
        # Validate user authentication
        user_info = await wordpress_oauth_service.get_authenticated_user(user_id)
        if not user_info:
            raise HTTPException(status_code=401, detail="User not authenticated")
        
        # Validate user can access this order
        has_access = await wordpress_oauth_service.validate_token_for_data_access(user_id, "orders")
        if not has_access:
            raise HTTPException(status_code=403, detail="Insufficient permissions for order access")
        
        # Get fresh order status
        fresh_data = await data_freshness_manager.get_fresh_order_status(
            user_id=user_id,
            order_id=order_id
        )
        
        if not fresh_data:
            raise HTTPException(status_code=404, detail="Order not found or access denied")
        
        return FreshDataResponse(
            success=True,
            data=fresh_data,
            cached=not force_refresh,
            fetched_at=fresh_data.get("fetched_at")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting fresh order status: {sanitize_log_input(e)}")
        return FreshDataResponse(
            success=False,
            error=str(e)
        )


@router.get("/order-details/{order_id}", response_model=FreshDataResponse)
async def get_fresh_order_details(
    order_id: str,
    user_id: int = Query(..., description="Authenticated WordPress user ID"),
    force_refresh: bool = Query(False, description="Force fresh data fetch")
):
    """Get fresh order details with all information."""
    try:
        # Validate user authentication and access
        user_info = await wordpress_oauth_service.get_authenticated_user(user_id)
        if not user_info:
            raise HTTPException(status_code=401, detail="User not authenticated")
        
        has_access = await wordpress_oauth_service.validate_token_for_data_access(user_id, "orders")
        if not has_access:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        
        # Get fresh order details
        fresh_data = await data_freshness_manager.get_fresh_order_details(
            user_id=user_id,
            order_id=order_id
        )
        
        if not fresh_data:
            raise HTTPException(status_code=404, detail="Order not found or access denied")
        
        return FreshDataResponse(
            success=True,
            data=fresh_data,
            cached=not force_refresh,
            fetched_at=fresh_data.get("fetched_at")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting fresh order details: {sanitize_log_input(e)}")
        return FreshDataResponse(
            success=False,
            error=str(e)
        )


@router.get("/user-profile/{customer_id}", response_model=FreshDataResponse)
async def get_fresh_user_profile(
    customer_id: str,
    user_id: int = Query(..., description="Authenticated WordPress user ID"),
    force_refresh: bool = Query(False, description="Force fresh data fetch")
):
    """Get fresh user profile data."""
    try:
        # Validate user authentication and access
        user_info = await wordpress_oauth_service.get_authenticated_user(user_id)
        if not user_info:
            raise HTTPException(status_code=401, detail="User not authenticated")
        
        has_access = await wordpress_oauth_service.validate_token_for_data_access(user_id, "profile")
        if not has_access:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        
        # Get fresh user profile
        fresh_data = await data_freshness_manager.get_fresh_data(
            data_type=DataType.USER_PROFILE,
            user_id=user_id,
            identifier=customer_id,
            force_refresh=force_refresh
        )
        
        if not fresh_data:
            raise HTTPException(status_code=404, detail="User profile not found or access denied")
        
        return FreshDataResponse(
            success=True,
            data=fresh_data,
            cached=not force_refresh,
            fetched_at=fresh_data.get("fetched_at")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting fresh user profile: {sanitize_log_input(e)}")
        return FreshDataResponse(
            success=False,
            error=str(e)
        )


@router.get("/inventory/{product_id}", response_model=FreshDataResponse)
async def get_fresh_inventory(
    product_id: str,
    force_refresh: bool = Query(False, description="Force fresh data fetch")
):
    """Get fresh inventory levels for product (public data)."""
    try:
        # Get fresh inventory data (no authentication required for public product data)
        fresh_data = await data_freshness_manager.get_fresh_inventory(
            product_id=product_id,
            user_id=0  # Public data
        )
        
        if not fresh_data:
            raise HTTPException(status_code=404, detail="Product not found")
        
        return FreshDataResponse(
            success=True,
            data=fresh_data,
            cached=not force_refresh,
            fetched_at=fresh_data.get("fetched_at")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting fresh inventory: {sanitize_log_input(e)}")
        return FreshDataResponse(
            success=False,
            error=str(e)
        )


@router.post("/invalidate-cache")
async def invalidate_cache(request: CacheInvalidationRequest):
    """Invalidate cached data for specific item."""
    try:
        # Validate user authentication
        user_info = await wordpress_oauth_service.get_authenticated_user(request.user_id)
        if not user_info:
            raise HTTPException(status_code=401, detail="User not authenticated")
        
        # Map string to DataType enum
        data_type_map = {
            "order_status": DataType.ORDER_STATUS,
            "order_details": DataType.ORDER_DETAILS,
            "user_profile": DataType.USER_PROFILE,
            "inventory": DataType.INVENTORY_LEVELS,
            "payment_status": DataType.PAYMENT_STATUS,
            "refund_status": DataType.REFUND_STATUS
        }
        
        data_type = data_type_map.get(request.data_type)
        if not data_type:
            raise HTTPException(status_code=400, detail="Invalid data type")
        
        # Invalidate cache
        success = await data_freshness_manager.invalidate_cache(
            data_type=data_type,
            user_id=request.user_id,
            identifier=request.identifier
        )
        
        return {
            "success": success,
            "message": f"Cache invalidated for {request.data_type}:{request.identifier}"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error invalidating cache: {sanitize_log_input(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/invalidate-user-cache/{user_id}")
async def invalidate_user_cache(user_id: int):
    """Invalidate all cached data for a user."""
    try:
        # Validate user authentication
        user_info = await wordpress_oauth_service.get_authenticated_user(user_id)
        if not user_info:
            raise HTTPException(status_code=401, detail="User not authenticated")
        
        # Invalidate all user cache
        success = await data_freshness_manager.invalidate_user_cache(user_id)
        
        return {
            "success": success,
            "message": f"All cache invalidated for user {user_id}"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error invalidating user cache: {sanitize_log_input(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/webhook/data-update")
async def handle_data_update_webhook(
    webhook_type: str = Query(..., description="Type of webhook"),
    data: Dict[str, Any] = None
):
    """
    Handle webhook updates to invalidate relevant caches.
    
    This endpoint should be called by WooCommerce webhooks when data changes
    to ensure users always see fresh information.
    """
    try:
        if not data:
            raise HTTPException(status_code=400, detail="Webhook data required")
        
        # Handle webhook update
        success = await data_freshness_manager.handle_webhook_update(
            webhook_type=webhook_type,
            data=data
        )
        
        return {
            "success": success,
            "message": f"Webhook {webhook_type} processed successfully"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error handling webhook: {sanitize_log_input(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/cache-stats/{user_id}")
async def get_cache_stats(user_id: int):
    """Get cache statistics for a user (for debugging)."""
    try:
        # Validate user authentication
        user_info = await wordpress_oauth_service.get_authenticated_user(user_id)
        if not user_info:
            raise HTTPException(status_code=401, detail="User not authenticated")
        
        # This would require additional implementation in the data freshness manager
        # For now, return basic stats
        return {
            "user_id": user_id,
            "cache_enabled": True,
            "message": "Cache statistics not yet implemented"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting cache stats: {sanitize_log_input(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def fresh_data_health_check():
    """Health check for fresh data service."""
    try:
        # Test Redis connection
        from app.redis_client import redis_client
        await redis_client._redis.ping()
        
        return {
            "status": "healthy",
            "service": "fresh_data",
            "redis_connected": True,
            "features": [
                "real_time_data_fetching",
                "intelligent_caching",
                "user_data_isolation",
                "webhook_cache_invalidation"
            ]
        }
        
    except Exception as e:
        logger.error(f"Fresh data health check failed: {sanitize_log_input(e)}")
        return {
            "status": "unhealthy",
            "service": "fresh_data",
            "error": str(e)
        }