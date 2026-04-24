"""Database connection management."""

import psycopg
from psycopg_pool import ConnectionPool
from psycopg.rows import dict_row
from contextlib import contextmanager
from typing import Generator, Any
import logging

from .config import get_settings

logger = logging.getLogger(__name__)


class DatabaseConnection:
    """Manages PostgreSQL database connections with connection pooling."""
    
    def __init__(self, connection_url: str):
        """
        Initialize database connection manager.
        
        Args:
            connection_url: PostgreSQL connection string
        """
        self.connection_url = connection_url
        self._pool = None
    
    def _get_pool(self):
        """Get or create connection pool."""
        if self._pool is None:
            try:
                self._pool = ConnectionPool(
                    conninfo=self.connection_url,
                    min_size=1,
                    max_size=10,
                    timeout=30,
                    kwargs={"row_factory": dict_row}
                )
                logger.info("Database connection pool created successfully")
            except Exception as e:
                logger.error(f"Failed to create database connection pool: {e}")
                raise
        return self._pool
    
    @contextmanager
    def get_connection(self) -> Generator[psycopg.Connection, None, None]:
        """
        Context manager for database connections.
        
        Yields:
            psycopg.Connection: Database connection with dict_row factory
            
        Example:
            with db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT * FROM table")
                    results = cur.fetchall()
        """
        pool = self._get_pool()
        conn = None
        try:
            conn = pool.getconn()
            yield conn
        except psycopg.OperationalError as e:
            logger.error(f"Database connection error: {e}")
            raise ConnectionError(f"Failed to connect to database: {e}")
        except psycopg.DatabaseError as e:
            logger.error(f"Database error: {e}")
            raise
        finally:
            if conn:
                pool.putconn(conn)
    
    def execute_query(self, query: str) -> list[dict[str, Any]]:
        """
        Execute a SELECT query and return results as list of dictionaries.
        
        Args:
            query: SQL SELECT query to execute
            
        Returns:
            List of dictionaries with column names as keys
            
        Raises:
            ConnectionError: If database connection fails
            psycopg.DatabaseError: If query execution fails
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query)
                results = cur.fetchall()
                return results
    
    def test_connection(self) -> bool:
        """
        Test database connection.
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    result = cur.fetchone()
                    return result is not None
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False
    
    def close(self):
        """Close the connection pool."""
        if self._pool:
            self._pool.close()
            self._pool = None
            logger.info("Database connection pool closed")


# Global database connection instances
_db_connection: DatabaseConnection | None = None
_app_db_connection: DatabaseConnection | None = None


def get_db() -> DatabaseConnection:
    """Get or create the global database connection instance for readonly user."""
    global _db_connection
    if _db_connection is None:
        settings = get_settings()
        _db_connection = DatabaseConnection(settings.database_url)
    return _db_connection


def get_app_db() -> DatabaseConnection:
    """Get or create the global database connection instance for app user."""
    global _app_db_connection
    if _app_db_connection is None:
        settings = get_settings()
        _app_db_connection = DatabaseConnection(settings.app_database_url)
    return _app_db_connection
