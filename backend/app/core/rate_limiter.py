"""Rate limiting service for API requests."""

import time
import threading
import logging
from typing import Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    In-memory rate limiter with service-level and per-user tracking.
    
    Uses sliding window approach with timestamps to track requests.
    Thread-safe using threading.Lock for concurrent request handling.
    """
    
    def __init__(self):
        """Initialize rate limiter with configuration from settings."""
        settings = get_settings()
        self.service_limit = settings.rate_limit_service_rpm
        self.user_limit = settings.rate_limit_user_rpm
        
        # Track request timestamps
        self.service_requests: list[float] = []
        self.user_requests: dict[str, list[float]] = {}
        
        # Thread safety
        self.lock = threading.Lock()
        
        # Window size in seconds (1 minute)
        self.window_size = 60
    
    def check_rate_limit(self, user_id: Optional[str] = None) -> tuple[bool, Optional[str]]:
        """
        Check if request is allowed under rate limits.
        
        Args:
            user_id: Optional user ID for per-user rate limiting
            
        Returns:
            Tuple of (allowed: bool, error_message: Optional[str])
            - (True, None) if request is allowed
            - (False, error_message) if rate limit exceeded
        """
        with self.lock:
            current_time = time.time()
            cutoff_time = current_time - self.window_size
            
            # Clean up expired timestamps
            self._cleanup_expired_timestamps(cutoff_time)
            
            # Check service-level limit first (fail fast if service overloaded)
            if len(self.service_requests) >= self.service_limit:
                seconds_until_reset = int(self.window_size - (current_time - self.service_requests[0]))
                error_msg = f"Service rate limit exceeded ({self.service_limit} req/min). Try again in {seconds_until_reset} seconds."
                return False, error_msg
            
            # Check per-user limit if user_id provided
            if user_id:
                user_request_list = self.user_requests.get(user_id, [])
                if len(user_request_list) >= self.user_limit:
                    seconds_until_reset = int(self.window_size - (current_time - user_request_list[0]))
                    error_msg = f"User rate limit exceeded ({self.user_limit} req/min). Try again in {seconds_until_reset} seconds."
                    return False, error_msg
            
            # Request is allowed - record it
            self.service_requests.append(current_time)
            if user_id:
                if user_id not in self.user_requests:
                    self.user_requests[user_id] = []
                self.user_requests[user_id].append(current_time)
            
            return True, None
    
    def _cleanup_expired_timestamps(self, cutoff_time: float) -> None:
        """
        Remove timestamps older than cutoff_time.
        
        Args:
            cutoff_time: Timestamp threshold (requests older than this are removed)
        """
        # Clean service-level requests
        self.service_requests = [ts for ts in self.service_requests if ts > cutoff_time]
        
        # Clean per-user requests
        for user_id in list(self.user_requests.keys()):
            self.user_requests[user_id] = [
                ts for ts in self.user_requests[user_id] if ts > cutoff_time
            ]
    
    def cleanup_old_entries(self) -> None:
        """
        Remove user entries with no recent requests (prevent memory leak).
        
        Removes users who haven't made requests in the last 2 minutes.
        """
        with self.lock:
            current_time = time.time()
            cleanup_threshold = current_time - (2 * self.window_size)  # 2 minutes
            
            users_to_remove = []
            for user_id, timestamps in self.user_requests.items():
                if not timestamps or max(timestamps) < cleanup_threshold:
                    users_to_remove.append(user_id)
            
            for user_id in users_to_remove:
                del self.user_requests[user_id]
            
            if users_to_remove:
                logger.debug(f"Cleaned up {len(users_to_remove)} inactive user entries from rate limiter")


# Global rate limiter instance
_rate_limiter: Optional[RateLimiter] = None


def get_rate_limiter() -> RateLimiter:
    """Get or create the global rate limiter instance."""
    global _rate_limiter
    if _rate_limiter is None:
        _rate_limiter = RateLimiter()
    return _rate_limiter
