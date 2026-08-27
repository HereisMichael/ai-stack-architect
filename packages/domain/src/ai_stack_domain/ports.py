from typing import Protocol
from uuid import UUID

from .context import PhaseOneContext
from .journal import (
    CheckpointOutcome,
    RunError,
    TransitionCommand,
    TransitionCommit,
)
from .project import Project
from .requirement import RequirementSpec
from .run import AgentRun


class ProjectRepository(Protocol):
    async def add(self, project: Project) -> None:
        raise NotImplementedError

    async def get(self, project_id: UUID, *, tenant_id: str) -> Project | None:
        raise NotImplementedError


class RunRepository(Protocol):
    async def add(self, run: AgentRun) -> None:
        raise NotImplementedError

    async def get(self, run_id: UUID, *, tenant_id: str) -> AgentRun | None:
        raise NotImplementedError


class RequirementRepository(Protocol):
    async def get(
        self,
        requirement_version_id: UUID,
        *,
        tenant_id: str,
    ) -> RequirementSpec | None:
        raise NotImplementedError

    async def list_for_project(
        self,
        project_id: UUID,
        *,
        tenant_id: str,
    ) -> tuple[RequirementSpec, ...]:
        raise NotImplementedError

    async def get_for_run(
        self,
        run_id: UUID,
        *,
        tenant_id: str,
    ) -> RequirementSpec | None:
        raise NotImplementedError


class PhaseOneUnitOfWork(Protocol):
    async def begin_command(
        self,
        command: TransitionCommand,
    ) -> TransitionCommand:
        raise NotImplementedError

    async def mark_checkpointed(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        outcome: CheckpointOutcome,
    ) -> TransitionCommand:
        raise NotImplementedError

    async def commit_transition(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        transition: TransitionCommit,
    ) -> TransitionCommand:
        raise NotImplementedError

    async def fail_command(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        command_id: UUID,
        code: str,
        details: dict[str, object],
    ) -> TransitionCommand:
        raise NotImplementedError

    async def record_error(self, error: RunError) -> None:
        raise NotImplementedError


class PhaseOneContextReader(Protocol):
    async def load(
        self,
        run_id: UUID,
        *,
        tenant_id: str,
    ) -> PhaseOneContext | None:
        raise NotImplementedError
