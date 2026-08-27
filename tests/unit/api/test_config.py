import pytest
from pydantic import ValidationError

from ai_stack_api.config import Settings


def test_checkpoint_database_url_is_explicit_and_uses_psycopg_format() -> None:
    assert Settings(_env_file=None).checkpoint_database_url is None
    assert Settings(
        _env_file=None,
        checkpoint_database_url="postgresql://user:pass@db:5432/app",
    ).checkpoint_database_url == "postgresql://user:pass@db:5432/app"

    with pytest.raises(ValidationError, match="pure psycopg"):
        Settings(
            _env_file=None,
            checkpoint_database_url=(
                "postgresql+asyncpg://user:pass@db:5432/app"
            ),
        )
