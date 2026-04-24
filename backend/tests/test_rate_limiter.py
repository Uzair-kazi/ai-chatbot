"""Tests for rate limiting service."""

import pytest
import time
import threading
from unittest.mock import patch

from app.core.rate_limiter import RateLimiter, get_rate_limiter


@pytest.fixture
def rate_limiter(monkeypatch):
    """Create a rate limiter instance with test configuration."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("APP_DATABASE_URL", "postgresql://appuser:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("RATE_LIMIT_SERVICE_RPM", "10")  # Lower limits for faster tests
    monkeypatch.setenv("RATE_LIMIT_USER_RPM", "5")
    
    # Reset settings singleton
    from app.core import config
    config._settings = None
    
    return RateLimiter()


def test_first_request_is_allowed(rate_limiter):
    """Happy path: First request is allowed (under both limits)."""
    allowed, error = rate_limiter.check_rate_limit(user_id="user_123")
    
    assert allowed is True
    assert error is None


def test_requests_under_service_limit_allowed(rate_limiter):
    """Happy path: Requests under service limit are all allowed."""
    # Service limit is 10, so 9 requests should all be allowed
    for i in range(9):
        allowed, error = rate_limiter.check_rate_limit(user_id=f"user_{i}")
        assert allowed is True
        assert error is None


def test_service_limit_exceeded(rate_limiter):
    """Error path: Request exceeding service limit is blocked with service rate limit error."""
    # Fill up to service limit (10 requests)
    for i in range(10):
        rate_limiter.check_rate_limit(user_id=f"user_{i}")
    
    # 11th request should be blocked
    allowed, error = rate_limiter.check_rate_limit(user_id="user_11")
    
    assert allowed is False
    assert error is not None
    assert "Service rate limit exceeded (10 req/min)" in error
    assert "Try again in" in error


def test_user_limit_allowed(rate_limiter):
    """Happy path: User makes requests under user limit, all allowed."""
    user_id = "user_123"
    
    # User limit is 5, so 4 requests should all be allowed
    for i in range(4):
        allowed, error = rate_limiter.check_rate_limit(user_id=user_id)
        assert allowed is True
        assert error is None


def test_user_limit_exceeded(rate_limiter):
    """Error path: User's request exceeding user limit is blocked with user rate limit error."""
    user_id = "user_123"
    
    # Fill up to user limit (5 requests)
    for i in range(5):
        rate_limiter.check_rate_limit(user_id=user_id)
    
    # 6th request should be blocked
    allowed, error = rate_limiter.check_rate_limit(user_id=user_id)
    
    assert allowed is False
    assert error is not None
    assert "User rate limit exceeded (5 req/min)" in error
    assert "Try again in" in error


def test_service_limit_checked_before_user_limit(rate_limiter):
    """Edge case: Service limit is checked before user limit (service limit error takes precedence)."""
    # Fill up to service limit with different users
    for i in range(10):
        rate_limiter.check_rate_limit(user_id=f"user_{i}")
    
    # Next request should fail with service limit error, not user limit error
    allowed, error = rate_limiter.check_rate_limit(user_id="new_user")
    
    assert allowed is False
    assert "Service rate limit exceeded" in error
    assert "User rate limit" not in error


def test_expired_requests_not_counted(rate_limiter):
    """Edge case: Requests older than 60 seconds are not counted toward limits."""
    user_id = "user_123"
    
    # Mock time to simulate old requests
    with patch('time.time') as mock_time:
        # Add requests 61 seconds ago
        mock_time.return_value = 1000.0
        for i in range(5):
            rate_limiter.check_rate_limit(user_id=user_id)
        
        # Move time forward 61 seconds
        mock_time.return_value = 1061.0
        
        # Old requests should be cleaned up, so new requests should be allowed
        for i in range(5):
            allowed, error = rate_limiter.check_rate_limit(user_id=user_id)
            assert allowed is True
            assert error is None


def test_concurrent_requests_thread_safety(rate_limiter):
    """Integration: Concurrent requests from multiple threads are handled correctly (thread safety)."""
    results = []
    user_id = "user_123"
    
    def make_request():
        allowed, error = rate_limiter.check_rate_limit(user_id=user_id)
        results.append((allowed, error))
    
    # Create 10 threads making concurrent requests
    threads = []
    for i in range(10):
        thread = threading.Thread(target=make_request)
        threads.append(thread)
        thread.start()
    
    # Wait for all threads to complete
    for thread in threads:
        thread.join()
    
    # Count how many were allowed
    allowed_count = sum(1 for allowed, _ in results if allowed)
    blocked_count = sum(1 for allowed, _ in results if not allowed)
    
    # User limit is 5, so exactly 5 should be allowed and 5 should be blocked
    assert allowed_count == 5
    assert blocked_count == 5


def test_cleanup_old_entries_removes_inactive_users(rate_limiter):
    """Happy path: cleanup_old_entries() removes users with no requests in last 2 minutes."""
    # Mock time for the entire test
    with patch('time.time') as mock_time:
        # Set initial time
        mock_time.return_value = 1000.0
        
        # Add requests for multiple users at time 1000
        for i in range(3):
            rate_limiter.check_rate_limit(user_id=f"user_{i}")
        
        assert len(rate_limiter.user_requests) == 3
        
        # Move time forward 2+ minutes (121 seconds)
        mock_time.return_value = 1121.0
        
        rate_limiter.cleanup_old_entries()
        
        # All users should be removed
        assert len(rate_limiter.user_requests) == 0


def test_rate_limiter_works_without_user_id(rate_limiter):
    """Edge case: Rate limiter works correctly when user_id is None (service-level only)."""
    # Make requests without user_id
    for i in range(9):
        allowed, error = rate_limiter.check_rate_limit(user_id=None)
        assert allowed is True
        assert error is None
    
    # 10th request should still be allowed (at limit)
    allowed, error = rate_limiter.check_rate_limit(user_id=None)
    assert allowed is True
    assert error is None
    
    # 11th request should be blocked
    allowed, error = rate_limiter.check_rate_limit(user_id=None)
    assert allowed is False
    assert "Service rate limit exceeded" in error


def test_get_rate_limiter_singleton(monkeypatch):
    """Happy path: get_rate_limiter() returns singleton instance."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("APP_DATABASE_URL", "postgresql://appuser:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key")
    
    # Reset settings and rate limiter singletons
    from app.core import config, rate_limiter as rl_module
    config._settings = None
    rl_module._rate_limiter = None
    
    limiter1 = get_rate_limiter()
    limiter2 = get_rate_limiter()
    
    assert limiter1 is limiter2
