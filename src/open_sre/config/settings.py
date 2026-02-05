"""Application settings loaded from environment variables."""

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application-wide settings loaded from environment."""

    llm_api_base: str = Field(
        default="https://api.openai.com/v1",
        description="Base URL for the LLM API",
    )
    llm_api_key: str | None = Field(
        default=None,
        description="API key for LLM provider",
    )
    default_model: str = Field(
        default="gpt-4",
        description="Default LLM model to use",
    )
    
    # Storage settings
    storage_type: str = Field(
        default="sqlite",
        description="Storage backend type: 'sqlite', 'memory'",
    )
    storage_path: str = Field(
        default="./data/chat.db",
        description="Path to SQLite database file (for sqlite storage)",
    )

    model_config = {
        "env_prefix": "OPEN_SRE_",
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }


# Global settings instance
settings = Settings()
