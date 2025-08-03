"""
WooCommerce Webhook Handlers for Real-time Updates
Handles order status changes, product updates, and customer events
"""

import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
import json

from fastapi import APIRouter, Request, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
import hmac
import hashlib

from app.config import settings
from app.models.woocommerce_models import WooCommerceOrder, WooCommerceProduct, WooCommerceCustomer
from app.services.woocommerce_client import woocommerce_client
from app.redis_client import redis_client
from app.services.data_freshness_manager import data_freshness_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks/woocommerce", tags=["WooCommerce Webhooks"])


def verify_webhook_signature(payload: bytes, signature: str, secret: str) -> bool:
    """Verify WooCommerce webhook signature."""
    try:
        # WooCommerce uses HMAC-SHA256
        expected_signature = hmac.new(
            secret.encode('utf-8'),
            payload,
            hashlib.sha256
        ).hexdigest()
        
        # Remove 'sha256=' prefix if present
        if signature.startswith('sha256='):
            signature = signature[7:]
        
        return hmac.compare_digest(expected_signature, signature)
    except Exception as e:
        logger.error(f"Error verifying webhook signature: {e}")
        return False


async def cache_order_update(order_data: Dict[str, Any]):
    """Cache order update for real-time notifications."""
    try:
        order_id = str(order_data.get("id"))
        cache_key = f"order_update:{order_id}"
        
        # Cache for 1 hour
        await redis_client.setex(
            cache_key,
            3600,
            json.dumps({
                "order_id": order_id,
                "status": order_data.get("status"),
                "updated_at": datetime.now().isoformat(),
                "tracking_number": order_data.get("meta_data", {}).get("_tracking_number"),
                "customer_id": str(order_data.get("customer_id", ""))
            })
        )
        
        # Also cache for customer lookup
        customer_id = str(order_data.get("customer_id", ""))
        if customer_id and customer_id != "0":
            customer_cache_key = f"customer_orders:{customer_id}"
            await redis_client.sadd(customer_cache_key, order_id)
            await redis_client.expire(customer_cache_key, 3600)
        
        logger.info(f"Cached order update for order {order_id}")
        
    except Exception as e:
        logger.error(f"Error caching order update: {e}")


async def cache_product_update(product_data: Dict[str, Any]):
    """Cache product update for inventory and pricing changes."""
    try:
        product_id = str(product_data.get("id"))
        cache_key = f"product_update:{product_id}"
        
        # Cache for 30 minutes
        await redis_client.setex(
            cache_key,
            1800,
            json.dumps({
                "product_id": product_id,
                "name": product_data.get("name"),
                "price": product_data.get("price"),
                "stock_quantity": product_data.get("stock_quantity"),
                "in_stock": product_data.get("in_stock"),
                "updated_at": datetime.now().isoformat()
            })
        )
        
        logger.info(f"Cached product update for product {product_id}")
        
    except Exception as e:
        logger.error(f"Error caching product update: {e}")


@router.post("/order/created")
async def order_created_webhook(
    request: Request,
    background_tasks: BackgroundTasks
):
    """Handle order created webhook."""
    try:
        # Get raw payload for signature verification
        payload = await request.body()
        signature = request.headers.get("X-WC-Webhook-Signature", "")
        
        # Verify webhook signature
        if not verify_webhook_signature(payload, signature, settings.woocommerce_webhook_secret):
            logger.warning("Invalid webhook signature for order created")
            raise HTTPException(status_code=401, detail="Invalid signature")
        
        # Parse order data
        order_data = json.loads(payload.decode('utf-8'))
        
        # Cache order data for real-time access
        background_tasks.add_task(cache_order_update, order_data)
        
        # Invalidate fresh data cache to ensure users get updated info
        background_tasks.add_task(
            data_freshness_manager.handle_webhook_update,
            "order.created",
            order_data
        )
        
        logger.info(f"Order created webhook received for order {order_data.get('id')}")
        
        return JSONResponse({"status": "success", "message": "Order created webhook processed"})
        
    except json.JSONDecodeError:
        logger.error("Invalid JSON in order created webhook")
        raise HTTPException(status_code=400, detail="Invalid JSON")
    except Exception as e:
        logger.error(f"Error processing order created webhook: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/order/updated")
async def order_updated_webhook(
    request: Request,
    background_tasks: BackgroundTasks
):
    """Handle order updated webhook."""
    try:
        # Get raw payload for signature verification
        payload = await request.body()
        signature = request.headers.get("X-WC-Webhook-Signature", "")
        
        # Verify webhook signature
        if not verify_webhook_signature(payload, signature, settings.woocommerce_webhook_secret):
            logger.warning("Invalid webhook signature for order updated")
            raise HTTPException(status_code=401, detail="Invalid signature")
        
        # Parse order data
        order_data = json.loads(payload.decode('utf-8'))
        
        # Cache order update for real-time notifications
        background_tasks.add_task(cache_order_update, order_data)
        
        # Invalidate any cached order data
        order_id = str(order_data.get("id"))
        cache_key = f"wc_order:{order_id}"
        await redis_client.delete(cache_key)
        
        # Invalidate fresh data cache to ensure users get updated info
        background_tasks.add_task(
            data_freshness_manager.handle_webhook_update,
            "order.updated",
            order_data
        )
        
        logger.info(f"Order updated webhook received for order {order_id}, status: {order_data.get('status')}")
        
        return JSONResponse({"status": "success", "message": "Order updated webhook processed"})
        
    except json.JSONDecodeError:
        logger.error("Invalid JSON in order updated webhook")
        raise HTTPException(status_code=400, detail="Invalid JSON")
    except Exception as e:
        logger.error(f"Error processing order updated webhook: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/order/deleted")
async def order_deleted_webhook(
    request: Request,
    background_tasks: BackgroundTasks
):
    """Handle order deleted webhook."""
    try:
        # Get raw payload for signature verification
        payload = await request.body()
        signature = request.headers.get("X-WC-Webhook-Signature", "")
        
        # Verify webhook signature
        if not verify_webhook_signature(payload, signature, settings.woocommerce_webhook_secret):
            logger.warning("Invalid webhook signature for order deleted")
            raise HTTPException(status_code=401, detail="Invalid signature")
        
        # Parse order data
        order_data = json.loads(payload.decode('utf-8'))
        order_id = str(order_data.get("id"))
        
        # Remove from cache
        cache_keys = [
            f"wc_order:{order_id}",
            f"order_update:{order_id}"
        ]
        
        for key in cache_keys:
            await redis_client.delete(key)
        
        logger.info(f"Order deleted webhook received for order {order_id}")
        
        return JSONResponse({"status": "success", "message": "Order deleted webhook processed"})
        
    except json.JSONDecodeError:
        logger.error("Invalid JSON in order deleted webhook")
        raise HTTPException(status_code=400, detail="Invalid JSON")
    except Exception as e:
        logger.error(f"Error processing order deleted webhook: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/product/created")
async def product_created_webhook(
    request: Request,
    background_tasks: BackgroundTasks
):
    """Handle product created webhook."""
    try:
        # Get raw payload for signature verification
        payload = await request.body()
        signature = request.headers.get("X-WC-Webhook-Signature", "")
        
        # Verify webhook signature
        if not verify_webhook_signature(payload, signature, settings.woocommerce_webhook_secret):
            logger.warning("Invalid webhook signature for product created")
            raise HTTPException(status_code=401, detail="Invalid signature")
        
        # Parse product data
        product_data = json.loads(payload.decode('utf-8'))
        
        # Cache product data
        background_tasks.add_task(cache_product_update, product_data)
        
        logger.info(f"Product created webhook received for product {product_data.get('id')}")
        
        return JSONResponse({"status": "success", "message": "Product created webhook processed"})
        
    except json.JSONDecodeError:
        logger.error("Invalid JSON in product created webhook")
        raise HTTPException(status_code=400, detail="Invalid JSON")
    except Exception as e:
        logger.error(f"Error processing product created webhook: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/product/updated")
async def product_updated_webhook(
    request: Request,
    background_tasks: BackgroundTasks
):
    """Handle product updated webhook."""
    try:
        # Get raw payload for signature verification
        payload = await request.body()
        signature = request.headers.get("X-WC-Webhook-Signature", "")
        
        # Verify webhook signature
        if not verify_webhook_signature(payload, signature, settings.woocommerce_webhook_secret):
            logger.warning("Invalid webhook signature for product updated")
            raise HTTPException(status_code=401, detail="Invalid signature")
        
        # Parse product data
        product_data = json.loads(payload.decode('utf-8'))
        
        # Cache product update
        background_tasks.add_task(cache_product_update, product_data)
        
        # Invalidate cached product data
        product_id = str(product_data.get("id"))
        cache_key = f"wc_product:{product_id}"
        await redis_client.delete(cache_key)
        
        logger.info(f"Product updated webhook received for product {product_id}")
        
        return JSONResponse({"status": "success", "message": "Product updated webhook processed"})
        
    except json.JSONDecodeError:
        logger.error("Invalid JSON in product updated webhook")
        raise HTTPException(status_code=400, detail="Invalid JSON")
    except Exception as e:
        logger.error(f"Error processing product updated webhook: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/customer/created")
async def customer_created_webhook(
    request: Request,
    background_tasks: BackgroundTasks
):
    """Handle customer created webhook."""
    try:
        # Get raw payload for signature verification
        payload = await request.body()
        signature = request.headers.get("X-WC-Webhook-Signature", "")
        
        # Verify webhook signature
        if not verify_webhook_signature(payload, signature, settings.woocommerce_webhook_secret):
            logger.warning("Invalid webhook signature for customer created")
            raise HTTPException(status_code=401, detail="Invalid signature")
        
        # Parse customer data
        customer_data = json.loads(payload.decode('utf-8'))
        
        logger.info(f"Customer created webhook received for customer {customer_data.get('id')}")
        
        return JSONResponse({"status": "success", "message": "Customer created webhook processed"})
        
    except json.JSONDecodeError:
        logger.error("Invalid JSON in customer created webhook")
        raise HTTPException(status_code=400, detail="Invalid JSON")
    except Exception as e:
        logger.error(f"Error processing customer created webhook: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/health")
async def webhook_health_check():
    """Health check endpoint for webhook system."""
    return JSONResponse({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "service": "woocommerce_webhooks"
    })


# Utility functions for getting cached updates

async def get_recent_order_updates(customer_id: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
    """Get recent order updates from cache."""
    try:
        if customer_id:
            # Get orders for specific customer
            customer_cache_key = f"customer_orders:{customer_id}"
            order_ids = await redis_client.smembers(customer_cache_key)
            
            updates = []
            for order_id in order_ids:
                cache_key = f"order_update:{order_id.decode()}"
                cached_data = await redis_client.get(cache_key)
                if cached_data:
                    updates.append(json.loads(cached_data))
            
            # Sort by updated_at
            updates.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
            return updates[:limit]
        else:
            # Get all recent order updates (this would be expensive in production)
            # In a real implementation, you'd want to maintain a separate index
            return []
            
    except Exception as e:
        logger.error(f"Error getting recent order updates: {e}")
        return []


async def get_recent_product_updates(limit: int = 10) -> List[Dict[str, Any]]:
    """Get recent product updates from cache."""
    try:
        # In a real implementation, you'd maintain a sorted set of recent updates
        # For now, return empty list
        return []
        
    except Exception as e:
        logger.error(f"Error getting recent product updates: {e}")
        return []