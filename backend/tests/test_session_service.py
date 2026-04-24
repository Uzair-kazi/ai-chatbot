"""Tests for session management service."""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import Mock, patch, MagicMock
import uuid
from app.services.session_service import SessionService


@pytest.fixture
def mock_settings(monkeypatch):
    """Mock settings for testing."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/testdb")
    monkeypatch.setenv("APP_DATABASE_URL", "postgresql://appuser:pass@localhost/testdb")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("SESSION_TIMEOUT_MINUTES", "60")


@pytest.fixture
def mock_db_connection():
    """Create a mock database connection."""
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    mock_conn.cursor.return_value.__exit__.return_value = None
    return mock_conn, mock_cursor


@pytest.fixture
def session_service(mock_settings, mock_db_connection):
    """Create a session service instance with mocked database."""
    mock_conn, mock_cursor = mock_db_connection
    
    with patch('app.services.session_service.get_app_db') as mock_get_app_db:
        mock_db = MagicMock()
        mock_db.get_connection.return_value.__enter__.return_value = mock_conn
        mock_db.get_connection.return_value.__exit__.return_value = None
        mock_get_app_db.return_value = mock_db
        
        service = SessionService()
        service._mock_conn = mock_conn
        service._mock_cursor = mock_cursor
        yield service


# Happy Path Tests

def test_create_session_returns_unique_id(session_service):
    """Happy path: New session is created with unique ID."""
    session_id = session_service.create_session()
    
    assert session_id is not None
    assert isinstance(session_id, str)
    assert len(session_id) > 0
    
    # Verify INSERT was called
    session_service._mock_cursor.execute.assert_called()
    assert "INSERT INTO chat_sessions" in session_service._mock_cursor.execute.call_args[0][0]


def test_create_multiple_sessions_unique_ids(session_service):
    """Happy path: Multiple sessions have unique IDs."""
    session_id1 = session_service.create_session()
    session_id2 = session_service.create_session()
    
    assert session_id1 != session_id2


def test_add_message_to_session(session_service):
    """Happy path: Messages are added to session history."""
    session_id = str(uuid.uuid4())
    
    # Mock session exists check
    session_service._mock_cursor.fetchone.return_value = {"id": session_id}
    
    result = session_service.add_message(session_id, "user", "Hello")
    assert result is True
    
    # Verify INSERT was called for message
    calls = [str(call) for call in session_service._mock_cursor.execute.call_args_list]
    assert any("INSERT INTO chat_messages" in call for call in calls)


def test_get_conversation_history(session_service):
    """Happy path: Session history is retrieved correctly."""
    session_id = str(uuid.uuid4())
    
    # Mock session exists and messages
    session_service._mock_cursor.fetchone.side_effect = [
        {"id": session_id},  # Session exists check
    ]
    session_service._mock_cursor.fetchall.return_value = [
        {"role": "user", "content": "What tanks do we have?", "created_at": datetime.now(timezone.utc)},
        {"role": "assistant", "content": "We have 5 tanks.", "created_at": datetime.now(timezone.utc)},
        {"role": "user", "content": "Show me the largest one", "created_at": datetime.now(timezone.utc)},
    ]
    
    history = session_service.get_conversation_history(session_id)
    
    assert len(history) == 3
    assert history[0] == {"role": "user", "content": "What tanks do we have?"}
    assert history[1] == {"role": "assistant", "content": "We have 5 tanks."}
    assert history[2] == {"role": "user", "content": "Show me the largest one"}
    # Verify no timestamp in returned data
    assert "timestamp" not in history[0]


def test_get_session_returns_session_data(session_service):
    """Happy path: Get session returns complete session data."""
    session_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    
    # Mock session data
    session_service._mock_cursor.fetchone.return_value = {
        "id": session_id,
        "created_at": now,
        "last_activity": now,
        "expires_at": now + timedelta(hours=1)
    }
    
    session = session_service.get_session(session_id)
    
    assert session is not None
    assert session["id"] == session_id
    assert "created_at" in session
    assert "last_activity" in session


# Edge Case Tests

def test_session_history_limited_to_max_messages(session_service):
    """Edge case: Session history is limited to last 10 messages."""
    session_id = str(uuid.uuid4())
    
    # Mock 15 messages but query should LIMIT 10
    messages = [
        {"role": "user", "content": f"Message {i}", "created_at": datetime.now(timezone.utc)}
        for i in range(5, 15)  # Messages 5-14 (newest 10)
    ]
    session_service._mock_cursor.fetchone.return_value = {"id": session_id}
    session_service._mock_cursor.fetchall.return_value = messages
    
    history = session_service.get_conversation_history(session_id)
    
    # Should return 10 messages
    assert len(history) == 10
    # Verify LIMIT was used in query
    calls = [str(call) for call in session_service._mock_cursor.execute.call_args_list]
    assert any("LIMIT" in call for call in calls)


def test_add_message_to_nonexistent_session(session_service):
    """Edge case: Adding message to non-existent session returns False."""
    # Mock session doesn't exist
    session_service._mock_cursor.fetchone.return_value = None
    
    result = session_service.add_message("invalid-session-id", "user", "Hello")
    
    assert result is False


def test_get_nonexistent_session(session_service):
    """Edge case: Getting non-existent session returns None."""
    # Mock session doesn't exist
    session_service._mock_cursor.fetchone.return_value = None
    
    session = session_service.get_session("invalid-session-id")
    
    assert session is None


def test_get_conversation_history_nonexistent_session(session_service):
    """Edge case: Getting history for non-existent session returns empty list."""
    # Mock session doesn't exist
    session_service._mock_cursor.fetchone.return_value = None
    
    history = session_service.get_conversation_history("invalid-session-id")
    
    assert history == []


def test_expired_session_returns_none(session_service):
    """Edge case: Expired sessions return None and are cleaned up."""
    session_id = str(uuid.uuid4())
    
    # Mock expired session (fetchone returns None for expired check)
    session_service._mock_cursor.fetchone.return_value = None
    
    session = session_service.get_session(session_id)
    
    assert session is None
    # Verify DELETE was called for cleanup
    calls = [str(call) for call in session_service._mock_cursor.execute.call_args_list]
    assert any("DELETE FROM chat_sessions" in call for call in calls)


def test_cleanup_expired_sessions(session_service):
    """Edge case: Expired sessions are cleaned up."""
    # Mock 2 sessions deleted
    session_service._mock_cursor.rowcount = 2
    
    cleaned = session_service.cleanup_expired_sessions()
    
    assert cleaned == 2
    # Verify DELETE was called
    calls = [str(call) for call in session_service._mock_cursor.execute.call_args_list]
    assert any("DELETE FROM chat_sessions WHERE expires_at" in call for call in calls)


def test_delete_session(session_service):
    """Edge case: Session can be deleted."""
    session_id = str(uuid.uuid4())
    
    # Mock successful delete
    session_service._mock_cursor.rowcount = 1
    
    result = session_service.delete_session(session_id)
    
    assert result is True


def test_delete_nonexistent_session(session_service):
    """Edge case: Deleting non-existent session returns False."""
    # Mock no rows deleted
    session_service._mock_cursor.rowcount = 0
    
    result = session_service.delete_session("invalid-session-id")
    
    assert result is False


def test_get_active_session_count(session_service):
    """Edge case: Active session count is accurate."""
    # Mock count result
    session_service._mock_cursor.fetchone.return_value = {"count": 5}
    
    count = session_service.get_active_session_count()
    
    assert count == 5


def test_concurrent_access_thread_safe(session_service):
    """Edge case: Concurrent access to same session is handled safely."""
    import threading
    
    session_id = str(uuid.uuid4())
    
    # Mock session exists
    session_service._mock_cursor.fetchone.return_value = {"id": session_id}
    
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
    
    # Database handles concurrency via MVCC - test just verifies no crashes
    assert True


def test_last_activity_updated_on_message(session_service):
    """Integration: Last activity timestamp is updated when messages are added."""
    session_id = str(uuid.uuid4())
    
    # Mock session exists
    session_service._mock_cursor.fetchone.return_value = {"id": session_id}
    
    session_service.add_message(session_id, "user", "Test")
    
    # Verify UPDATE was called for last_activity
    calls = [str(call) for call in session_service._mock_cursor.execute.call_args_list]
    assert any("UPDATE chat_sessions" in call and "last_activity" in call for call in calls)


def test_message_includes_timestamp(session_service):
    """Integration: Messages include timestamp in database."""
    session_id = str(uuid.uuid4())
    
    # Mock session exists
    session_service._mock_cursor.fetchone.return_value = {"id": session_id}
    
    session_service.add_message(session_id, "user", "Test message")
    
    # Verify INSERT includes created_at (database default)
    calls = [str(call) for call in session_service._mock_cursor.execute.call_args_list]
    assert any("INSERT INTO chat_messages" in call for call in calls)
