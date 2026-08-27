from .health import router as health_router
from .projects import router as projects_router
from .requirements import router as requirements_router
from .runs import router as runs_router

__all__ = [
    "health_router",
    "projects_router",
    "requirements_router",
    "runs_router",
]
