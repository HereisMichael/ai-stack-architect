from pydantic import AnyUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = (
        "postgresql+asyncpg://architect:architect@localhost:5432/architect"
    )
    redis_url: str = "redis://localhost:6379/0"
    web_origin: AnyUrl = "http://localhost:3000"
