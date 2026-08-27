from importlib import import_module
from pathlib import Path
import tomllib

import pytest


ROOT = Path(__file__).parents[2]
FORBIDDEN_DOMAIN_DEPENDENCIES = {"fastapi", "langgraph", "sqlalchemy"}


@pytest.mark.parametrize(
    "package_name",
    ["ai_stack_agents", "ai_stack_orchestration"],
)
def test_phase_one_packages_are_importable(package_name: str) -> None:
    assert import_module(package_name).__name__ == package_name


def test_domain_package_has_no_framework_dependencies() -> None:
    manifest = tomllib.loads(
        (ROOT / "packages" / "domain" / "pyproject.toml").read_text(
            encoding="utf-8"
        )
    )
    dependencies = {
        dependency.split("[", maxsplit=1)[0]
        .split("<", maxsplit=1)[0]
        .split(">", maxsplit=1)[0]
        .split("=", maxsplit=1)[0]
        .strip()
        for dependency in manifest["project"]["dependencies"]
    }

    assert dependencies.isdisjoint(FORBIDDEN_DOMAIN_DEPENDENCIES)
