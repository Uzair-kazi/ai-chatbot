"""Tests for database connection management."""

import pytest
from unittest.mock import Mock, patch, MagicMock
import psycopg
from app.core.database import DatabaseConnection, get_db


@pytest.fixture
def mock_settings(monkeypatch):
    """Mock settings for testing."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/testdb")
    monkeypatch.setenv("APP_DATABASE_URL", "postgresql://appuser:pass@localhost/testdb")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_API_KEY", "test-key")


@pytest.fixture
def db_connection(mock_settings):
    """Create a database connection instance for testing."""
    return DatabaseConnection("postgresql://user:pass@localhost/testdb")


def test_connection_establishes_successfully(db_connection):
    """Happy path: Connection establishes successfully with valid credentials."""
    with patch('app.core.database.ConnectionPool') as mock_pool_class:
        mock_pool = MagicMock()
        mock_conn = MagicMock()
        mock_pool.getconn.return_value = mock_conn
        mock_pool_class.return_value = mock_pool
        
        with db_connection.get_connection() as conn:
            assert conn is not None
            mock_pool.getconn.assert_called_once()


def test_connection_pool_reuses_connections(db_connection):
    """Happy path: Connection pool reuses connections efficiently."""
    with patch('app.core.database.ConnectionPool') as mock_pool_class:
        mock_pool = MagicMock()
        mock_conn1 = MagicMock()
        mock_conn2 = MagicMock()
        mock_pool.getconn.side_effect = [mock_conn1, mock_conn2]
        mock_pool_class.return_value = mock_pool
        
        # First connection
        with db_connection.get_connection() as conn1:
            assert conn1 == mock_conn1
        
        # Second connection - pool should be reused
        with db_connection.get_connection() as conn2:
            assert conn2 == mock_conn2
        
        # Pool should only be created once
        assert mock_pool_class.call_count == 1
        # But getconn should be called twice
        assert mock_pool.getconn.call_count == 2


def test_connection_fails_with_invalid_credentials(db_connection):
    """Error path: Connection fails gracefully with invalid credentials."""
    with patch('app.core.database.ConnectionPool') as mock_pool_class:
        mock_pool_class.side_effect = psycopg.OperationalError("authentication failed")
        
        with pytest.raises(psycopg.OperationalError):
            with db_connection.get_connection() as conn:
                pass


def test_connection_timeout_handled(db_connection):
    """Error path: Connection timeout is handled and logged."""
    with patch('app.core.database.ConnectionPool') as mock_pool_class:
        mock_pool = MagicMock()
        mock_pool.getconn.side_effect = psycopg.OperationalError("timeout")
        mock_pool_class.return_value = mock_pool
        
        with pytest.raises(ConnectionError) as exc_info:
            with db_connection.get_connection() as conn:
                pass
        
        assert "Failed to connect to database" in str(exc_info.value)


def test_execute_query_returns_results(db_connection):
    """Happy path: execute_query returns results as list of dictionaries."""
    with patch('app.core.database.ConnectionPool') as mock_pool_class:
        mock_pool = MagicMock()
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        
        # Mock query results
        mock_cursor.fetchall.return_value = [
            {"id": "1", "name": "Tank A"},
            {"id": "2", "name": "Tank B"}
        ]
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_pool.getconn.return_value = mock_conn
        mock_pool_class.return_value = mock_pool
        
        results = db_connection.execute_query("SELECT * FROM tanks")
        
        assert len(results) == 2
        assert results[0]["name"] == "Tank A"
        assert results[1]["name"] == "Tank B"
        mock_cursor.execute.assert_called_once_with("SELECT * FROM tanks")


def test_execute_query_returns_empty_list_for_no_results(db_connection):
    """Happy path: execute_query returns empty list when no results."""
    with patch('app.core.database.ConnectionPool') as mock_pool_class:
        mock_pool = MagicMock()
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        
        mock_cursor.fetchall.return_value = []
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_pool.getconn.return_value = mock_conn
        mock_pool_class.return_value = mock_pool
        
        results = db_connection.execute_query("SELECT * FROM tanks WHERE id = '999'")
        
        assert results == []


def test_connection_released_after_use(db_connection):
    """Integration: Connection is properly released back to pool after use."""
    with patch('app.core.database.ConnectionPool') as mock_pool_class:
        mock_pool = MagicMock()
        mock_conn = MagicMock()
        mock_pool.getconn.return_value = mock_conn
        mock_pool_class.return_value = mock_pool
        
        with db_connection.get_connection() as conn:
            pass
        
        # Connection should be returned to pool
        mock_pool.putconn.assert_called_once_with(mock_conn)


def test_connection_released_even_on_error(db_connection):
    """Integration: Connection is released even when error occurs."""
    with patch('app.core.database.ConnectionPool') as mock_pool_class:
        mock_pool = MagicMock()
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = psycopg.DatabaseError("query error")
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_pool.getconn.return_value = mock_conn
        mock_pool_class.return_value = mock_pool
        
        with pytest.raises(psycopg.DatabaseError):
            with db_connection.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("INVALID SQL")
        
        # Connection should still be returned to pool
        mock_pool.putconn.assert_called_once_with(mock_conn)


def test_get_db_returns_singleton(mock_settings):
    """Integration: get_db returns the same instance across calls."""
    db1 = get_db()
    db2 = get_db()
    
    assert db1 is db2
