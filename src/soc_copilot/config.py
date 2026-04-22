from __future__ import annotations
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    db_url: str = "sqlite+aiosqlite:///./data/soc_copilot.db"
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    gemini_api_key: str = ""
    groq_api_key: str = ""
    detection_forge_url: str = "http://localhost:8000"
    port: int = 7003


def get_settings() -> Settings:
    return Settings()
