"""Tests for JWT authentication and authorization."""

import pytest
import jwt
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException

from app.core.auth import verify_jwt_token, require_admin_role, get_current_user


# Test secret key for generating tokens
TEST_SECRET = "test-secret-key-12345"


def create_test_token(payload: dict, secret: str = TEST_SECRET, expired: bool = False) -> str:
    """Helper to create test JWT tokens."""
    token_payload = payload.copy()
    
    if expired:
        token_payload["exp"] = datetime.now(timezone.utc) - timedelta(hours=1)
    else:
        token_payload["exp"] = datetime.now(timezone.utc) + timedelta(hours=24)
    
    token_payload["iat"] = datetime.now(timezone.utc)
    
    return jwt.encode(token_payload, secret, algorithm="HS256")


def test_verify_jwt_token_valid_admin_token():
    """Happy path: Valid JWT token with Admin role is verified and decoded successfully."""
    payload = {
        "id": "user_123",
        "name": "Admin User",
        "email": "admin@croyance.com",
        "role": "Admin"
    }
    token = create_test_token(payload)
    
    decoded = verify_jwt_token(token, TEST_SECRET)
    
    assert decoded["id"] == "user_123"
    assert decoded["name"] == "Admin User"
    assert decoded["email"] == "admin@croyance.com"
    assert decoded["role"] == "Admin"


def test_verify_jwt_token_contains_expected_fields():
    """Happy path: Token payload contains expected fields (id, name, email, role)."""
    payload = {
        "id": "user_456",
        "name": "Test Admin",
        "email": "test@croyance.com",
        "role": "Admin"
    }
    token = create_test_token(payload)
    
    decoded = verify_jwt_token(token, TEST_SECRET)
    
    assert "id" in decoded
    assert "name" in decoded
    assert "email" in decoded
    assert "role" in decoded


def test_verify_jwt_token_invalid_signature():
    """Error path: Invalid token signature raises 401 with 'Invalid authentication token' message."""
    payload = {"id": "user_123", "role": "Admin"}
    token = create_test_token(payload, secret="wrong-secret")
    
    with pytest.raises(HTTPException) as exc_info:
        verify_jwt_token(token, TEST_SECRET)
    
    assert exc_info.value.status_code == 401
    assert "Invalid authentication token" in exc_info.value.detail


def test_verify_jwt_token_expired():
    """Error path: Expired token raises 401 with 'Token has expired' message."""
    payload = {"id": "user_123", "role": "Admin"}
    token = create_test_token(payload, expired=True)
    
    with pytest.raises(HTTPException) as exc_info:
        verify_jwt_token(token, TEST_SECRET)
    
    assert exc_info.value.status_code == 401
    assert "Token has expired" in exc_info.value.detail


def test_require_admin_role_valid_admin():
    """Happy path: Token with Admin role passes authorization."""
    payload = {
        "id": "user_123",
        "name": "Admin User",
        "email": "admin@croyance.com",
        "role": "Admin"
    }
    
    result = require_admin_role(payload)
    
    assert result == payload


def test_require_admin_role_non_admin():
    """Error path: Valid token with non-Admin role (e.g., 'Client') raises 403."""
    payload = {
        "id": "user_456",
        "name": "Client User",
        "email": "client@croyance.com",
        "role": "Client"
    }
    
    with pytest.raises(HTTPException) as exc_info:
        require_admin_role(payload)
    
    assert exc_info.value.status_code == 403
    assert "Forbidden: Admin role required" in exc_info.value.detail


def test_require_admin_role_missing_role_field():
    """Edge case: Token with missing role field raises 403."""
    payload = {
        "id": "user_789",
        "name": "User Without Role",
        "email": "user@croyance.com"
    }
    
    with pytest.raises(HTTPException) as exc_info:
        require_admin_role(payload)
    
    assert exc_info.value.status_code == 403
    assert "Forbidden: Admin role required" in exc_info.value.detail


def test_require_admin_role_lowercase_admin():
    """Edge case: Token with role = 'admin' (lowercase) raises 403 (case-sensitive check)."""
    payload = {
        "id": "user_101",
        "name": "Lowercase Admin",
        "email": "admin@croyance.com",
        "role": "admin"  # lowercase
    }
    
    with pytest.raises(HTTPException) as exc_info:
        require_admin_role(payload)
    
    assert exc_info.value.status_code == 403
    assert "Forbidden: Admin role required" in exc_info.value.detail


def test_get_current_user_missing_authorization_header():
    """Error path: Missing token raises 401 with 'Unauthorized' message."""
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(authorization=None)
    
    assert exc_info.value.status_code == 401
    assert "Unauthorized" in exc_info.value.detail


def test_get_current_user_invalid_bearer_format():
    """Error path: Invalid Authorization header format raises 401."""
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(authorization="InvalidFormat")
    
    assert exc_info.value.status_code == 401
    assert "Invalid authentication token" in exc_info.value.detail


def test_get_current_user_valid_admin_token(monkeypatch):
    """Happy path: Valid Admin token in Authorization header returns user payload."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("APP_DATABASE_URL", "postgresql://appuser:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_SECRET)
    
    # Reset settings singleton to pick up new env vars
    from app.core import config
    config._settings = None
    
    payload = {
        "id": "user_123",
        "name": "Admin User",
        "email": "admin@croyance.com",
        "role": "Admin"
    }
    token = create_test_token(payload)
    authorization = f"Bearer {token}"
    
    user = get_current_user(authorization=authorization)
    
    assert user["id"] == "user_123"
    assert user["role"] == "Admin"


def test_get_current_user_expired_token(monkeypatch):
    """Error path: Expired token in Authorization header raises 401."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("APP_DATABASE_URL", "postgresql://appuser:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_SECRET)
    
    # Reset settings singleton
    from app.core import config
    config._settings = None
    
    payload = {"id": "user_123", "role": "Admin"}
    token = create_test_token(payload, expired=True)
    authorization = f"Bearer {token}"
    
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(authorization=authorization)
    
    assert exc_info.value.status_code == 401
    assert "Token has expired" in exc_info.value.detail


def test_get_current_user_non_admin_role(monkeypatch):
    """Error path: Valid token with non-Admin role raises 403."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("APP_DATABASE_URL", "postgresql://appuser:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_SECRET)
    
    # Reset settings singleton
    from app.core import config
    config._settings = None
    
    payload = {
        "id": "user_456",
        "name": "Client User",
        "email": "client@croyance.com",
        "role": "Client"
    }
    token = create_test_token(payload)
    authorization = f"Bearer {token}"
    
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(authorization=authorization)
    
    assert exc_info.value.status_code == 403
    assert "Forbidden: Admin role required" in exc_info.value.detail
