"""Real WooCommerce API endpoints to replace mock data."""

import logging
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel

from app.services.real_woocommerce_integration import real_woocommerce_integration
from app.utils.security import sanitize_log_input

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/real-woocommerce", tags=["Real WooCommerce"])


class RefundRequest(BaseModel):
    """Request model for refund processing."""
    amount: float
    reason: str


@router.get("/order/{order_id}")
async def get_real_order(
    order_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID")
):
    """Get real order data from WooCommerce."""
    try:
        user_id = int(x_user_id) if x_user_id and x_user_id != "0" else None
        
        order_data = await real_woocommerce_integration.get_real_order_data(
            order_id=order_id,
            user_id=user_id
        )
        
        if not order_data:
            raise HTTPException(status_code=404, detail="Order not found")
        
        return order_data.model_dump()
        
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid order ID")
    except Exception as e:
        logger.error(f"Error getting real order: {sanitize_log_input(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/product/{product_id}")
async def get_real_product(product_id: str):
    """Get real product data from WooCommerce."""
    try:
        product_data = await real_woocommerce_integration.get_real_product_data(product_id)
        
        if not product_data:
            raise HTTPException(status_code=404, detail="Product not found")
        
        return product_data.model_dump()
        
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid product ID")
    except Exception as e:
        logger.error(f"Error getting real product: {sanitize_log_input(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/products/search")
async def search_real_products(
    q: str,
    limit: int = 10
):
    """Search real products from WooCommerce."""
    try:
        products = await real_woocommerce_integration.search_real_products(
            search_query=q,
            limit=limit
        )
        
        return [product.model_dump() for product in products]
        
    except Exception as e:
        logger.error(f"Error searching real products: {sanitize_log_input(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/order/{order_id}/refund")
async def process_real_refund(
    order_id: str,
    refund_request: RefundRequest,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID")
):
    """Process real refund through WooCommerce."""
    try:
        user_id = int(x_user_id) if x_user_id and x_user_id != "0" else None
        
        result = await real_woocommerce_integration.process_real_refund(
            order_id=order_id,
            amount=refund_request.amount,
            reason=refund_request.reason,
            user_id=user_id
        )
        
        return result
        
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid order ID")
    except Exception as e:
        logger.error(f"Error processing real refund: {sanitize_log_input(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")