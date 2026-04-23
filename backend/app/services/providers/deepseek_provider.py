"""DeepSeek LLM provider implementation (OpenAI-compatible)."""

from .openai_provider import OpenAIProvider


class DeepSeekProvider(OpenAIProvider):
    """DeepSeek provider (uses OpenAI-compatible API)."""
    
    def __init__(self, api_key: str, base_url: str = "https://api.deepseek.com"):
        """Initialize DeepSeek provider."""
        super().__init__(api_key=api_key, base_url=base_url)
        self.model = "deepseek-chat"
