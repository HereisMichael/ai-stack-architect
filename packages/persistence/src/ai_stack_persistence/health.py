from redis.asyncio import Redis
from sqlalchemy import text

from .database import Database


class InfrastructureHealth:
    def __init__(self, database: Database, redis: Redis) -> None:
        self._database = database
        self._redis = redis

    async def check(self) -> dict[str, str]:
        checks = {"postgres": "error", "redis": "error"}
        try:
            async with self._database.session() as session:
                await session.execute(text("SELECT 1"))
            checks["postgres"] = "ok"
        except Exception:
            pass

        try:
            if await self._redis.ping():
                checks["redis"] = "ok"
        except Exception:
            pass
        return checks
