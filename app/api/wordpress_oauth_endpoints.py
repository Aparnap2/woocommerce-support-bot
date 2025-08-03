"""
WordPress OAuth 2.0 authentication endpoints for generative UI integration.
Handles complete OAuth flow with PKCE and user context management.
"""

import logging
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Query, Request, Depends
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from app.services.wordpress_oauth import (
    wordpress_oauth_service,
    WordPressUser,
    WordPressAuthToken,
    AuthenticationRequired
)
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth/wordpress", tags=["WordPress OAuth"])


class AuthUrlRequest(BaseModel):
    """Request model for generating authentication URL."""
    conversation_id: str
    requested_data_type: str = "orders"
    return_url: Optional[str] = None


class AuthUrlResponse(BaseModel):
    """Response model for authentication URL."""
    auth_url: str
    conversation_id: str
    requested_data_type: str
    expires_in: int = 600  # 10 minutes


class AuthCallbackResponse(BaseModel):
    """Response model for OAuth callback."""
    success: bool
    user: Optional[WordPressUser] = None
    token_expires_at: Optional[str] = None
    conversation_id: Optional[str] = None
    requested_data_type: Optional[str] = None
    redirect_url: Optional[str] = None


class UserContextResponse(BaseModel):
    """Response model for user context."""
    authenticated: bool
    user: Optional[WordPressUser] = None
    permissions: Dict[str, bool] = {}
    conversation_id: Optional[str] = None


class AuthStatusRequest(BaseModel):
    """Request model for checking authentication status."""
    user_id: int
    data_type: str = "orders"


@router.post("/auth-url", response_model=AuthUrlResponse)
async def generate_auth_url(request: AuthUrlRequest):
    """
    Generate WordPress OAuth 2.0 authentication URL for generative UI.
    
    This endpoint is called when the AI agent detects that user authentication
    is required to access personal data like orders, payments, or profile info.
    """
    try:
        auth_url = wordpress_oauth_service.generate_auth_url(
            conversation_id=request.conversation_id,
            requested_data_type=request.requested_data_type
        )
        
        logger.info(f"Generated auth URL for conversation {request.conversation_id}")
        
        return AuthUrlResponse(
            auth_url=auth_url,
            conversation_id=request.conversation_id,
            requested_data_type=request.requested_data_type
        )
        
    except Exception as e:
        logger.error(f"Error generating auth URL: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate authentication URL: {str(e)}"
        )


@router.get("/callback")
async def oauth_callback(
    code: str = Query(..., description="Authorization code from WordPress"),
    state: str = Query(..., description="State parameter for validation"),
    error: Optional[str] = Query(None, description="OAuth error if any")
):
    """
    Handle WordPress OAuth 2.0 callback and complete authentication flow.
    
    This endpoint receives the authorization code from WordPress and exchanges
    it for access tokens, then redirects back to the chat interface.
    """
    try:
        if error:
            logger.error(f"OAuth error received: {error}")
            # Redirect to frontend with error
            return RedirectResponse(
                url=f"{settings.http_referer}/chat?auth_error={error}",
                status_code=302
            )
        
        # Handle OAuth callback and get tokens + user info
        auth_token, user_info = await wordpress_oauth_service.handle_oauth_callback(
            code=code,
            state=state
        )
        
        logger.info(f"OAuth authentication successful for user {user_info.id}")
        
        # Redirect back to chat interface with success
        redirect_url = f"{settings.http_referer}/chat?auth_success=true&user_id={user_info.id}"
        
        return RedirectResponse(url=redirect_url, status_code=302)
        
    except ValueError as e:
        logger.error(f"OAuth callback validation error: {e}")
        return RedirectResponse(
            url=f"{settings.http_referer}/chat?auth_error=invalid_state",
            status_code=302
        )
    except Exception as e:
        logger.error(f"OAuth callback error: {e}")
        return RedirectResponse(
            url=f"{settings.http_referer}/chat?auth_error=callback_failed",
            status_code=302
        )


@router.get("/user/{user_id}", response_model=UserContextResponse)
async def get_user_context(user_id: int, conversation_id: Optional[str] = None):
    """
    Get authenticated user context for agent interactions.
    
    This endpoint provides user information and permissions that agents
    can use to personalize responses and access appropriate data.
    """
    try:
        # Check if user has valid authentication
        user_info = await wordpress_oauth_service.get_authenticated_user(user_id)
        
        if not user_info:
            return UserContextResponse(
                authenticated=False,
                conversation_id=conversation_id
            )
        
        # Get user permissions for different data types
        permissions = {
            "orders": await wordpress_oauth_service.validate_token_for_data_access(user_id, "orders"),
            "payments": await wordpress_oauth_service.validate_token_for_data_access(user_id, "payments"),
            "profile": await wordpress_oauth_service.validate_token_for_data_access(user_id, "profile"),
            "refunds": await wordpress_oauth_service.validate_token_for_data_access(user_id, "refunds"),
            "addresses": await wordpress_oauth_service.validate_token_for_data_access(user_id, "addresses")
        }
        
        return UserContextResponse(
            authenticated=True,
            user=user_info,
            permissions=permissions,
            conversation_id=conversation_id
        )
        
    except Exception as e:
        logger.error(f"Error getting user context: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get user context: {str(e)}"
        )


@router.post("/check-auth", response_model=Dict[str, Any])
async def check_authentication_status(request: AuthStatusRequest):
    """
    Check if user authentication is valid for specific data access.
    
    This endpoint is used by agents to verify if they can access
    user data without triggering a new authentication flow.
    """
    try:
        is_valid = await wordpress_oauth_service.validate_token_for_data_access(
            user_id=request.user_id,
            data_type=request.data_type
        )
        
        user_info = None
        if is_valid:
            user_info = await wordpress_oauth_service.get_authenticated_user(request.user_id)
        
        return {
            "authenticated": is_valid,
            "user": user_info.model_dump() if user_info else None,
            "data_type": request.data_type,
            "requires_reauth": not is_valid
        }
        
    except Exception as e:
        logger.error(f"Error checking auth status: {e}")
        return {
            "authenticated": False,
            "user": None,
            "data_type": request.data_type,
            "requires_reauth": True,
            "error": str(e)
        }


@router.post("/logout/{user_id}")
async def logout_user(user_id: int):
    """
    Logout user by removing stored authentication tokens.
    
    This endpoint clears user authentication and requires them
    to re-authenticate for future data access.
    """
    try:
        success = await wordpress_oauth_service.logout_user(user_id)
        
        if success:
            return {"success": True, "message": "User logged out successfully"}
        else:
            raise HTTPException(status_code=500, detail="Failed to logout user")
            
    except Exception as e:
        logger.error(f"Error logging out user: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to logout user: {str(e)}"
        )


@router.get("/auth-required/{conversation_id}")
async def check_auth_required(
    conversation_id: str,
    message: str = Query(..., description="User message to analyze")
):
    """
    Check if user message requires authentication and return data type.
    
    This endpoint analyzes user messages to determine if authentication
    is needed before the agent can provide a response.
    """
    try:
        data_type = wordpress_oauth_service.check_authentication_required(message)
        
        return {
            "auth_required": data_type is not None,
            "data_type": data_type,
            "conversation_id": conversation_id,
            "message_analyzed": message
        }
        
    except Exception as e:
        logger.error(f"Error checking auth requirement: {e}")
        return {
            "auth_required": False,
            "data_type": None,
            "conversation_id": conversation_id,
            "error": str(e)
        }


# Dependency for requiring authentication
async def require_authentication(
    user_id: int,
    data_type: str = "orders"
) -> WordPressUser:
    """
    Dependency that ensures user is authenticated for data access.
    
    Raises AuthenticationRequired exception if user needs to authenticate.
    """
    user_info = await wordpress_oauth_service.get_authenticated_user(user_id)
    
    if not user_info:
        # Generate auth URL for this requirement
        auth_url = wordpress_oauth_service.generate_auth_url(
            conversation_id=f"auth_required_{user_id}",
            requested_data_type=data_type
        )
        raise AuthenticationRequired(auth_url, f"Authentication required for {data_type} access")
    
    # Validate token for specific data type
    is_valid = await wordpress_oauth_service.validate_token_for_data_access(user_id, data_type)
    if not is_valid:
        auth_url = wordpress_oauth_service.generate_auth_url(
            conversation_id=f"reauth_required_{user_id}",
            requested_data_type=data_type
        )
        raise AuthenticationRequired(auth_url, f"Re-authentication required for {data_type} access")
    
    return user_info


@router.get("/health")
async def oauth_health_check():
    """Health check endpoint for OAuth service."""
    try:
        # Test Redis connection
        from app.redis_client import redis_client
        await redis_client._redis.ping()
        
        return {
            "status": "healthy",
            "service": "wordpress_oauth",
            "redis_connected": True,
            "config": {
                "wordpress_url": settings.woocommerce_url,
                "redirect_uri": settings.wordpress_redirect_uri,
                "client_configured": bool(settings.wordpress_client_id and settings.wordpress_client_secret)
            }
        }
        
    except Exception as e:
        logger.error(f"OAuth health check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "wordpress_oauth",
            "error": str(e)
        }