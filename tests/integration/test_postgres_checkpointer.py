import asyncio
import sys
from inspect import getsource
from typing import cast
from uuid import uuid4

import pytest
from langgraph.checkpoint.base import CheckpointMetadata, empty_checkpoint

from ai_stack_domain import CheckpointMatchStatus
from ai_stack_persistence import checkpoints
from ai_stack_persistence.checkpoints import (
    PostgresCheckpointStore,
    setup_postgres_checkpointer,
)


@pytest.fixture(scope="module")
def event_loop_policy():
    if sys.platform == "win32":
        return asyncio.WindowsSelectorEventLoopPolicy()
    return asyncio.DefaultEventLoopPolicy()


def psycopg_url(database_url: str) -> str:
    return database_url.replace("postgresql+asyncpg://", "postgresql://")


@pytest.mark.integration
async def test_checkpoint_survives_store_reconstruction_with_metadata(
    migrated_database_url: str,
) -> None:
    database_url = psycopg_url(migrated_database_url)
    run_id = uuid4()
    command_id = uuid4()
    config = {
        "configurable": {
            "thread_id": str(run_id),
            "checkpoint_ns": "",
        }
    }
    metadata = cast(
        CheckpointMetadata,
        {
            "source": "update",
            "step": 1,
            "parents": {},
            "command_id": str(command_id),
            "base_run_version": 3,
            "target_run_version": 4,
            "policy_version": "phase1-v1",
            "target_requirement_version_id": str(uuid4()),
        },
    )
    await setup_postgres_checkpointer(database_url)
    await setup_postgres_checkpointer(database_url)

    first_store = PostgresCheckpointStore(database_url)
    async with first_store:
        await first_store.checkpointer.aput(
            config,
            empty_checkpoint(),
            metadata,
            {},
        )

    reconstructed_store = PostgresCheckpointStore(database_url)
    async with reconstructed_store:
        match = await reconstructed_store.match_latest(
            run_id=run_id,
            command_id=command_id,
            target_run_version=4,
        )

    assert match.status is CheckpointMatchStatus.MATCHED
    assert match.outcome is not None
    assert match.outcome.command_id == command_id
    assert match.outcome.base_run_version == 3
    assert match.outcome.target_run_version == 4
    assert match.outcome.policy_version == "phase1-v1"


@pytest.mark.integration
async def test_checkpoint_mismatch_returns_domain_results(
    migrated_database_url: str,
) -> None:
    database_url = psycopg_url(migrated_database_url)
    run_id = uuid4()
    command_id = uuid4()
    await setup_postgres_checkpointer(database_url)
    async with PostgresCheckpointStore(database_url) as store:
        missing = await store.match_latest(
            run_id=uuid4(),
            command_id=command_id,
            target_run_version=2,
        )
        await store.checkpointer.aput(
            {
                "configurable": {
                    "thread_id": str(run_id),
                    "checkpoint_ns": "",
                }
            },
            empty_checkpoint(),
            cast(
                CheckpointMetadata,
                {
                    "command_id": str(command_id),
                    "base_run_version": 1,
                    "target_run_version": 2,
                    "policy_version": "phase1-v1",
                    "target_requirement_version_id": str(uuid4()),
                },
            ),
            {},
        )
        wrong_command = await store.match_latest(
            run_id=run_id,
            command_id=uuid4(),
            target_run_version=2,
        )
        wrong_target = await store.match_latest(
            run_id=run_id,
            command_id=command_id,
            target_run_version=99,
        )

    assert missing.status is CheckpointMatchStatus.MISSING
    assert wrong_command.status is CheckpointMatchStatus.COMMAND_MISMATCH
    assert wrong_target.status is CheckpointMatchStatus.TARGET_VERSION_MISMATCH
    assert missing.outcome is wrong_command.outcome is wrong_target.outcome is None


@pytest.mark.integration
def test_checkpoint_adapter_does_not_write_official_tables_with_business_sql() -> None:
    source = getsource(checkpoints)

    assert "INSERT INTO checkpoints" not in source
    assert "UPDATE checkpoints" not in source
    assert "DELETE FROM checkpoints" not in source
