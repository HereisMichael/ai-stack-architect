from ai_stack_domain import AgentRun, Project

from .models import AgentRunRow, ProjectRow


def project_to_row(project: Project) -> ProjectRow:
    return ProjectRow(
        project_id=project.project_id,
        tenant_id=project.tenant_id,
        name=project.name,
        version=project.version,
        created_at=project.created_at,
    )


def project_from_row(row: ProjectRow) -> Project:
    return Project(
        project_id=row.project_id,
        tenant_id=row.tenant_id,
        name=row.name,
        version=row.version,
        created_at=row.created_at,
    )


def run_to_row(run: AgentRun) -> AgentRunRow:
    return AgentRunRow(
        run_id=run.run_id,
        project_id=run.project_id,
        tenant_id=run.tenant_id,
        status=run.status.value,
        version=run.version,
        created_at=run.created_at,
        updated_at=run.updated_at,
    )


def run_from_row(row: AgentRunRow) -> AgentRun:
    return AgentRun(
        run_id=row.run_id,
        project_id=row.project_id,
        tenant_id=row.tenant_id,
        status=row.status,
        version=row.version,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )
