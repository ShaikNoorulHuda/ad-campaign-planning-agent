"""Application configuration, loaded from environment / .env.

This is the single place provider choice, API keys, data paths, and agent
safety limits are configured. Nothing elsewhere reads os.environ directly.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    llm_provider: str = "mock"  # "mock" | "anthropic" | "azure_openai" | "ollama"

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-5"

    azure_openai_api_key: str | None = None
    azure_openai_endpoint: str | None = None
    azure_openai_deployment: str | None = None
    azure_openai_api_version: str = "2024-06-01"

    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "qwen2.5:7b"

    data_dir: str = "data"
    chroma_dir: str = "data/chroma"
    mlflow_tracking_uri: str = "data/mlruns"
    audit_log_dir: str = "data/audit"
    audience_parquet_path: str = "data/audience/aggregated.parquet"

    max_tool_calls: int = 12
    max_requests_per_session: int = 20
    max_tool_calls_per_session: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
