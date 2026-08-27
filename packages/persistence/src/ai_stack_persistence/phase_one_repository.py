from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai_stack_domain import RequirementSpec

from .mappers import requirement_from_row
from .models import AgentRunRow, ClarifyingQuestionRow, RequirementVersionRow


class SqlAlchemyRequirementRepository:
    """Read-only projection; requirement history is appended only by the UoW."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(
        self,
        requirement_version_id: UUID,
        *,
        tenant_id: str,
    ) -> RequirementSpec | None:
        row = await self._session.scalar(
            select(RequirementVersionRow).where(
                RequirementVersionRow.requirement_version_id
                == requirement_version_id,
                RequirementVersionRow.tenant_id == tenant_id,
            )
        )
        if row is None:
            return None
        questions = await self._questions_for([row.requirement_version_id])
        return requirement_from_row(row, questions[row.requirement_version_id])

    async def list_for_project(
        self,
        project_id: UUID,
        *,
        tenant_id: str,
    ) -> tuple[RequirementSpec, ...]:
        rows = tuple(
            (
                await self._session.scalars(
                    select(RequirementVersionRow)
                    .where(
                        RequirementVersionRow.project_id == project_id,
                        RequirementVersionRow.tenant_id == tenant_id,
                    )
                    .order_by(RequirementVersionRow.version)
                )
            ).all()
        )
        questions = await self._questions_for(
            [row.requirement_version_id for row in rows]
        )
        return tuple(
            requirement_from_row(row, questions[row.requirement_version_id])
            for row in rows
        )

    async def get_for_run(
        self,
        run_id: UUID,
        *,
        tenant_id: str,
    ) -> RequirementSpec | None:
        requirement_id = await self._session.scalar(
            select(AgentRunRow.requirement_version_id).where(
                AgentRunRow.run_id == run_id,
                AgentRunRow.tenant_id == tenant_id,
            )
        )
        if requirement_id is None:
            return None
        return await self.get(requirement_id, tenant_id=tenant_id)

    async def _questions_for(
        self,
        requirement_ids: list[UUID],
    ) -> dict[UUID, list[ClarifyingQuestionRow]]:
        grouped = {requirement_id: [] for requirement_id in requirement_ids}
        if not requirement_ids:
            return grouped
        rows = (
            await self._session.scalars(
                select(ClarifyingQuestionRow)
                .where(
                    ClarifyingQuestionRow.requirement_version_id.in_(
                        requirement_ids
                    )
                )
                .order_by(
                    ClarifyingQuestionRow.requirement_version_id,
                    ClarifyingQuestionRow.position,
                )
            )
        ).all()
        for row in rows:
            grouped[row.requirement_version_id].append(row)
        return grouped
