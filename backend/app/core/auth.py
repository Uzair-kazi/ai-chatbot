"""JWT authentication and authorization utilities."""

import jwt
import logging
from fastapi import HTTPException, Header, status
from typing import Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def verify_jwt_token(token: str, secret_key: str) -> dict:
    """
    Verify JWT token signature and expiration.
    
    Args:
        token: JWT token string
        secret_key: Secret key for verification
        
    Returns:
        Decoded token payload containing id, name, email, role
        
    Raises:
        HTTPException: 401 if token is invalid or expired
    """
    try:
        # Verify token signature and expiration using HS256 algorithm
        payload = jwt.decode(token, secret_key, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("Authentication failed: token expired")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired"
        )
    except jwt.InvalidTokenError as e:
        logger.warning(f"Authentication failed: invalid token - {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token"
        )


def require_admin_role(token_payload: dict) -> dict:
    """
    Check that token payload contains Admin role.
    
    Args:
        token_payload: Decoded JWT payload
        
    Returns:
        Token payload if role is Admin
        
    Raises:
        HTTPException: 403 if role is not Admin or missing
    """
    role = token_payload.get("role")
    
    if not role:
        logger.warning(f"Authorization failed: missing role field, user_id={token_payload.get('id')}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Admin role required"
        )
    
    # Case-sensitive check: must be exactly "Admin"
    if role != "Admin":
        logger.warning(
            f"Authorization failed: non-admin role, user_id={token_payload.get('id')}, role={role}"
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Admin role required"
        )
    
    return token_payload


def get_current_user(authorization: Optional[str] = Header(None)) -> dict:
    """
    FastAPI dependency to get current authenticated admin user.
    
    Extracts JWT token from Authorization header, verifies it,
    and ensures user has Admin role.
    
    Args:
        authorization: Authorization header value (Bearer <token>)
        
    Returns:
        Decoded token payload for authenticated admin user
        
    Raises:
        HTTPException: 401 if token missing/invalid, 403 if not admin
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized"
        )
    
    # Extract token from "Bearer <token>" format
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token"
        )
    
    token = parts[1]
    settings = get_settings()
    
    # Verify token and check admin role
    payload = verify_jwt_token(token, settings.jwt_secret_key)
    return require_admin_role(payload)
