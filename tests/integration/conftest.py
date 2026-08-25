from collections.abc import AsyncIterator, Iterator

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from testcontainers.postgres import PostgresContainer

from ai_stack_persistence import Database


@pytest.fixture(scope="session")
def migrated_database_url() -> Iterator[str]:
    with PostgresContainer("pgvector/pgvector:pg16", driver="psycopg") as postgres:
        sync_url = postgres.get_connection_url()
        config = Config("packages/persistence/alembic.ini")
        config.set_main_option("sqlalchemy.url", sync_url)
        command.upgrade(config, "head")
        yield postgres.get_connection_url(driver="asyncpg")


@pytest_asyncio.fixture
async def database(migrated_database_url: str) -> AsyncIterator[Database]:
    database = Database(migrated_database_url)
    yield database
    await database.dispose()
