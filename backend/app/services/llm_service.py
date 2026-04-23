"""LLM service for generating SQL from natural language."""

from typing import Any
import logging

from app.core.config import get_settings
from .providers import (
    LLMProvider,
    ClaudeProvider,
    OpenAIProvider,
    DeepSeekProvider,
    GroqProvider,
    GeminiProvider
)

logger = logging.getLogger(__name__)


class LLMService:
    """Service for interacting with LLM providers."""
    
    def __init__(self):
        """Initialize LLM service with configured provider."""
        self.settings = get_settings()
        self.provider = self._create_provider()
    
    def _create_provider(self) -> LLMProvider:
        """Create the appropriate LLM provider based on configuration."""
        provider_name = self.settings.llm_provider
        api_key = self.settings.llm_api_key
        base_url = self.settings.llm_base_url
        
        if provider_name == "claude":
            logger.info("Initializing Claude provider")
            return ClaudeProvider(api_key=api_key)
        
        elif provider_name == "openai":
            logger.info("Initializing OpenAI provider")
            return OpenAIProvider(api_key=api_key, base_url=base_url)
        
        elif provider_name == "deepseek":
            logger.info("Initializing DeepSeek provider")
            return DeepSeekProvider(api_key=api_key, base_url=base_url or "https://api.deepseek.com")
        
        elif provider_name == "groq":
            logger.info("Initializing Groq provider")
            return GroqProvider(api_key=api_key, base_url=base_url or "https://api.groq.com/openai/v1")
        
        elif provider_name == "gemini":
            logger.info("Initializing Gemini provider")
            return GeminiProvider(api_key=api_key)
        
        else:
            raise ValueError(
                f"Unsupported LLM provider: {provider_name}. "
                f"Supported providers: claude, openai, deepseek, groq, gemini"
            )
    
    def generate_sql_from_question(
        self,
        user_question: str,
        conversation_history: list[dict[str, str]] = None
    ) -> dict[str, Any]:
        """
        Generate SQL query from natural language question.
        
        Args:
            user_question: User's natural language question
            conversation_history: Optional list of previous messages
            
        Returns:
            Dictionary with:
                - success: bool
                - sql: generated SQL query (if successful)
                - explanation: explanation of the query (if successful)
                - error: error message (if failed)
                - needs_clarification: bool
                - clarification_message: message to user (if needs clarification)
        """
        if conversation_history is None:
            conversation_history = []
        
        logger.info(f"Generating SQL for question: {user_question[:100]}...")
        
        result = self.provider.generate_sql(user_question, conversation_history)
        
        if result.get("success") and result.get("sql"):
            logger.info(f"Successfully generated SQL: {result['sql'][:100]}...")
        elif result.get("needs_clarification"):
            logger.info("LLM requested clarification")
        else:
            logger.warning(f"Failed to generate SQL: {result.get('error')}")
        
        return result
    
    def format_query_results(
        self,
        user_question: str,
        query_results: list[dict[str, Any]]
    ) -> dict[str, Any]:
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
        logger.info(f"Formatting {len(query_results)} results for question: {user_question[:100]}...")
        
        result = self.provider.format_response(user_question, query_results)
        
        if result.get("success"):
            logger.info("Successfully formatted response")
        else:
            logger.warning(f"Failed to format response: {result.get('error')}")
        
        return result


def get_llm_service() -> LLMService:
    """Get or create the global LLM service instance."""
    return LLMService()
