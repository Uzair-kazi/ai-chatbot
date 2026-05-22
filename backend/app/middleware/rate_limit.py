"""Rate limiting middleware."""

import logging
import jwt
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.core.rate_limiter import get_rate_limiter
from app.core.config import get_settings

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware to enforce rate limiting on API requests.
    
    Applies service-level and per-user rate limits.
    Skips rate limiting for public endpoints (/api/health, /).
    """
    
    def __init__(self, app):
        super().__init__(app)
        self.rate_limiter = get_rate_limiter()
        self.settings = get_settings()
        
        # Endpoints that bypass rate limiting
        self.public_endpoints = ["/api/health", "/", "/docs", "/redoc", "/openapi.json"]
    
    async def dispatch(self, request: Request, call_next):
        """
        Process request through rate limiter.
        
        Args:
            request: Incoming HTTP request
            call_next: Next middleware/handler in chain
            
        Returns:
            Response from next handler or 429 if rate limited
        """
        # Skip rate limiting for public endpoints
        if request.url.path in self.public_endpoints:
            return await call_next(request)
        
        # Extract user_id from JWT token if present
        user_id = None
        authorization = request.headers.get("authorization")
        
        if authorization:
            try:
                # Extract token from "Bearer <token>" format
                parts = authorization.split()
                if len(parts) == 2 and parts[0].lower() == "bearer":
                    token = parts[1]
                    # Decode token to get user_id (skip verification since auth dependency handles that)
                    # We just need the user_id for rate limiting
                    payload = jwt.decode(token, self.settings.jwt_secret_key, algorithms=["HS256"])
                    user_id = payload.get("id")
            except Exception:
                # If token decode fails, continue with service-level rate limiting only
                # Auth dependency will handle the actual authentication error
                pass
        
        # Check rate limit
        allowed, error_message = self.rate_limiter.check_rate_limit(user_id)
        
        if not allowed:
            # Log rate limit violation
            endpoint = request.url.path
            if user_id:
                logger.warning(f"Rate limit violation: user_id={user_id}, endpoint={endpoint}")
            else:
                logger.warning(f"Rate limit violation: service-level, endpoint={endpoint}")
            
            return JSONResponse(
                status_code=429,
                content={"detail": error_message}
            )
        
        # Request is allowed, proceed to next handler
        return await call_next(request)
