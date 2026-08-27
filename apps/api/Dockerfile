# syntax=docker/dockerfile:1

FROM ghcr.io/astral-sh/uv:0.12.5 AS uv

FROM python:3.12-slim AS builder
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY --from=uv /uv /uvx /bin/
COPY pyproject.toml uv.lock .python-version ./
COPY apps/api/pyproject.toml apps/api/pyproject.toml
COPY packages/agents/pyproject.toml packages/agents/pyproject.toml
COPY packages/domain/pyproject.toml packages/domain/pyproject.toml
COPY packages/orchestration/pyproject.toml packages/orchestration/pyproject.toml
COPY packages/persistence/pyproject.toml packages/persistence/pyproject.toml
RUN uv sync --frozen --no-dev --package ai-stack-api --no-install-workspace
COPY apps/api apps/api
COPY packages/agents packages/agents
COPY packages/domain packages/domain
COPY packages/orchestration packages/orchestration
COPY packages/persistence packages/persistence
COPY scripts/setup_checkpointer.py scripts/setup_checkpointer.py
RUN uv sync --frozen --no-dev --package ai-stack-api

FROM python:3.12-slim AS runtime
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
RUN groupadd --system app && useradd --system --gid app --home-dir /app app
COPY --from=builder --chown=app:app /app /app
USER app
EXPOSE 8000
CMD ["/bin/sh", "-c", "alembic -c packages/persistence/alembic.ini upgrade head && python scripts/setup_checkpointer.py && exec uvicorn ai_stack_api.main:app --host 0.0.0.0 --port 8000"]
