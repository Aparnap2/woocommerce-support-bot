"""
WordPress OAuth 2.0 client authentication for generative UI login/register.
Handles secure authentication flow that triggers when users request personal data.
"""

import logging
import secrets
import hashlib
import base64
import json
from typing import Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
import httpx
import jwt
from pydantic import BaseModel

from app.config import settings
from app.redis_client import redis_client

logger = logging.getLogger(__name__)


class WordPressOAuthConfig(BaseModel):
    """WordPress OAuth 2.0 configuration."""
    client_id: str
    client_secret: str
    wordpress_url: str
    redirect_uri: str
    scope: str = "read write"


class WordPressUser(BaseModel):
    """WordPress user model."""
    id: int
    username: str
    email: str
    first_name: str = ""
    last_name: str = ""
    display_name: str = ""
    avatar_url: str = ""
    roles: list[str] = []
    capabilities: Dict[str, bool] = {}
    woocommerce_customer_id: Optional[int] = None


class WordPressAuthToken(BaseModel):
    """WordPress authentication token."""
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int
    expires_at: datetime
    scope: str
    user_id: int


class AuthenticationRequired(Exception):
    """Exception raised when authentication is required."""
    def __init__(self, auth_url: str, message: str = "Authentication required"):
        self.auth_url = auth_url
        self.message = message
        super().__init__(self.message)


class WordPressOAuthService:
    """WordPress OAuth 2.0 service for client authentication in generative UI."""
    
    def __init__(self):
        self.config = WordPressOAuthConfig(
            client_id=settings.wordpress_client_id,
            client_secret=settings.wordpress_client_secret,
            wordpress_url=settings.woocommerce_url,  # Use WooCommerce URL as WordPress URL
            redirect_uri=settings.wordpress_redirect_uri
        )
        self.token_cache_ttl = 3600  # 1 hour
        self.state_cache_ttl = 600   # 10 minutes
    
    def generate_auth_url(self, conversation_id: str, requested_data_type: str = "orders") -> str:
        """
        Generate WordPress OAuth 2.0 authorization URL for generative UI.
        
        Args:
            conversation_id: Current conversation ID for state tracking
            requested_data_type: Type of data user requested (orders, payments, profile, etc.)
            
        Returns:
            Authorization URL for user authentication
        """
        try:
            # Generate secure state parameter
            state = self._generate_state(conversation_id, requested_data_type)
            
            # Generate PKCE code challenge
            code_verifier = self._generate_code_verifier()
            code_challenge = self._generate_code_challenge(code_verifier)
            
            # Store PKCE verifier and state in Redis
            self._store_oauth_state(state, {
                "conversation_id": conversation_id,
                "requested_data_type": requested_data_type,
                "code_verifier": code_verifier,
                "timestamp": datetime.now().isoformat()
            })
            
            # Build authorization URL
            auth_params = {
                "response_type": "code",
                "client_id": self.config.client_id,
                "redirect_uri": self.config.redirect_uri,
                "scope": self.config.scope,
                "state": state,
                "code_challenge": code_challenge,
                "code_challenge_method": "S256"
            }
            
            auth_url = f"{self.config.wordpress_url}/wp-json/oauth/v2/authorize"
            query_string = "&".join([f"{k}={v}" for k, v in auth_params.items()])
            
            logger.info(f"Generated OAuth URL for conversation {conversation_id}")
            return f"{auth_url}?{query_string}"
            
        except Exception as e:
            logger.error(f"Error generating auth URL: {e}")
            raise
    
    async def handle_oauth_callback(self, code: str, state: str) -> Tuple[WordPressAuthToken, WordPressUser]:
        """
        Handle OAuth 2.0 callback and exchange code for tokens.
        
        Args:
            code: Authorization code from WordPress
            state: State parameter for validation
            
        Returns:
            Tuple of (auth_token, user_info)
        """
        try:
            # Validate and retrieve state
            state_data = await self._get_oauth_state(state)
            if not state_data:
                raise ValueError("Invalid or expired state parameter")
            
            # Exchange code for tokens
            token_data = await self._exchange_code_for_tokens(
                code, 
                state_data["code_verifier"]
            )
            
            # Get user information
            user_info = await self._get_user_info(token_data["access_token"])
            
            # Create auth token model
            auth_token = WordPressAuthToken(
                access_token=token_data["access_token"],
                refresh_token=token_data["refresh_token"],
                expires_in=token_data["expires_in"],
                expires_at=datetime.now() + timedelta(seconds=token_data["expires_in"]),
                scope=token_data.get("scope", self.config.scope),
                user_id=user_info.id
            )
            
            # Store token in Redis with user association
            await self._store_user_token(user_info.id, auth_token)
            
            # Clean up state
            await self._cleanup_oauth_state(state)
            
            logger.info(f"OAuth authentication successful for user {user_info.id}")
            return auth_token, user_info
            
        except Exception as e:
            logger.error(f"Error handling OAuth callback: {e}")
            raise
    
    async def get_user_token(self, user_id: int) -> Optional[WordPressAuthToken]:
        """
        Get stored user token from Redis.
        
        Args:
            user_id: WordPress user ID
            
        Returns:
            WordPressAuthToken if valid, None otherwise
        """
        try:
            token_data = await redis_client.get(f"wp_token:{user_id}")
            if not token_data:
                return None
            
            token = WordPressAuthToken.parse_raw(token_data)
            
            # Check if token is expired
            if datetime.now() >= token.expires_at:
                # Try to refresh token
                refreshed_token = await self._refresh_token(token.refresh_token)
                if refreshed_token:
                    await self._store_user_token(user_id, refreshed_token)
                    return refreshed_token
                else:
                    # Remove expired token
                    await redis_client.delete(f"wp_token:{user_id}")
                    return None
            
            return token
            
        except Exception as e:
            logger.error(f"Error getting user token: {e}")
            return None
    
    async def validate_token_for_data_access(self, user_id: int, data_type: str) -> bool:
        """
        Validate if user has valid token for accessing specific data type.
        
        Args:
            user_id: WordPress user ID
            data_type: Type of data being accessed (orders, payments, profile)
            
        Returns:
            True if access is allowed, False otherwise
        """
        try:
            token = await self.get_user_token(user_id)
            if not token:
                return False
            
            # Check token scope for data type
            required_scopes = {
                "orders": ["read", "wc_orders"],
                "payments": ["read", "wc_orders", "wc_payments"],
                "profile": ["read", "profile"],
                "products": ["read", "wc_products"]
            }
            
            user_scopes = token.scope.split()
            required = required_scopes.get(data_type, ["read"])
            
            return any(scope in user_scopes for scope in required)
            
        except Exception as e:
            logger.error(f"Error validating token for data access: {e}")
            return False
    
    async def get_authenticated_user(self, user_id: int) -> Optional[WordPressUser]:
        """
        Get authenticated user information.
        
        Args:
            user_id: WordPress user ID
            
        Returns:
            WordPressUser if authenticated, None otherwise
        """
        try:
            token = await self.get_user_token(user_id)
            if not token:
                return None
            
            user_info = await self._get_user_info(token.access_token)
            return user_info
            
        except Exception as e:
            logger.error(f"Error getting authenticated user: {e}")
            return None
    
    def check_authentication_required(self, message: str) -> Optional[str]:
        """
        Check if message requires authentication and return data type.
        
        Args:
            message: User message to analyze
            
        Returns:
            Data type if authentication required, None otherwise
        """
        message_lower = message.lower()
        
        # Personal data keywords that require authentication
        auth_triggers = {
            "orders": ["my order", "order status", "order history", "my orders", "order #"],
            "payments": ["payment", "billing", "invoice", "receipt", "my payments"],
            "profile": ["my profile", "my account", "personal info", "my details"],
            "refunds": ["refund", "return", "my refunds"],
            "addresses": ["my address", "shipping address", "billing address"]
        }
        
        for data_type, keywords in auth_triggers.items():
            if any(keyword in message_lower for keyword in keywords):
                return data_type
        
        return None
    
    async def logout_user(self, user_id: int) -> bool:
        """
        Logout user by removing stored tokens.
        
        Args:
            user_id: WordPress user ID
            
        Returns:
            True if successful, False otherwise
        """
        try:
            await redis_client.delete(f"wp_token:{user_id}")
            logger.info(f"User {user_id} logged out successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error logging out user: {e}")
            return False
    
    # Private helper methods
    
    def _generate_state(self, conversation_id: str, data_type: str) -> str:
        """Generate secure state parameter."""
        random_bytes = secrets.token_bytes(32)
        state_data = f"{conversation_id}:{data_type}:{datetime.now().isoformat()}"
        state_hash = hashlib.sha256(f"{state_data}:{random_bytes.hex()}".encode()).hexdigest()
        return base64.urlsafe_b64encode(state_hash.encode()).decode().rstrip('=')
    
    def _generate_code_verifier(self) -> str:
        """Generate PKCE code verifier."""
        return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip('=')
    
    def _generate_code_challenge(self, verifier: str) -> str:
        """Generate PKCE code challenge."""
        digest = hashlib.sha256(verifier.encode()).digest()
        return base64.urlsafe_b64encode(digest).decode().rstrip('=')
    
    async def _store_oauth_state(self, state: str, data: Dict[str, Any]) -> None:
        """Store OAuth state in Redis."""
        await redis_client.setex(
            f"oauth_state:{state}",
            self.state_cache_ttl,
            json.dumps(data)
        )
    
    async def _get_oauth_state(self, state: str) -> Optional[Dict[str, Any]]:
        """Get OAuth state from Redis."""
        import json
        data = await redis_client.get(f"oauth_state:{state}")
        return json.loads(data) if data else None
    
    async def _cleanup_oauth_state(self, state: str) -> None:
        """Clean up OAuth state from Redis."""
        await redis_client.delete(f"oauth_state:{state}")
    
    async def _exchange_code_for_tokens(self, code: str, code_verifier: str) -> Dict[str, Any]:
        """Exchange authorization code for access tokens."""
        token_url = f"{self.config.wordpress_url}/wp-json/oauth/v2/token"
        
        data = {
            "grant_type": "authorization_code",
            "client_id": self.config.client_id,
            "client_secret": self.config.client_secret,
            "code": code,
            "redirect_uri": self.config.redirect_uri,
            "code_verifier": code_verifier
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(token_url, data=data)
            response.raise_for_status()
            return response.json()
    
    async def _refresh_token(self, refresh_token: str) -> Optional[WordPressAuthToken]:
        """Refresh access token using refresh token."""
        try:
            token_url = f"{self.config.wordpress_url}/wp-json/oauth/v2/token"
            
            data = {
                "grant_type": "refresh_token",
                "client_id": self.config.client_id,
                "client_secret": self.config.client_secret,
                "refresh_token": refresh_token
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(token_url, data=data)
                response.raise_for_status()
                token_data = response.json()
            
            return WordPressAuthToken(
                access_token=token_data["access_token"],
                refresh_token=token_data.get("refresh_token", refresh_token),
                expires_in=token_data["expires_in"],
                expires_at=datetime.now() + timedelta(seconds=token_data["expires_in"]),
                scope=token_data.get("scope", self.config.scope),
                user_id=0  # Will be updated when stored
            )
            
        except Exception as e:
            logger.error(f"Error refreshing token: {e}")
            return None
    
    async def _get_user_info(self, access_token: str) -> WordPressUser:
        """Get user information using access token."""
        user_url = f"{self.config.wordpress_url}/wp-json/wp/v2/users/me"
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.get(user_url, headers=headers)
            response.raise_for_status()
            user_data = response.json()
        
        return WordPressUser(
            id=user_data["id"],
            username=user_data["username"],
            email=user_data["email"],
            first_name=user_data.get("first_name", ""),
            last_name=user_data.get("last_name", ""),
            display_name=user_data.get("name", ""),
            avatar_url=user_data.get("avatar_urls", {}).get("96", ""),
            roles=user_data.get("roles", []),
            capabilities=user_data.get("capabilities", {})
        )
    
    async def _store_user_token(self, user_id: int, token: WordPressAuthToken) -> None:
        """Store user token in Redis."""
        token.user_id = user_id
        await redis_client.setex(
            f"wp_token:{user_id}",
            self.token_cache_ttl,
            token.json()
        )


# Global WordPress OAuth service instance
wordpress_oauth_service = WordPressOAuthService()