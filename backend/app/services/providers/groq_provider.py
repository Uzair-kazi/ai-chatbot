"""Groq LLM provider implementation (OpenAI-compatible)."""

from .openai_provider import OpenAIProvider


class GroqProvider(OpenAIProvider):
    """Groq provider (uses OpenAI-compatible API)."""
    
    def __init__(self, api_key: str, base_url: str = "https://api.groq.com/openai/v1"):
        """Initialize Groq provider."""
        super().__init__(api_key=api_key, base_url=base_url)
        self.model = "llama-3.3-70b-versatile"
