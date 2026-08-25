from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ai_stack_domain import ProjectRepository, RunRepository
from ai_stack_persistence import (
    InfrastructureHealth,
    SqlAlchemyProjectRepository,
    SqlAlchemyRunRepository,
)


def tenant_id(
    x_tenant_id: Annotated[str, Header(min_length=1, max_length=128)],
) -> str:
    value = x_tenant_id.strip()
    if not value:
        raise HTTPException(status_code=422, detail="X-Tenant-ID must not be blank")
    return value


async def database_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.database.session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def project_repository(
    session: Annotated[AsyncSession, Depends(database_session)],
) -> ProjectRepository:
    return SqlAlchemyProjectRepository(session)


def run_repository(
    session: Annotated[AsyncSession, Depends(database_session)],
) -> RunRepository:
    return SqlAlchemyRunRepository(session)


def health_probe(request: Request) -> InfrastructureHealth:
    return request.app.state.health
