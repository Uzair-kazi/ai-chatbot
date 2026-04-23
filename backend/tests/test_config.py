"""Tests for configuration management."""

import pytest
from pydantic import ValidationError
from app.core.config import Settings


def test_config_loads_with_all_required_variables(monkeypatch):
    """Happy path: Config loads successfully from environment with all required variables."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    
    settings = Settings()
    settings.validate_config()
    
    assert settings.database_url == "postgresql://user:pass@localhost/db"
    assert settings.llm_provider == "claude"
    assert settings.llm_api_key == "test-api-key"


def test_config_supports_claude_provider(monkeypatch):
    """Happy path: Config supports Claude as LLM provider."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    
    settings = Settings()
    settings.validate_config()
    
    assert settings.llm_provider == "claude"


def test_config_supports_openai_provider(monkeypatch):
    """Happy path: Config supports OpenAI as LLM provider."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    
    settings = Settings()
    settings.validate_config()
    
    assert settings.llm_provider == "openai"


def test_config_supports_deepseek_provider(monkeypatch):
    """Happy path: Config supports DeepSeek as LLM provider."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "deepseek")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    
    settings = Settings()
    settings.validate_config()
    
    assert settings.llm_provider == "deepseek"
    assert settings.llm_base_url == "https://api.deepseek.com"


def test_config_supports_groq_provider(monkeypatch):
    """Happy path: Config supports Groq as LLM provider."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    
    settings = Settings()
    settings.validate_config()
    
    assert settings.llm_provider == "groq"
    assert settings.llm_base_url == "https://api.groq.com/openai/v1"


def test_config_supports_gemini_provider(monkeypatch):
    """Happy path: Config supports Gemini as LLM provider."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    
    settings = Settings()
    settings.validate_config()
    
    assert settings.llm_provider == "gemini"


def test_config_raises_error_when_database_url_missing(monkeypatch):
    """Edge case: Config raises clear error when DATABASE_URL is missing."""
    # Clear all environment variables first
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    
    # Set only the non-database variables
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    
    # Create Settings without loading from .env file
    from app.core.config import Settings
    
    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)  # Don't load from .env file
    
    assert "database_url" in str(exc_info.value).lower()


def test_config_raises_error_when_llm_provider_missing(monkeypatch):
    """Edge case: Config raises clear error when LLM_PROVIDER is missing."""
    # Clear all environment variables first
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    
    # Set only the non-LLM variables
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    
    # Create Settings without loading from .env file
    from app.core.config import Settings
    
    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)  # Don't load from .env file
    
    assert "llm_provider" in str(exc_info.value).lower()


def test_config_raises_error_for_unsupported_llm_provider(monkeypatch):
    """Edge case: Config raises clear error when LLM_PROVIDER is unsupported."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "unsupported_provider")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    
    with pytest.raises(ValidationError) as exc_info:
        Settings()
    
    error_str = str(exc_info.value)
    assert "llm_provider" in error_str.lower()
    assert "unsupported_provider" in error_str.lower()


def test_config_uses_default_session_timeout(monkeypatch):
    """Edge case: Config uses sensible default for SESSION_TIMEOUT_MINUTES."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    
    settings = Settings()
    
    assert settings.session_timeout_minutes == 60


def test_config_allows_custom_session_timeout(monkeypatch):
    """Edge case: Config accepts custom SESSION_TIMEOUT_MINUTES."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    monkeypatch.setenv("SESSION_TIMEOUT_MINUTES", "120")
    
    settings = Settings()
    
    assert settings.session_timeout_minutes == 120
