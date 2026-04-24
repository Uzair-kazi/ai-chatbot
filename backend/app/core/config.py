"""Application configuration management."""

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal, Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Database
    database_url: str
    app_database_url: str  # Database connection for app user (session writes)
    
    # LLM Provider
    llm_provider: Literal["claude", "openai", "deepseek", "groq", "gemini"]
    llm_api_key: str
    
    # Optional: Base URL for OpenAI-compatible providers (DeepSeek, Groq)
    llm_base_url: Optional[str] = None
    
    # Session Management
    session_timeout_minutes: int = 60
    
    # Query Configuration
    query_timeout_seconds: int = 30
    max_result_rows: int = 100
    
    # JWT Authentication
    jwt_secret_key: str
    
    # Rate Limiting
    rate_limit_service_rpm: int = 500
    rate_limit_user_rpm: int = 50
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    def validate_config(self) -> None:
        """Validate configuration values."""
        supported_providers = ["claude", "openai", "deepseek", "groq", "gemini"]
        if self.llm_provider not in supported_providers:
            raise ValueError(
                f"Unsupported LLM_PROVIDER: {self.llm_provider}. "
                f"Must be one of: {', '.join(supported_providers)}"
            )
        
        if not self.llm_api_key or self.llm_api_key == "your_api_key_here":
            raise ValueError(
                "LLM_API_KEY must be set to a valid API key"
            )
        
        if not self.database_url:
            raise ValueError("DATABASE_URL must be set")
        
        if not self.app_database_url:
            raise ValueError("APP_DATABASE_URL must be set")
        
        # Validate JWT configuration
        if not self.jwt_secret_key or self.jwt_secret_key.strip() == "":
            raise ValueError("JWT_SECRET_KEY must be set and non-empty")
        
        # Validate rate limiting configuration
        if self.rate_limit_service_rpm <= 0:
            raise ValueError("RATE_LIMIT_SERVICE_RPM must be a positive integer")
        
        if self.rate_limit_user_rpm <= 0:
            raise ValueError("RATE_LIMIT_USER_RPM must be a positive integer")
        
        # Set default base URLs for OpenAI-compatible providers
        if self.llm_provider == "deepseek" and not self.llm_base_url:
            self.llm_base_url = "https://api.deepseek.com"
        elif self.llm_provider == "groq" and not self.llm_base_url:
            self.llm_base_url = "https://api.groq.com/openai/v1"


# Global settings instance - will be initialized when needed
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get or create the global settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
        _settings.validate_config()
    return _settings
