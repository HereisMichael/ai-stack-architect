from types import TracebackType
from uuid import UUID

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

from ai_stack_domain import (
    CheckpointMatch,
    CheckpointMatchStatus,
    CheckpointOutcome,
)


def _strict_serializer() -> JsonPlusSerializer:
    return JsonPlusSerializer(allowed_msgpack_modules=None)


async def setup_postgres_checkpointer(database_url: str) -> None:
    async with AsyncPostgresSaver.from_conn_string(
        database_url,
        serde=_strict_serializer(),
    ) as checkpointer:
        await checkpointer.setup()


class PostgresCheckpointStore:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url
        self._context = None
        self._checkpointer: AsyncPostgresSaver | None = None

    async def __aenter__(self) -> "PostgresCheckpointStore":
        if self._context is not None:
            raise RuntimeError("checkpoint store is already open")
        self._context = AsyncPostgresSaver.from_conn_string(
            self._database_url,
            serde=_strict_serializer(),
        )
        self._checkpointer = await self._context.__aenter__()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool | None:
        if self._context is None:
            return None
        context = self._context
        self._context = None
        self._checkpointer = None
        return await context.__aexit__(exc_type, exc_value, traceback)

    @property
    def checkpointer(self) -> AsyncPostgresSaver:
        if self._checkpointer is None:
            raise RuntimeError("checkpoint store is not open")
        return self._checkpointer

    async def match_latest(
        self,
        *,
        run_id: UUID,
        command_id: UUID,
        target_run_version: int,
    ) -> CheckpointMatch:
        stored = await self.checkpointer.aget_tuple(
            {
                "configurable": {
                    "thread_id": str(run_id),
                    "checkpoint_ns": "",
                }
            }
        )
        if stored is None:
            return CheckpointMatch(status=CheckpointMatchStatus.MISSING)
        try:
            outcome = CheckpointOutcome(
                command_id=UUID(str(stored.metadata["command_id"])),
                checkpoint_id=str(stored.checkpoint["id"]),
                base_run_version=int(stored.metadata["base_run_version"]),
                target_run_version=int(stored.metadata["target_run_version"]),
                target_requirement_version_id=UUID(
                    str(stored.metadata["target_requirement_version_id"])
                ),
                policy_version=str(stored.metadata["policy_version"]),
            )
        except (KeyError, TypeError, ValueError):
            return CheckpointMatch(
                status=CheckpointMatchStatus.INVALID_METADATA
            )
        if outcome.command_id != command_id:
            return CheckpointMatch(
                status=CheckpointMatchStatus.COMMAND_MISMATCH
            )
        if outcome.target_run_version != target_run_version:
            return CheckpointMatch(
                status=CheckpointMatchStatus.TARGET_VERSION_MISMATCH
            )
        return CheckpointMatch(
            status=CheckpointMatchStatus.MATCHED,
            outcome=outcome,
        )
