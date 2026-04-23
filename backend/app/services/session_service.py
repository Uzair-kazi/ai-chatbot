"""Session management service for conversation history."""

import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, Any
import logging
from threading import Lock

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class SessionService:
    """Service for managing conversation sessions."""
    
    def __init__(self):
        """Initialize session service."""
        self.settings = get_settings()
        self.sessions: dict[str, dict[str, Any]] = {}
        self.lock = Lock()  # Thread-safe access to sessions
        self.max_messages = 10  # Keep last 10 messages per session
    
    def create_session(self) -> str:
        """
        Create a new session.
        
        Returns:
            session_id: Unique session identifier
        """
        session_id = str(uuid.uuid4())
        
        with self.lock:
            self.sessions[session_id] = {
                "id": session_id,
                "created_at": datetime.now(timezone.utc),
                "last_activity": datetime.now(timezone.utc),
                "messages": []
            }
        
        logger.info(f"Created new session: {session_id}")
        return session_id
    
    def add_message(self, session_id: str, role: str, content: str) -> bool:
        """
        Add a message to session history.
        
        Args:
            session_id: Session identifier
            role: Message role ("user" or "assistant")
            content: Message content
            
        Returns:
            True if message was added, False if session not found
        """
        with self.lock:
            if session_id not in self.sessions:
                logger.warning(f"Session not found: {session_id}")
                return False
            
            session = self.sessions[session_id]
            
            # Add message
            session["messages"].append({
                "role": role,
                "content": content,
                "timestamp": datetime.now(timezone.utc).isoformat()
            })
            
            # Keep only last N messages
            if len(session["messages"]) > self.max_messages:
                session["messages"] = session["messages"][-self.max_messages:]
            
            # Update last activity
            session["last_activity"] = datetime.now(timezone.utc)
        
        logger.info(f"Added {role} message to session {session_id}")
        return True
    
    def get_session(self, session_id: str) -> Optional[dict[str, Any]]:
        """
        Get session data.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Session data dictionary or None if not found/expired
        """
        with self.lock:
            if session_id not in self.sessions:
                logger.warning(f"Session not found: {session_id}")
                return None
            
            session = self.sessions[session_id]
            
            # Check if session is expired
            timeout_minutes = self.settings.session_timeout_minutes
            timeout_delta = timedelta(minutes=timeout_minutes)
            
            if datetime.now(timezone.utc) - session["last_activity"] > timeout_delta:
                logger.info(f"Session expired: {session_id}")
                del self.sessions[session_id]
                return None
            
            return session.copy()
    
    def get_conversation_history(self, session_id: str) -> list[dict[str, str]]:
        """
        Get conversation history for a session.
        
        Args:
            session_id: Session identifier
            
        Returns:
            List of messages [{"role": "user"|"assistant", "content": "..."}]
            Returns empty list if session not found
        """
        session = self.get_session(session_id)
        
        if not session:
            return []
        
        # Return messages without timestamps (for LLM context)
        return [
            {"role": msg["role"], "content": msg["content"]}
            for msg in session["messages"]
        ]
    
    def cleanup_expired_sessions(self) -> int:
        """
        Remove expired sessions.
        
        Returns:
            Number of sessions cleaned up
        """
        timeout_minutes = self.settings.session_timeout_minutes
        timeout_delta = timedelta(minutes=timeout_minutes)
        current_time = datetime.now(timezone.utc)
        
        expired_sessions = []
        
        with self.lock:
            for session_id, session in self.sessions.items():
                if current_time - session["last_activity"] > timeout_delta:
                    expired_sessions.append(session_id)
            
            for session_id in expired_sessions:
                del self.sessions[session_id]
        
        if expired_sessions:
            logger.info(f"Cleaned up {len(expired_sessions)} expired sessions")
        
        return len(expired_sessions)
    
    def delete_session(self, session_id: str) -> bool:
        """
        Delete a session.
        
        Args:
            session_id: Session identifier
            
        Returns:
            True if session was deleted, False if not found
        """
        with self.lock:
            if session_id in self.sessions:
                del self.sessions[session_id]
                logger.info(f"Deleted session: {session_id}")
                return True
            
            return False
    
    def get_active_session_count(self) -> int:
        """
        Get count of active sessions.
        
        Returns:
            Number of active sessions
        """
        with self.lock:
            return len(self.sessions)


# Global session service instance
_session_service: Optional[SessionService] = None


def get_session_service() -> SessionService:
    """Get or create the global session service instance."""
    global _session_service
    if _session_service is None:
        _session_service = SessionService()
    return _session_service
