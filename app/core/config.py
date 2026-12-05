from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from environment variables (and `.env` in development)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "TaskFlow API"
    environment: str = "development"
    # Injected at image build time by CI (git SHA); "dev" when running from source.
    app_version: str = "dev"
    database_url: str = "postgresql+psycopg://taskflow:taskflow@localhost:5432/taskflow"
    cors_origins: list[str] = []


@lru_cache
def get_settings() -> Settings:
    return Settings()
