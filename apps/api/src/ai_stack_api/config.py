from pydantic import AnyUrl, field_validator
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
    checkpoint_database_url: str | None = None
    redis_url: str = "redis://localhost:6379/0"
    web_origin: AnyUrl = "http://localhost:3000"
    phase_one_policy_version: str = "phase1-v1"

    @field_validator("checkpoint_database_url")
    @classmethod
    def validate_checkpoint_database_url(cls, value: str | None) -> str | None:
        if value is not None and not value.startswith(
            ("postgresql://", "postgres://")
        ):
            raise ValueError("checkpoint URL must use a pure psycopg URI")
        return value
