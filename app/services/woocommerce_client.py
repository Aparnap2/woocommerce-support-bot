"""
WooCommerce REST API client with Consumer Key/Secret authentication.
Handles all WooCommerce data operations with proper error handling and rate limiting.
"""

import logging
import asyncio
import hashlib
import hmac
import base64
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
import httpx
from urllib.parse import urlencode
import json

from app.utils.security import sanitize_log_input

from app.config import settings
from app.models.woocommerce_models import (
    WooCommerceOrder, WooCommerceProduct, WooCommerceCustomer, WooCommerceCoupon,
    WooCommerceOrderResponse, WooCommerceProductResponse, WooCommerceCustomerResponse,
    WooCommerceAPIResponse
)
from app.services.wordpress_oauth import wordpress_oauth_service, WordPressAuthToken
from app.utils.security import sanitize_log_input, generate_csrf_token, validate_csrf_token

logger = logging.getLogger(__name__)


class WooCommerceRateLimiter:
    """Rate limiter for WooCommerce API calls."""
    
    def __init__(self, max_requests: int = 100, time_window: int = 60):
        self.max_requests = max_requests
        self.time_window = time_window
        self.requests = []
        self._lock = asyncio.Lock()
    
    async def acquire(self):
        """Acquire rate limit permission."""
        async with self._lock:
            now = datetime.now()
            # Remove old requests outside time window
            self.requests = [req_time for req_time in self.requests 
                           if (now - req_time).seconds < self.time_window]
            
            if len(self.requests) >= self.max_requests:
                # Calculate wait time
                oldest_request = min(self.requests)
                wait_time = self.time_window - (now - oldest_request).seconds
                if wait_time > 0:
                    logger.warning(f"Rate limit reached, waiting {wait_time} seconds")
                    await asyncio.sleep(wait_time)
            
            self.requests.append(now)


class WooCommerceAPIError(Exception):
    """WooCommerce API error."""
    def __init__(self, message: str, status_code: int = None, error_code: str = None):
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        super().__init__(self.message)


class WooCommerceClient:
    """WooCommerce REST API client with authentication and error handling."""
    
    def __init__(self):
        self.base_url = settings.woocommerce_url
        self.consumer_key = settings.woocommerce_consumer_key
        self.consumer_secret = settings.woocommerce_consumer_secret
        self.api_version = "wc/v3"
        self.rate_limiter = WooCommerceRateLimiter()
        self.max_retries = 3
        self.retry_delay = 1.0
    
    def _generate_oauth_signature(self, method: str, url: str, params: Dict[str, Any]) -> str:
        """Generate OAuth 1.0a signature for WooCommerce API."""
        # Sort parameters
        sorted_params = sorted(params.items())
        param_string = urlencode(sorted_params)
        
        # Create signature base string
        base_string = f"{method.upper()}&{self._percent_encode(url)}&{self._percent_encode(param_string)}"
        
        # Create signing key
        signing_key = f"{self._percent_encode(self.consumer_secret)}&"
        
        # Generate signature
        signature = hmac.new(
            signing_key.encode(),
            base_string.encode(),
            hashlib.sha1
        ).digest()
        
        return base64.b64encode(signature).decode()
    
    def _percent_encode(self, string: str) -> str:
        """Percent encode string for OAuth."""
        return str(string).replace('+', '%20').replace('*', '%2A').replace('%7E', '~')
    
    def _build_auth_params(self, method: str, url: str) -> Dict[str, str]:
        """Build OAuth authentication parameters."""
        import time
        import secrets
        
        params = {
            'oauth_consumer_key': self.consumer_key,
            'oauth_nonce': secrets.token_hex(16),
            'oauth_signature_method': 'HMAC-SHA1',
            'oauth_timestamp': str(int(time.time())),
            'oauth_version': '1.0'
        }
        
        # Generate signature
        params['oauth_signature'] = self._generate_oauth_signature(method, url, params)
        
        return params
    
    async def _make_request(
        self, 
        method: str, 
        endpoint: str, 
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        authenticated_user_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Make authenticated request to WooCommerce API.
        
        Args:
            method: HTTP method
            endpoint: API endpoint
            params: Query parameters
            data: Request body data
            authenticated_user_id: WordPress user ID for additional validation
            
        Returns:
            API response data
        """
        await self.rate_limiter.acquire()
        
        url = f"{self.base_url}/wp-json/{self.api_version}/{endpoint}"
        
        # Build authentication parameters
        auth_params = self._build_auth_params(method, url)
        
        # Merge with query parameters
        if params:
            auth_params.update(params)
        
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "SupportBot-Pro/1.0"
        }
        
        # Add WordPress user context if authenticated
        if authenticated_user_id:
            token = await wordpress_oauth_service.get_user_token(authenticated_user_id)
            if token:
                headers["X-WP-User-ID"] = str(authenticated_user_id)
                headers["X-WP-Token"] = token.access_token
        
        last_error = None
        for attempt in range(self.max_retries):
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    if method.upper() == "GET":
                        response = await client.get(url, params=auth_params, headers=headers)
                    elif method.upper() == "POST":
                        response = await client.post(url, params=auth_params, json=data, headers=headers)
                    elif method.upper() == "PUT":
                        response = await client.put(url, params=auth_params, json=data, headers=headers)
                    elif method.upper() == "DELETE":
                        response = await client.delete(url, params=auth_params, headers=headers)
                    else:
                        raise ValueError(f"Unsupported HTTP method: {method}")
                    
                    # Handle response
                    if response.status_code == 200 or response.status_code == 201:
                        return response.json()
                    elif response.status_code == 429:  # Rate limited
                        wait_time = self.retry_delay * (2 ** attempt)
                        logger.warning(f"Rate limited, waiting {wait_time}s (attempt {attempt + 1})")
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        error_data = response.json() if response.content else {}
                        raise WooCommerceAPIError(
                            message=error_data.get("message", f"HTTP {response.status_code}"),
                            status_code=response.status_code,
                            error_code=error_data.get("code")
                        )
                        
            except httpx.RequestError as e:
                last_error = e
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (2 ** attempt)
                    logger.warning(f"Request failed, retrying in {wait_time}s (attempt {attempt + 1})")
                    await asyncio.sleep(wait_time)
                    continue
                else:
                    raise WooCommerceAPIError(f"Request failed after {self.max_retries} attempts: {e}")
        
        raise WooCommerceAPIError(f"All retry attempts failed: {last_error}")
    
    # Order operations
    
    async def get_order(self, order_id: int, authenticated_user_id: Optional[int] = None) -> Optional[WooCommerceOrder]:
        """
        Get order by ID with user authentication.
        
        Args:
            order_id: WooCommerce order ID
            authenticated_user_id: WordPress user ID for access validation
            
        Returns:
            WooCommerceOrder if found and accessible, None otherwise
        """
        try:
            # Validate user access if authenticated
            if authenticated_user_id:
                has_access = await self._validate_order_access(order_id, authenticated_user_id)
                if not has_access:
                    logger.warning(f"User {authenticated_user_id} denied access to order {order_id}")
                    return None
            
            response_data = await self._make_request(
                "GET", 
                f"orders/{order_id}",
                authenticated_user_id=authenticated_user_id
            )
            
            return WooCommerceOrder(**response_data)
            
        except WooCommerceAPIError as e:
            if e.status_code == 404:
                logger.info(f"Order {order_id} not found")
                return None
            logger.error(f"Error fetching order {order_id}: {sanitize_log_input(e)}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error fetching order {order_id}: {sanitize_log_input(e)}")
            return None
    
    async def get_customer_orders(
        self, 
        customer_id: int, 
        authenticated_user_id: Optional[int] = None,
        status: Optional[str] = None,
        limit: int = 10
    ) -> List[WooCommerceOrder]:
        """
        Get orders for a specific customer.
        
        Args:
            customer_id: WooCommerce customer ID
            authenticated_user_id: WordPress user ID for access validation
            status: Order status filter
            limit: Maximum number of orders to return
            
        Returns:
            List of WooCommerceOrder objects
        """
        try:
            # Validate user access
            if authenticated_user_id:
                has_access = await self._validate_customer_access(customer_id, authenticated_user_id)
                if not has_access:
                    logger.warning(f"User {authenticated_user_id} denied access to customer {customer_id} orders")
                    return []
            
            params = {
                "customer": customer_id,
                "per_page": limit,
                "orderby": "date",
                "order": "desc"
            }
            
            if status:
                params["status"] = status
            
            response_data = await self._make_request(
                "GET", 
                "orders",
                params=params,
                authenticated_user_id=authenticated_user_id
            )
            
            return [WooCommerceOrder(**order_data) for order_data in response_data]
            
        except Exception as e:
            logger.error(f"Error fetching customer {customer_id} orders: {sanitize_log_input(e)}")
            return []
    
    async def update_order_status(
        self, 
        order_id: int, 
        status: str,
        authenticated_user_id: Optional[int] = None
    ) -> Optional[WooCommerceOrder]:
        """
        Update order status.
        
        Args:
            order_id: WooCommerce order ID
            status: New order status
            authenticated_user_id: WordPress user ID for access validation
            
        Returns:
            Updated WooCommerceOrder if successful, None otherwise
        """
        try:
            # Validate admin access for status updates
            if authenticated_user_id:
                has_admin_access = await self._validate_admin_access(authenticated_user_id)
                if not has_admin_access:
                    logger.warning(f"User {authenticated_user_id} denied admin access for order status update")
                    return None
            
            data = {"status": status}
            
            response_data = await self._make_request(
                "PUT", 
                f"orders/{order_id}",
                data=data,
                authenticated_user_id=authenticated_user_id
            )
            
            return WooCommerceOrder(**response_data)
            
        except Exception as e:
            logger.error(f"Error updating order {order_id} status: {sanitize_log_input(e)}")
            return None
    
    # Product operations
    
    async def get_product(self, product_id: int) -> Optional[WooCommerceProduct]:
        """Get product by ID."""
        try:
            response_data = await self._make_request("GET", f"products/{product_id}")
            return WooCommerceProduct(**response_data)
            
        except WooCommerceAPIError as e:
            if e.status_code == 404:
                logger.info(f"Product {product_id} not found")
                return None
            logger.error(f"Error fetching product {product_id}: {sanitize_log_input(e)}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error fetching product {product_id}: {sanitize_log_input(e)}")
            return None
    
    async def search_products(
        self, 
        search: Optional[str] = None,
        category: Optional[int] = None,
        status: str = "publish",
        limit: int = 10
    ) -> List[WooCommerceProduct]:
        """Search products with filters."""
        try:
            params = {
                "per_page": limit,
                "status": status,
                "orderby": "popularity",
                "order": "desc"
            }
            
            if search:
                params["search"] = search
            
            if category:
                params["category"] = category
            
            response_data = await self._make_request("GET", "products", params=params)
            return [WooCommerceProduct(**product_data) for product_data in response_data]
            
        except Exception as e:
            logger.error(f"Error searching products: {sanitize_log_input(e)}")
            return []
    
    # Customer operations
    
    async def get_customer(self, customer_id: int, authenticated_user_id: Optional[int] = None) -> Optional[WooCommerceCustomer]:
        """Get customer by ID with access validation."""
        try:
            # Validate user access
            if authenticated_user_id:
                has_access = await self._validate_customer_access(customer_id, authenticated_user_id)
                if not has_access:
                    logger.warning(f"User {authenticated_user_id} denied access to customer {customer_id}")
                    return None
            
            response_data = await self._make_request(
                "GET", 
                f"customers/{customer_id}",
                authenticated_user_id=authenticated_user_id
            )
            
            return WooCommerceCustomer(**response_data)
            
        except WooCommerceAPIError as e:
            if e.status_code == 404:
                logger.info(f"Customer {customer_id} not found")
                return None
            logger.error(f"Error fetching customer {customer_id}: {sanitize_log_input(e)}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error fetching customer {customer_id}: {sanitize_log_input(e)}")
            return None
    
    # Refund operations
    
    async def create_refund(
        self, 
        order_id: int, 
        amount: Optional[float] = None,
        reason: str = "",
        authenticated_user_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """Create refund for order."""
        try:
            # Validate admin access for refunds
            if authenticated_user_id:
                has_admin_access = await self._validate_admin_access(authenticated_user_id)
                if not has_admin_access:
                    logger.warning(f"User {authenticated_user_id} denied admin access for refund creation")
                    return {"success": False, "error": "Insufficient permissions"}
            
            data = {
                "reason": reason,
                "api_refund": True
            }
            
            if amount:
                data["amount"] = str(amount)
            
            response_data = await self._make_request(
                "POST", 
                f"orders/{order_id}/refunds",
                data=data,
                authenticated_user_id=authenticated_user_id
            )
            
            return {"success": True, "refund": response_data}
            
        except Exception as e:
            logger.error(f"Error creating refund for order {order_id}: {sanitize_log_input(e)}")
            return {"success": False, "error": str(e)}
    
    # Access validation methods
    
    async def _validate_order_access(self, order_id: int, user_id: int) -> bool:
        """Validate if user has access to specific order."""
        try:
            # Get user's WordPress token
            token = await wordpress_oauth_service.get_user_token(user_id)
            if not token:
                return False
            
            # Check if user has admin capabilities or owns the order
            user = await wordpress_oauth_service.get_authenticated_user(user_id)
            if not user:
                return False
            
            # Admin users have access to all orders
            if "administrator" in user.roles or "shop_manager" in user.roles:
                return True
            
            # Regular users can only access their own orders
            order = await self.get_order(order_id)
            if order and order.customer_id > 0:
                # Check if WordPress user is linked to WooCommerce customer
                customer = await self.get_customer(order.customer_id)
                return customer and customer.email == user.email
            
            return False
            
        except Exception as e:
            logger.error(f"Error validating order access: {sanitize_log_input(e)}")
            return False
    
    async def _validate_customer_access(self, customer_id: int, user_id: int) -> bool:
        """Validate if user has access to specific customer data."""
        try:
            user = await wordpress_oauth_service.get_authenticated_user(user_id)
            if not user:
                return False
            
            # Admin users have access to all customer data
            if "administrator" in user.roles or "shop_manager" in user.roles:
                return True
            
            # Regular users can only access their own customer data
            customer = await self.get_customer(customer_id)
            return customer and customer.email == user.email
            
        except Exception as e:
            logger.error(f"Error validating customer access: {sanitize_log_input(e)}")
            return False
    
    async def _validate_admin_access(self, user_id: int) -> bool:
        """Validate if user has admin access."""
        try:
            user = await wordpress_oauth_service.get_authenticated_user(user_id)
            if not user:
                return False
            
            return "administrator" in user.roles or "shop_manager" in user.roles
            
        except Exception as e:
            logger.error(f"Error validating admin access: {sanitize_log_input(e)}")
            return False
    
    async def health_check(self) -> bool:
        """Check WooCommerce API health."""
        try:
            await self._make_request("GET", "system_status")
            return True
        except Exception as e:
            logger.error(f"WooCommerce API health check failed: {sanitize_log_input(e)}")
            return False


# Global WooCommerce client instance
woocommerce_client = WooCommerceClient()