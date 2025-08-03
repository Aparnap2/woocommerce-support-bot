"""CSRF protection middleware for FastAPI."""

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from app.utils.security import generate_csrf_token


class CSRFMiddleware(BaseHTTPMiddleware):
    """CSRF protection middleware."""
    
    def __init__(self, app, exempt_paths=None):
        super().__init__(app)
        self.exempt_paths = exempt_paths or ['/health', '/docs', '/openapi.json']
    
    async def dispatch(self, request: Request, call_next):
        # Skip CSRF for GET, HEAD, OPTIONS requests
        if request.method in ['GET', 'HEAD', 'OPTIONS']:
            return await call_next(request)
        
        # Skip CSRF for exempt paths
        if any(request.url.path.startswith(path) for path in self.exempt_paths):
            return await call_next(request)
        
        # Skip CSRF for webhooks (they should use other authentication)
        if '/webhooks/' in request.url.path:
            return await call_next(request)
        
        # Check CSRF token for state-changing requests
        csrf_token = request.headers.get('X-CSRF-Token')
        if not csrf_token or len(csrf_token) < 32:
            return JSONResponse(
                status_code=403,
                content={"error": "CSRF token required"}
            )
        
        return await call_next(request)


def get_csrf_token() -> str:
    """Generate CSRF token for client."""
    return generate_csrf_token()