"""Tests for session management service."""

import pytest
from datetime import datetime, timezone, timedelta
from time import sleep
from app.services.session_service import SessionService


@pytest.fixture
def mock_settings(monkeypatch):
    """Mock settings for testing."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/testdb")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("SESSION_TIMEOUT_MINUTES", "60")


@pytest.fixture
def session_service(mock_settings):
    """Create a session service instance for testing."""
    return SessionService()


# Happy Path Tests

def test_create_session_returns_unique_id(session_service):
    """Happy path: New session is created with unique ID."""
    session_id = session_service.create_session()
    
    assert session_id is not None
    assert isinstance(session_id, str)
    assert len(session_id) > 0


def test_create_multiple_sessions_unique_ids(session_service):
    """Happy path: Multiple sessions have unique IDs."""
    session_id1 = session_service.create_session()
    session_id2 = session_service.create_session()
    
    assert session_id1 != session_id2


def test_add_message_to_session(session_service):
    """Happy path: Messages are added to session history."""
    session_id = session_service.create_session()
    
    result = session_service.add_message(session_id, "user", "Hello")
    assert result is True
    
    result = session_service.add_message(session_id, "assistant", "Hi there!")
    assert result is True
    
    session = session_service.get_session(session_id)
    assert len(session["messages"]) == 2
    assert session["messages"][0]["role"] == "user"
    assert session["messages"][0]["content"] == "Hello"
    assert session["messages"][1]["role"] == "assistant"
    assert session["messages"][1]["content"] == "Hi there!"


def test_get_conversation_history(session_service):
    """Happy path: Session history is retrieved correctly."""
    session_id = session_service.create_session()
    
    session_service.add_message(session_id, "user", "What tanks do we have?")
    session_service.add_message(session_id, "assistant", "We have 5 tanks.")
    session_service.add_message(session_id, "user", "Show me the largest one")
    
    history = session_service.get_conversation_history(session_id)
    
    assert len(history) == 3
    assert history[0] == {"role": "user", "content": "What tanks do we have?"}
    assert history[1] == {"role": "assistant", "content": "We have 5 tanks."}
    assert history[2] == {"role": "user", "content": "Show me the largest one"}


def test_get_session_returns_session_data(session_service):
    """Happy path: Get session returns complete session data."""
    session_id = session_service.create_session()
    session_service.add_message(session_id, "user", "Test message")
    
    session = session_service.get_session(session_id)
    
    assert session is not None
    assert session["id"] == session_id
    assert "created_at" in session
    assert "last_activity" in session
    assert "messages" in session
    assert len(session["messages"]) == 1


# Edge Case Tests

def test_session_history_limited_to_max_messages(session_service):
    """Edge case: Session history is limited to last 10 messages."""
    session_id = session_service.create_session()
    
    # Add 15 messages
    for i in range(15):
        session_service.add_message(session_id, "user", f"Message {i}")
    
    history = session_service.get_conversation_history(session_id)
    
    # Should only keep last 10 messages
    assert len(history) == 10
    assert history[0]["content"] == "Message 5"  # First kept message
    assert history[-1]["content"] == "Message 14"  # Last message


def test_add_message_to_nonexistent_session(session_service):
    """Edge case: Adding message to non-existent session returns False."""
    result = session_service.add_message("invalid-session-id", "user", "Hello")
    
    assert result is False


def test_get_nonexistent_session(session_service):
    """Edge case: Getting non-existent session returns None."""
    session = session_service.get_session("invalid-session-id")
    
    assert session is None


def test_get_conversation_history_nonexistent_session(session_service):
    """Edge case: Getting history for non-existent session returns empty list."""
    history = session_service.get_conversation_history("invalid-session-id")
    
    assert history == []


def test_expired_session_returns_none(session_service):
    """Edge case: Expired sessions return None and are cleaned up."""
    session_id = session_service.create_session()
    
    # Manually set last_activity to past (beyond default 60 minute timeout)
    with session_service.lock:
        session_service.sessions[session_id]["last_activity"] = datetime.now(timezone.utc) - timedelta(hours=2)
    
    # Try to get session - should be expired
    session = session_service.get_session(session_id)
    
    assert session is None
    # Session should be removed
    assert session_id not in session_service.sessions


def test_cleanup_expired_sessions(session_service):
    """Edge case: Expired sessions are cleaned up."""
    # Create 3 sessions
    session_id1 = session_service.create_session()
    session_id2 = session_service.create_session()
    session_id3 = session_service.create_session()
    
    # Expire 2 sessions (beyond default 60 minute timeout)
    with session_service.lock:
        session_service.sessions[session_id1]["last_activity"] = datetime.now(timezone.utc) - timedelta(hours=2)
        session_service.sessions[session_id2]["last_activity"] = datetime.now(timezone.utc) - timedelta(hours=2)
    
    # Cleanup
    cleaned = session_service.cleanup_expired_sessions()
    
    assert cleaned == 2
    assert session_id1 not in session_service.sessions
    assert session_id2 not in session_service.sessions
    assert session_id3 in session_service.sessions


def test_delete_session(session_service):
    """Edge case: Session can be deleted."""
    session_id = session_service.create_session()
    
    result = session_service.delete_session(session_id)
    
    assert result is True
    assert session_service.get_session(session_id) is None


def test_delete_nonexistent_session(session_service):
    """Edge case: Deleting non-existent session returns False."""
    result = session_service.delete_session("invalid-session-id")
    
    assert result is False


def test_get_active_session_count(session_service):
    """Edge case: Active session count is accurate."""
    initial_count = session_service.get_active_session_count()
    
    session_id1 = session_service.create_session()
    assert session_service.get_active_session_count() == initial_count + 1
    
    session_id2 = session_service.create_session()
    assert session_service.get_active_session_count() == initial_count + 2
    
    session_service.delete_session(session_id1)
    assert session_service.get_active_session_count() == initial_count + 1


def test_concurrent_access_thread_safe(session_service):
    """Edge case: Concurrent access to same session is handled safely."""
    import threading
    
    session_id = session_service.create_session()
    
    def add_messages():
        for i in range(5):
            session_service.add_message(session_id, "user", f"Message {i}")
    
    # Create multiple threads
    threads = [threading.Thread(target=add_messages) for _ in range(3)]
    
    # Start all threads
    for thread in threads:
        thread.start()
    
    # Wait for all threads to complete
    for thread in threads:
        thread.join()
    
    # Should have 15 messages total, but limited to 10
    history = session_service.get_conversation_history(session_id)
    assert len(history) == 10


def test_last_activity_updated_on_message(session_service):
    """Integration: Last activity timestamp is updated when messages are added."""
    session_id = session_service.create_session()
    
    session1 = session_service.get_session(session_id)
    initial_activity = session1["last_activity"]
    
    # Wait a tiny bit
    sleep(0.01)
    
    session_service.add_message(session_id, "user", "Test")
    
    session2 = session_service.get_session(session_id)
    updated_activity = session2["last_activity"]
    
    assert updated_activity > initial_activity


def test_message_includes_timestamp(session_service):
    """Integration: Messages include timestamp."""
    session_id = session_service.create_session()
    session_service.add_message(session_id, "user", "Test message")
    
    session = session_service.get_session(session_id)
    message = session["messages"][0]
    
    assert "timestamp" in message
    assert isinstance(message["timestamp"], str)
    # Verify it's a valid ISO format timestamp
    datetime.fromisoformat(message["timestamp"])
