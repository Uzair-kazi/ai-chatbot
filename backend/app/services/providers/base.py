"""Base LLM provider interface."""

from abc import ABC, abstractmethod
from typing import Any


class LLMProvider(ABC):
    """Abstract base class for LLM providers."""
    
    @abstractmethod
    def generate_sql(self, user_question: str, conversation_history: list[dict[str, str]]) -> dict[str, Any]:
        """
        Generate SQL query from natural language question.
        
        Args:
            user_question: User's natural language question
            conversation_history: List of previous messages [{"role": "user"|"assistant", "content": "..."}]
            
        Returns:
            Dictionary with:
                - success: bool
                - sql: generated SQL query (if successful)
                - error: error message (if failed)
                - needs_clarification: bool indicating if question is ambiguous
                - clarification_message: message to user (if needs_clarification)
        """
        pass
    
    @abstractmethod
    def format_response(self, user_question: str, query_results: list[dict[str, Any]]) -> dict[str, Any]:
        """
        Format query results into natural language response.
        
        Args:
            user_question: Original user question
            query_results: List of dictionaries from database query
            
        Returns:
            Dictionary with:
                - success: bool
                - response: formatted natural language response (if successful)
                - error: error message (if failed)
        """
        pass
