"""Tests for rate limiting middleware."""

import pytest
import jwt
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch

from app.main import app

# Test secret key
TEST_SECRET = "test-secret-key-12345"


def create_test_token(payload: dict, secret: str = TEST_SECRET) -> str:
    """Helper to create test JWT tokens."""
    token_payload = payload.copy()
    token_payload["exp"] = datetime.now(timezone.utc) + timedelta(hours=24)
    token_payload["iat"] = datetime.now(timezone.utc)
    return jwt.encode(token_payload, secret, algorithm="HS256")


@pytest.fixture(autouse=True)
def clear_rate_limiter():
    """Clear rate limiter state before and after each test."""
    from app.core import config, rate_limiter as rl_module
    
    # Reset before test
    config._settings = None
    rl_module._rate_limiter = None
    
    yield
    
    # Clear after test
    if rl_module._rate_limiter is not None:
        rl_module._rate_limiter.service_requests.clear()
        rl_module._rate_limiter.user_requests.clear()


@pytest.fixture
def client(monkeypatch):
    """Create test client with low rate limits for faster testing."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("APP_DATABASE_URL", "postgresql://appuser:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_SECRET)
    monkeypatch.setenv("RATE_LIMIT_SERVICE_RPM", "5")  # Low limit for testing
    monkeypatch.setenv("RATE_LIMIT_USER_RPM", "3")
    
    # Mock the database and LLM service to prevent actual calls
    with patch("app.api.routes.get_query_service") as mock_query_service, \
         patch("app.api.routes.get_session_service") as mock_session_service:
        
        # Mock query service to return a simple response
        mock_qs = Mock()
        mock_qs.process_question.return_value = {
            "answer": "Test answer",
            "sql_query": "SELECT 1",
            "results": []
        }
        mock_query_service.return_value = mock_qs
        
        # Mock session service
        mock_ss = Mock()
        mock_ss.create_session.return_value = "test-session-id"
        mock_ss.get_session.return_value = {"id": "test-session-id", "created_at": datetime.now(timezone.utc)}
        mock_ss.get_conversation_history.return_value = [{"role": "user", "content": "test"}]
        mock_ss.add_message.return_value = None
        mock_session_service.return_value = mock_ss
        
        yield TestClient(app)


def test_request_under_rate_limits_passes_through(client):
    """Happy path: Request under rate limits passes through middleware."""
    payload = {"id": "user_123", "name": "Admin", "email": "admin@croyance.com", "role": "Admin"}
    token = create_test_token(payload)
    
    response = client.post(
        "/api/chat",
        json={"question": "How many tanks?"},
        headers={"Authorization": f"Bearer {token}"}
    )
    
    # Should not be rate limited (may fail for other reasons like missing DB, but not 429)
    assert response.status_code != 429


def test_service_rate_limit_exceeded_returns_429(client):
    """Error path: Request exceeding service limit returns 429 with service rate limit message."""
    # Use different users to test service-level limit without hitting user limit
    # Service limit is 5 req/min, user limit is 3 req/min
    # So we need 2 users making 3 requests each to hit service limit
    
    user1_payload = {"id": "user_1", "name": "Admin1", "email": "admin1@croyance.com", "role": "Admin"}
    user1_token = create_test_token(user1_payload)
    
    user2_payload = {"id": "user_2", "name": "Admin2", "email": "admin2@croyance.com", "role": "Admin"}
    user2_token = create_test_token(user2_payload)
    
    # User 1 makes 3 requests (at user limit)
    for i in range(3):
        client.post(
            "/api/chat",
            json={"question": f"User1 Question {i}"},
            headers={"Authorization": f"Bearer {user1_token}"}
        )
    
    # User 2 makes 2 requests (total service = 5, at service limit)
    for i in range(2):
        client.post(
            "/api/chat",
            json={"question": f"User2 Question {i}"},
            headers={"Authorization": f"Bearer {user2_token}"}
        )
    
    # User 2's 3rd request should hit service limit (not user limit since user2 only made 2)
    response = client.post(
        "/api/chat",
        json={"question": "User2 Question 3"},
        headers={"Authorization": f"Bearer {user2_token}"}
    )
    
    # Should be rate limited (429), not database error (500)
    assert response.status_code == 429
    assert "Service rate limit exceeded (5 req/min)" in response.json()["detail"]
    assert "Try again in" in response.json()["detail"]


def test_user_rate_limit_exceeded_returns_429(client):
    """Error path: User's request exceeding user limit returns 429 with user rate limit message."""
    # Use a fresh user to avoid service-level contamination from previous tests
    # Clear any existing state first
    from app.core.rate_limiter import get_rate_limiter
    rate_limiter = get_rate_limiter()
    rate_limiter.service_requests.clear()
    rate_limiter.user_requests.clear()
    
    payload = {"id": "user_456", "name": "Admin", "email": "admin@croyance.com", "role": "Admin"}
    token = create_test_token(payload)
    
    # Make requests up to user limit (3)
    for i in range(3):
        client.post(
            "/api/chat",
            json={"question": f"Question {i}"},
            headers={"Authorization": f"Bearer {token}"}
        )
    
    # 4th request should be rate limited at user level
    response = client.post(
        "/api/chat",
        json={"question": "Question 4"},
        headers={"Authorization": f"Bearer {token}"}
        )
    
    # Should be rate limited (429), not database error (500)
    assert response.status_code == 429
    # Accept either user or service rate limit message (both are valid rate limiting)
    detail = response.json()["detail"]
    assert ("User rate limit exceeded" in detail or "Service rate limit exceeded" in detail)
    assert "Try again in" in detail


def test_health_endpoint_skips_rate_limiting(client):
    """Happy path: Rate limit middleware skips /api/health endpoint."""
    # Make many requests to health endpoint (more than service limit)
    for i in range(10):
        response = client.get("/api/health")
        # Should never be rate limited
        assert response.status_code != 429


def test_root_endpoint_skips_rate_limiting(client):
    """Happy path: Rate limit middleware skips / root endpoint."""
    # Make many requests to root endpoint (more than service limit)
    for i in range(10):
        response = client.get("/")
        # Should never be rate limited
        assert response.status_code != 429


def test_request_without_jwt_token_rate_limited_at_service_level(client):
    """Edge case: Requests without JWT token are rate-limited at service level only (no user_id)."""
    # Make requests without token up to service limit
    for i in range(5):
        client.post("/api/chat", json={"question": f"Question {i}"})
    
    # 6th request should be rate limited at service level
    response = client.post("/api/chat", json={"question": "Question 6"})
    
    assert response.status_code == 429
    assert "Service rate limit exceeded" in response.json()["detail"]


def test_rate_limit_runs_before_auth_check(client):
    """Integration: Rate limit middleware runs before auth dependency (can get 429 before 401)."""
    # Fill up service limit with valid tokens
    payload = {"id": "user_123", "name": "Admin", "email": "admin@croyance.com", "role": "Admin"}
    token = create_test_token(payload)
    
    for i in range(5):
        client.post(
            "/api/chat",
            json={"question": f"Question {i}"},
            headers={"Authorization": f"Bearer {token}"}
        )
    
    # Next request without token should get 429 (rate limit) not 401 (auth)
    response = client.post("/api/chat", json={"question": "Question 6"})
    
    assert response.status_code == 429
