"""Real WooCommerce integration service to replace mock data."""

import logging
from typing import Optional, List, Dict, Any
from app.services.woocommerce_client import woocommerce_client
from app.models import OrderData, ProductData, CustomerContext
from app.utils.security import sanitize_log_input

logger = logging.getLogger(__name__)


class RealWooCommerceIntegration:
    """Service to integrate with real WooCommerce data."""
    
    async def get_real_order_data(self, order_id: str, user_id: Optional[int] = None) -> Optional[OrderData]:
        """Get real order data from WooCommerce API."""
        try:
            # Convert order_id to int for WooCommerce API
            wc_order_id = int(order_id)
            
            # Fetch from WooCommerce
            wc_order = await woocommerce_client.get_order(wc_order_id, user_id)
            
            if not wc_order:
                return None
            
            # Convert to our OrderData model
            from app.agents.order_status_agent import order_status_agent
            return order_status_agent._convert_wc_order_to_order_data(wc_order)
            
        except ValueError:
            logger.warning(f"Invalid order ID format: {sanitize_log_input(order_id)}")
            return None
        except Exception as e:
            logger.error(f"Error fetching real order data: {sanitize_log_input(e)}")
            return None
    
    async def get_real_product_data(self, product_id: str) -> Optional[ProductData]:
        """Get real product data from WooCommerce API."""
        try:
            wc_product_id = int(product_id)
            wc_product = await woocommerce_client.get_product(wc_product_id)
            
            if not wc_product:
                return None
            
            # Convert to ProductData model
            return ProductData(
                id=str(wc_product.id),
                name=wc_product.name,
                description=wc_product.description,
                price=float(wc_product.price),
                compare_at_price=float(wc_product.regular_price) if wc_product.regular_price else None,
                sku=wc_product.sku,
                inventory=wc_product.stock_quantity or 0,
                images=[img.src for img in wc_product.images] if wc_product.images else [],
                variants=[],
                categories=[cat.name for cat in wc_product.categories] if wc_product.categories else [],
                tags=[tag.name for tag in wc_product.tags] if wc_product.tags else [],
                in_stock=wc_product.stock_status == "instock",
                created_at=wc_product.date_created,
                updated_at=wc_product.date_modified
            )
            
        except ValueError:
            logger.warning(f"Invalid product ID format: {sanitize_log_input(product_id)}")
            return None
        except Exception as e:
            logger.error(f"Error fetching real product data: {sanitize_log_input(e)}")
            return None
    
    async def search_real_products(self, search_query: str, limit: int = 10) -> List[ProductData]:
        """Search real products from WooCommerce API."""
        try:
            wc_products = await woocommerce_client.search_products(
                search=search_query,
                limit=limit
            )
            
            products = []
            for wc_product in wc_products:
                product_data = ProductData(
                    id=str(wc_product.id),
                    name=wc_product.name,
                    description=wc_product.short_description or wc_product.description,
                    price=float(wc_product.price),
                    compare_at_price=float(wc_product.regular_price) if wc_product.regular_price else None,
                    sku=wc_product.sku,
                    inventory=wc_product.stock_quantity or 0,
                    images=[img.src for img in wc_product.images] if wc_product.images else [],
                    variants=[],
                    categories=[cat.name for cat in wc_product.categories] if wc_product.categories else [],
                    tags=[tag.name for tag in wc_product.tags] if wc_product.tags else [],
                    in_stock=wc_product.stock_status == "instock",
                    created_at=wc_product.date_created,
                    updated_at=wc_product.date_modified
                )
                products.append(product_data)
            
            return products
            
        except Exception as e:
            logger.error(f"Error searching real products: {sanitize_log_input(e)}")
            return []
    
    async def process_real_refund(self, order_id: str, amount: float, reason: str, user_id: Optional[int] = None) -> Dict[str, Any]:
        """Process real refund through WooCommerce API."""
        try:
            wc_order_id = int(order_id)
            
            result = await woocommerce_client.create_refund(
                order_id=wc_order_id,
                amount=amount,
                reason=reason,
                authenticated_user_id=user_id
            )
            
            return result
            
        except ValueError:
            return {"success": False, "error": "Invalid order ID format"}
        except Exception as e:
            logger.error(f"Error processing real refund: {sanitize_log_input(e)}")
            return {"success": False, "error": "Refund processing failed"}


# Global instance
real_woocommerce_integration = RealWooCommerceIntegration()