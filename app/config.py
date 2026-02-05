"""Configuration settings for the LangFlow webhook agent."""

import os
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # API Configuration
    app_name: str = "LangFlow Webhook Agent"
    app_version: str = "0.1.0"
    debug: bool = False

    # Server Configuration
    host: str = "0.0.0.0"
    port: int = 8000

    # LangFlow Configuration
    langflow_api_url: str = ""
    langflow_api_key: str = ""
    langflow_flow_id: str = ""

    # OpenAI Configuration (for direct LangChain usage)
    openai_api_key: str = ""
    openai_model: str = "gpt-3.5-turbo"

    # Webhook Security
    webhook_secret: str = ""

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
