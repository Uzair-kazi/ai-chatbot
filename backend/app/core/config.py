"""Application configuration management."""

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal, Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Database
    database_url: str
    
    # LLM Provider
    llm_provider: Literal["claude", "openai"]
    llm_api_key: str
    
    # Session Management
    session_timeout_minutes: int = 60
    
    # Query Configuration
    query_timeout_seconds: int = 30
    max_result_rows: int = 100
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    def validate_config(self) -> None:
        """Validate configuration values."""
        if self.llm_provider not in ["claude", "openai"]:
            raise ValueError(
                f"Unsupported LLM_PROVIDER: {self.llm_provider}. "
                "Must be 'claude' or 'openai'"
            )
        
        if not self.llm_api_key or self.llm_api_key == "your_api_key_here":
            raise ValueError(
                "LLM_API_KEY must be set to a valid API key"
            )
        
        if not self.database_url:
            raise ValueError("DATABASE_URL must be set")


# Global settings instance - will be initialized when needed
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get or create the global settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
        _settings.validate_config()
    return _settings
