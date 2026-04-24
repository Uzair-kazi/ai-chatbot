"""Session management service for conversation history."""

import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, Any
import logging
import psycopg

from app.core.config import get_settings
from app.core.database import get_app_db

logger = logging.getLogger(__name__)


class SessionService:
    """Service for managing conversation sessions with database persistence."""
    
    def __init__(self):
        """Initialize session service."""
        self.settings = get_settings()
        self.db = get_app_db()
        self.max_messages = 10  # Keep last 10 messages per session
    
    def create_session(self) -> str:
        """
        Create a new session.
        
        Returns:
            session_id: Unique session identifier
        """
        session_id = str(uuid.uuid4())
        timeout_minutes = self.settings.session_timeout_minutes
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=timeout_minutes)
        
        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO chat_sessions (id, created_at, last_activity, expires_at)
                        VALUES (%s, %s, %s, %s)
                        """,
                        (session_id, datetime.now(timezone.utc), datetime.now(timezone.utc), expires_at)
                    )
                    conn.commit()
            
            logger.info(f"Created new session: {session_id}")
            return session_id
        except Exception as e:
            logger.error(f"Failed to create session: {e}")
            raise
    
    def add_message(self, session_id: str, role: str, content: str, sql_query: Optional[str] = None, row_count: Optional[int] = None) -> bool:
        """
        Add a message to session history.
        
        Args:
            session_id: Session identifier
            role: Message role ("user" or "assistant")
            content: Message content
            sql_query: Optional SQL query executed (for audit only)
            row_count: Optional number of rows returned by query
            
        Returns:
            True if message was added, False if session not found
        """
        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    # Insert message atomically - foreign key constraint ensures session exists
                    # This eliminates race condition between session check and insert
                    try:
                        cur.execute(
                            """
                            INSERT INTO chat_messages (session_id, role, content, sql_query, row_count)
                            SELECT %s, %s, %s, %s, %s
                            WHERE EXISTS (
                                SELECT 1 FROM chat_sessions 
                                WHERE id = %s AND expires_at > %s
                            )
                            RETURNING id
                            """,
                            (session_id, role, content, sql_query, row_count, session_id, datetime.now(timezone.utc))
                        )
                        result = cur.fetchone()
                        if not result:
                            logger.warning(f"Session not found or expired: {session_id}")
                            return False
                    except psycopg.IntegrityError:
                        logger.warning(f"Session not found: {session_id}")
                        return False
                    
                    # Keep newest N messages, delete older ones beyond limit
                    cur.execute(
                        """
                        DELETE FROM chat_messages
                        WHERE id IN (
                            SELECT id FROM chat_messages
                            WHERE session_id = %s
                            ORDER BY created_at DESC
                            OFFSET %s
                        )
                        """,
                        (session_id, self.max_messages)
                    )
                    
                    # Update last activity and extend expiration
                    timeout_minutes = self.settings.session_timeout_minutes
                    new_expires_at = datetime.now(timezone.utc) + timedelta(minutes=timeout_minutes)
                    cur.execute(
                        """
                        UPDATE chat_sessions
                        SET last_activity = %s, expires_at = %s
                        WHERE id = %s
                        """,
                        (datetime.now(timezone.utc), new_expires_at, session_id)
                    )
                    
                    conn.commit()
            
            logger.info(f"Added {role} message to session {session_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to add message to session {session_id}: {e}")
            raise
    
    def get_session(self, session_id: str) -> Optional[dict[str, Any]]:
        """
        Get session data.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Session data dictionary or None if not found/expired
        """
        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    # Get session if not expired
                    cur.execute(
                        """
                        SELECT id, created_at, last_activity, expires_at
                        FROM chat_sessions
                        WHERE id = %s AND expires_at > %s
                        """,
                        (session_id, datetime.now(timezone.utc))
                    )
                    session = cur.fetchone()
                    
                    if not session:
                        logger.warning(f"Session not found or expired: {session_id}")
                        # Clean up expired session if it exists
                        cur.execute(
                            "DELETE FROM chat_sessions WHERE id = %s AND expires_at <= %s",
                            (session_id, datetime.now(timezone.utc))
                        )
                        conn.commit()
                        return None
                    
                    # Update last activity and extend expiration
                    timeout_minutes = self.settings.session_timeout_minutes
                    new_expires_at = datetime.now(timezone.utc) + timedelta(minutes=timeout_minutes)
                    cur.execute(
                        """
                        UPDATE chat_sessions
                        SET last_activity = %s, expires_at = %s
                        WHERE id = %s
                        """,
                        (datetime.now(timezone.utc), new_expires_at, session_id)
                    )
                    conn.commit()
                    
                    return dict(session)
        except Exception as e:
            logger.error(f"Failed to get session {session_id}: {e}")
            raise
    
    def get_conversation_history(self, session_id: str) -> list[dict[str, str]]:
        """
        Get conversation history for a session.
        
        Args:
            session_id: Session identifier
            
        Returns:
            List of messages [{"role": "user"|"assistant", "content": "..."}]
            Returns empty list if session not found
        """
        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    # Check if session exists and is not expired
                    cur.execute(
                        "SELECT id FROM chat_sessions WHERE id = %s AND expires_at > %s",
                        (session_id, datetime.now(timezone.utc))
                    )
                    if not cur.fetchone():
                        return []
                    
                    # Get messages in chronological order
                    cur.execute(
                        """
                        SELECT role, content, created_at
                        FROM chat_messages
                        WHERE session_id = %s
                        ORDER BY created_at ASC
                        LIMIT %s
                        """,
                        (session_id, self.max_messages)
                    )
                    messages = cur.fetchall()
                    
                    # Return messages without timestamps (for LLM context)
                    return [
                        {
                            "role": msg["role"],
                            "content": msg["content"]
                        }
                        for msg in messages
                    ]
        except Exception as e:
            logger.error(f"Failed to get conversation history for session {session_id}: {e}")
            return []
    
    def cleanup_expired_sessions(self) -> int:
        """
        Remove expired sessions.
        
        Returns:
            Number of sessions cleaned up
        """
        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "DELETE FROM chat_sessions WHERE expires_at < %s",
                        (datetime.now(timezone.utc),)
                    )
                    deleted_count = cur.rowcount
                    conn.commit()
            
            if deleted_count > 0:
                logger.info(f"Cleaned up {deleted_count} expired sessions")
            
            return deleted_count
        except Exception as e:
            logger.error(f"Failed to cleanup expired sessions: {e}")
            raise
    
    def delete_session(self, session_id: str) -> bool:
        """
        Delete a session.
        
        Args:
            session_id: Session identifier
            
        Returns:
            True if session was deleted, False if not found
        """
        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "DELETE FROM chat_sessions WHERE id = %s",
                        (session_id,)
                    )
                    deleted = cur.rowcount > 0
                    conn.commit()
            
            if deleted:
                logger.info(f"Deleted session: {session_id}")
            
            return deleted
        except Exception as e:
            logger.error(f"Failed to delete session {session_id}: {e}")
            raise
    
    def get_active_session_count(self) -> int:
        """
        Get count of active sessions.
        
        Returns:
            Number of active sessions
        """
        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT COUNT(*) as count FROM chat_sessions WHERE expires_at > %s",
                        (datetime.now(timezone.utc),)
                    )
                    result = cur.fetchone()
                    return result["count"] if result else 0
        except Exception as e:
            logger.error(f"Failed to get active session count: {e}")
            return 0


# Global session service instance
_session_service: Optional[SessionService] = None


def get_session_service() -> SessionService:
    """Get or create the global session service instance."""
    global _session_service
    if _session_service is None:
        _session_service = SessionService()
    return _session_service
