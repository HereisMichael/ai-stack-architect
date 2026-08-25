from typing import Protocol
from uuid import UUID

from .project import Project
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
