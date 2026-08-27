from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai_stack_domain import (
    AgentRun,
    Project,
    ProjectRepository,
    RunRepository,
)

from .mappers import project_from_row, project_to_row, run_from_row, run_to_row
from .models import AgentRunRow, ProjectRow


class SqlAlchemyProjectRepository(ProjectRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, project: Project) -> None:
        self._session.add(project_to_row(project))
        # The domain keeps Project and AgentRun independent from ORM relationships.
        # Flush the parent key while retaining the caller-owned transaction so a run
        # can safely be added and committed atomically in the same unit of work.
        await self._session.flush()

    async def get(self, project_id: UUID, *, tenant_id: str) -> Project | None:
        row = await self._session.scalar(
            select(ProjectRow).where(
                ProjectRow.project_id == project_id,
                ProjectRow.tenant_id == tenant_id,
            )
        )
        return None if row is None else project_from_row(row)


class SqlAlchemyRunRepository(RunRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, run: AgentRun) -> None:
        self._session.add(run_to_row(run))

    async def get(self, run_id: UUID, *, tenant_id: str) -> AgentRun | None:
        row = await self._session.scalar(
            select(AgentRunRow).where(
                AgentRunRow.run_id == run_id,
                AgentRunRow.tenant_id == tenant_id,
            )
        )
        return None if row is None else run_from_row(row)
