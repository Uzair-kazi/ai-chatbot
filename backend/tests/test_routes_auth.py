"""Tests for route authentication."""

import pytest
import jwt
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient

from app.main import app

# Test secret key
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


@pytest.fixture
def client(monkeypatch):
    """Create test client with mocked configuration."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("APP_DATABASE_URL", "postgresql://appuser:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_SECRET)
    
    # Reset settings singleton
    from app.core import config
    config._settings = None
    
    return TestClient(app)


def test_chat_without_authorization_header_returns_401(client):
    """Error path: Request to /api/chat without Authorization header returns 401."""
    response = client.post("/api/chat", json={"question": "How many tanks?"})
    
    assert response.status_code == 401
    assert "Unauthorized" in response.json()["detail"]


def test_chat_with_invalid_token_returns_401(client):
    """Error path: Request to /api/chat with invalid JWT token returns 401."""
    response = client.post(
        "/api/chat",
        json={"question": "How many tanks?"},
        headers={"Authorization": "Bearer invalid-token"}
    )
    
    assert response.status_code == 401
    assert "Invalid authentication token" in response.json()["detail"]


def test_chat_with_expired_token_returns_401(client):
    """Error path: Request to /api/chat with expired JWT token returns 401."""
    payload = {"id": "user_123", "role": "Admin"}
    token = create_test_token(payload, expired=True)
    
    response = client.post(
        "/api/chat",
        json={"question": "How many tanks?"},
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 401
    assert "Token has expired" in response.json()["detail"]


def test_chat_with_non_admin_role_returns_403(client):
    """Error path: Request to /api/chat with valid JWT but non-Admin role returns 403."""
    payload = {
        "id": "user_456",
        "name": "Client User",
        "email": "client@croyance.com",
        "role": "Client"
    }
    token = create_test_token(payload)
    
    response = client.post(
        "/api/chat",
        json={"question": "How many tanks?"},
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 403
    assert "Forbidden: Admin role required" in response.json()["detail"]


def test_sessions_without_authorization_header_returns_401(client):
    """Error path: Request to /api/sessions/{id} without Authorization header returns 401."""
    response = client.get("/api/sessions/test-session-id")
    
    assert response.status_code == 401
    assert "Unauthorized" in response.json()["detail"]


def test_sessions_with_invalid_token_returns_401(client):
    """Error path: Request to /api/sessions/{id} with invalid JWT token returns 401."""
    response = client.get(
        "/api/sessions/test-session-id",
        headers={"Authorization": "Bearer invalid-token"}
    )
    
    assert response.status_code == 401
    assert "Invalid authentication token" in response.json()["detail"]


def test_sessions_with_non_admin_role_returns_403(client):
    """Error path: Request to /api/sessions/{id} with valid JWT but non-Admin role returns 403."""
    payload = {
        "id": "user_456",
        "name": "Client User",
        "email": "client@croyance.com",
        "role": "Client"
    }
    token = create_test_token(payload)
    
    response = client.get(
        "/api/sessions/test-session-id",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 403
    assert "Forbidden: Admin role required" in response.json()["detail"]


def test_health_without_authentication_succeeds(client):
    """Happy path: Request to /api/health without authentication succeeds (public endpoint)."""
    response = client.get("/api/health")
    
    # Should succeed (may return unhealthy status due to missing DB, but endpoint is accessible)
    assert response.status_code == 200
    assert "status" in response.json()


def test_root_without_authentication_succeeds(client):
    """Happy path: Request to / without authentication succeeds (public endpoint)."""
    response = client.get("/")
    
    assert response.status_code == 200
    assert "message" in response.json()
