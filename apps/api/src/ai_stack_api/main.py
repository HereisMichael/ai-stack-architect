from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from ai_stack_persistence import (
    Database,
    InfrastructureHealth,
    PostgresCheckpointStore,
)

from .config import Settings
from .dependencies import build_phase_one_workflow
from .errors import register_exception_handlers
from .routes import (
    health_router,
    projects_router,
    requirements_router,
    runs_router,
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    database = Database(settings.database_url)
    redis = Redis.from_url(settings.redis_url)
    app.state.database = database
    app.state.redis = redis
    app.state.health = InfrastructureHealth(database, redis)
    async with AsyncExitStack() as stack:
        checkpoint_store = None
        if settings.checkpoint_database_url is not None:
            checkpoint_store = await stack.enter_async_context(
                PostgresCheckpointStore(settings.checkpoint_database_url)
            )
        app.state.checkpoint_store = checkpoint_store
        app.state.checkpointer = (
            None if checkpoint_store is None else checkpoint_store.checkpointer
        )
        app.state.phase_one_workflow = (
            None
            if checkpoint_store is None
            else build_phase_one_workflow(
                database,
                checkpoint_store,
                policy_version=settings.phase_one_policy_version,
            )
        )
        try:
            yield
        finally:
            await redis.aclose()
            await database.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or Settings()
    application = FastAPI(
        title="AI Stack Architect API",
        lifespan=lifespan,
    )
    application.state.settings = resolved_settings
    application.state.phase_one_workflow = None
    register_exception_handlers(application)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[str(resolved_settings.web_origin).rstrip("/")],
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Tenant-ID"],
    )
    application.include_router(health_router, prefix="/api")
    application.include_router(projects_router, prefix="/api")
    application.include_router(runs_router, prefix="/api")
    application.include_router(requirements_router, prefix="/api")
    return application


app = create_app()


def run() -> None:
    uvicorn.run("ai_stack_api.main:app", host="0.0.0.0", port=8000, reload=False)
