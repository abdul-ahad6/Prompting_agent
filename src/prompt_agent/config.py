"""Configuration management for Prompt Agent."""

import os
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Get project root directory (3 levels up from this file)
PROJECT_ROOT = Path(__file__).parent.parent.parent
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # OpenRouter API Configuration
    openrouter_api_key: str = Field(..., description="OpenRouter API key")
    openrouter_base_url: str = Field(
        default="https://openrouter.ai/api/v1",
        description="OpenRouter base URL",
    )

    # Model Configuration
    agent_model: str = Field(
        default="anthropic/claude-sonnet-4.5",
        description="Model used for main Parlant agent",
    )
    tool_model: str = Field(
        default="google/gemini-3-flash-preview",
        description="Model used for sub-agents and tools",
    )
    default_run_model: str = Field(
        default="anthropic/claude-sonnet-4.5",
        description="Default model for running the generated prompts",
    )

    # Optimization Settings
    max_iterations: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum number of optimization iterations",
    )
    convergence_threshold: float = Field(
        default=0.03,
        ge=0.0,
        le=1.0,
        description="Score improvement threshold for convergence (3%)",
    )

    # Server Configuration
    host: str = Field(default="127.0.0.1", description="Server host")
    port: int = Field(default=8000, ge=1, le=65535, description="Server port")

    # Logging
    log_level: str = Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)",
    )
    log_format: str = Field(
        default="json",
        description="Log format (json or text)",
    )

    # Rate Limiting
    max_retries: int = Field(default=3, ge=1, description="Max retry attempts for API calls")
    retry_delay: float = Field(
        default=1.0,
        ge=0.1,
        description="Initial retry delay in seconds (exponential backoff)",
    )
    rate_limit_per_minute: int = Field(
        default=60,
        ge=1,
        description="Maximum API calls per minute",
    )

    # Timeouts
    request_timeout: int = Field(
        default=120,
        ge=10,
        description="API request timeout in seconds",
    )


def get_settings() -> Settings:
    """Get application settings singleton."""
    return Settings()


# Global settings instance
settings = get_settings()
