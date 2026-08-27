from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import func, select, update

from ai_stack_domain import (
    AgentRun,
    CheckpointOutcome,
    ClarificationAnswer,
    ClarifyingQuestion,
    CommandKind,
    CommandStatus,
    IdempotencyKeyReused,
    IdentityTrust,
    ProjectCreate,
    RecoveryInconsistent,
    RequirementSourceKind,
    RequirementSpec,
    RunStatus,
    RunVersionConflict,
    TransitionCommand,
    TransitionCommit,
    new_project,
    new_run,
)
from ai_stack_persistence import (
    Database,
    SqlAlchemyPhaseOneUnitOfWork,
    SqlAlchemyProjectRepository,
    SqlAlchemyRequirementRepository,
    SqlAlchemyRunRepository,
)
from ai_stack_persistence.models import (
    AgentRunRow,
    ClarificationAnswerRow,
    RequirementVersionRow,
    TransitionCommandRow,
)


def pending(run: AgentRun, *, kind=CommandKind.SUBMIT_REQUIREMENT):
    now = datetime.now(UTC)
    return TransitionCommand(
        tenant_id=run.tenant_id,
        project_id=run.project_id,
        run_id=run.run_id,
        command_id=uuid4(),
        command_kind=kind,
        status=CommandStatus.PENDING,
        payload_fingerprint="a" * 64,
        expected_run_version=run.version,
        base_requirement_version=None,
        base_requirement_version_id=run.requirement_version_id,
        created_at=now,
        updated_at=now,
    )


async def persisted_run(database: Database, *, tenant_id: str) -> AgentRun:
    project = new_project(ProjectCreate(tenant_id=tenant_id, name="Phase One"))
    run = new_run(project.project_id, tenant_id=tenant_id)
    async with database.session() as session:
        await SqlAlchemyProjectRepository(session).add(project)
        await SqlAlchemyRunRepository(session).add(run)
        await session.commit()
    return run


def outcome(command: TransitionCommand, requirement_id):
    return CheckpointOutcome(
        command_id=command.command_id,
        checkpoint_id=f"checkpoint-{command.command_id}",
        base_run_version=command.expected_run_version,
        target_run_version=command.expected_run_version + 1,
        target_requirement_version_id=requirement_id,
        policy_version="phase1-v1",
    )


def original_requirement(run: AgentRun, requirement_id) -> RequirementSpec:
    question = ClarifyingQuestion(
        question_id=uuid4(),
        requirement_version_id=requirement_id,
        missing_field_keys=("latency_slo_ms",),
        text="What is the latency SLO?",
        decision_impact="Determines serving topology.",
    )
    return RequirementSpec(
        requirement_version_id=requirement_id,
        project_id=run.project_id,
        tenant_id=run.tenant_id,
        version=1,
        source_kind=RequirementSourceKind.ORIGINAL_INPUT,
        policy_version="phase1-v1",
        business_scenario="Enterprise RAG",
        peak_concurrency=20,
        data_classification="confidential",
        deployment_constraints=("private cloud",),
        missing_critical_fields=("latency_slo_ms",),
        clarifying_questions=(question,),
        redacted_source_input="Build enterprise RAG.",
        created_at=datetime.now(UTC),
    )


@pytest.mark.integration
async def test_begin_command_checks_idempotency_before_run_version(
    database: Database,
) -> None:
    run = await persisted_run(database, tenant_id=f"tenant-{uuid4()}")
    uow = SqlAlchemyPhaseOneUnitOfWork(database)
    command = pending(run)

    assert await uow.begin_command(command) == command
    async with database.session() as session:
        await session.execute(
            update(AgentRunRow)
            .where(AgentRunRow.run_id == run.run_id)
            .values(version=2)
        )
        await session.commit()

    assert await uow.begin_command(command) == command
    with pytest.raises(IdempotencyKeyReused):
        await uow.begin_command(
            command.model_copy(update={"payload_fingerprint": "b" * 64})
        )
    with pytest.raises(RunVersionConflict) as error:
        await uow.begin_command(pending(run))
    assert error.value.current_run_version == 2


@pytest.mark.integration
async def test_mark_checkpointed_accepts_only_matching_outcome(
    database: Database,
) -> None:
    run = await persisted_run(database, tenant_id=f"tenant-{uuid4()}")
    uow = SqlAlchemyPhaseOneUnitOfWork(database)
    command = pending(run)
    requirement_id = uuid4()
    await uow.begin_command(command)

    with pytest.raises(RecoveryInconsistent):
        await uow.mark_checkpointed(
            tenant_id=run.tenant_id,
            run_id=run.run_id,
            outcome=outcome(command, requirement_id).model_copy(
                update={"base_run_version": 99}
            ),
        )

    checkpointed = await uow.mark_checkpointed(
        tenant_id=run.tenant_id,
        run_id=run.run_id,
        outcome=outcome(command, requirement_id),
    )
    replayed = await uow.mark_checkpointed(
        tenant_id=run.tenant_id,
        run_id=run.run_id,
        outcome=outcome(command, requirement_id),
    )

    assert checkpointed.status is CommandStatus.CHECKPOINTED
    assert checkpointed.target_run_version == 2
    assert replayed == checkpointed


@pytest.mark.integration
async def test_commit_transition_atomically_writes_requirement_answer_run_and_command(
    database: Database,
) -> None:
    run = await persisted_run(database, tenant_id=f"tenant-{uuid4()}")
    uow = SqlAlchemyPhaseOneUnitOfWork(database)
    first_command = pending(run)
    first_requirement = original_requirement(run, uuid4())
    await uow.begin_command(first_command)
    await uow.mark_checkpointed(
        tenant_id=run.tenant_id,
        run_id=run.run_id,
        outcome=outcome(first_command, first_requirement.requirement_version_id),
    )
    run_v2 = run.model_copy(
        update={
            "status": RunStatus.CLARIFY,
            "version": 2,
            "requirement_version_id": first_requirement.requirement_version_id,
            "updated_at": datetime.now(UTC),
        }
    )
    committed = await uow.commit_transition(
        tenant_id=run.tenant_id,
        run_id=run.run_id,
        transition=TransitionCommit(
            command_id=first_command.command_id,
            updated_run=run_v2,
            requirement=first_requirement,
            result_payload={"status": "CLARIFY"},
        ),
    )

    second_command = pending(
        run_v2,
        kind=CommandKind.SUBMIT_CLARIFICATION,
    ).model_copy(update={"base_requirement_version": 1})
    answer_id = uuid4()
    second_requirement = first_requirement.model_copy(
        update={
            "requirement_version_id": uuid4(),
            "version": 2,
            "parent_version_id": first_requirement.requirement_version_id,
            "source_answer_id": answer_id,
            "source_kind": RequirementSourceKind.CLARIFICATION,
            "latency_slo_ms": 800,
            "missing_critical_fields": (),
            "clarifying_questions": (),
            "redacted_source_input": "p95 under 800 ms",
            "created_at": datetime.now(UTC),
        }
    )
    answer = ClarificationAnswer(
        answer_id=answer_id,
        question_id=first_requirement.clarifying_questions[0].question_id,
        run_id=run.run_id,
        command_id=second_command.command_id,
        tenant_id=run.tenant_id,
        base_requirement_version=1,
        result_requirement_version_id=second_requirement.requirement_version_id,
        redacted_answer="p95 under 800 ms",
        identity_trust=IdentityTrust.DEMO_UNVERIFIED,
        created_at=datetime.now(UTC),
    )
    await uow.begin_command(second_command)
    await uow.mark_checkpointed(
        tenant_id=run.tenant_id,
        run_id=run.run_id,
        outcome=outcome(
            second_command,
            second_requirement.requirement_version_id,
        ),
    )
    run_v3 = run_v2.model_copy(
        update={
            "status": RunStatus.RESEARCH,
            "version": 3,
            "requirement_version_id": second_requirement.requirement_version_id,
            "updated_at": datetime.now(UTC),
        }
    )
    await uow.commit_transition(
        tenant_id=run.tenant_id,
        run_id=run.run_id,
        transition=TransitionCommit(
            command_id=second_command.command_id,
            updated_run=run_v3,
            requirement=second_requirement,
            answer=answer,
            result_payload={"status": "RESEARCH"},
        ),
    )

    async with database.session() as session:
        stored_run = await SqlAlchemyRunRepository(session).get(
            run.run_id,
            tenant_id=run.tenant_id,
        )
        history = await SqlAlchemyRequirementRepository(session).list_for_project(
            run.project_id,
            tenant_id=run.tenant_id,
        )
        answer_count = await session.scalar(
            select(func.count()).select_from(ClarificationAnswerRow).where(
                ClarificationAnswerRow.command_id == second_command.command_id
            )
        )

    assert committed.status is CommandStatus.COMMITTED
    assert stored_run == run_v3
    assert history == (first_requirement, second_requirement)
    assert answer_count == 1


@pytest.mark.integration
async def test_commit_version_conflict_rolls_back_all_business_writes(
    database: Database,
) -> None:
    run = await persisted_run(database, tenant_id=f"tenant-{uuid4()}")
    uow = SqlAlchemyPhaseOneUnitOfWork(database)
    command = pending(run)
    requirement = original_requirement(run, uuid4())
    await uow.begin_command(command)
    await uow.mark_checkpointed(
        tenant_id=run.tenant_id,
        run_id=run.run_id,
        outcome=outcome(command, requirement.requirement_version_id),
    )
    async with database.session() as session:
        await session.execute(
            update(AgentRunRow)
            .where(AgentRunRow.run_id == run.run_id)
            .values(version=2)
        )
        await session.commit()

    with pytest.raises(RunVersionConflict) as error:
        await uow.commit_transition(
            tenant_id=run.tenant_id,
            run_id=run.run_id,
            transition=TransitionCommit(
                command_id=command.command_id,
                updated_run=run.model_copy(
                    update={
                        "status": RunStatus.CLARIFY,
                        "version": 2,
                        "requirement_version_id": requirement.requirement_version_id,
                        "updated_at": datetime.now(UTC),
                    }
                ),
                requirement=requirement,
                result_payload={"status": "CLARIFY"},
            ),
        )
    assert error.value.current_run_version == 2

    async with database.session() as session:
        requirement_count = await session.scalar(
            select(func.count()).select_from(RequirementVersionRow).where(
                RequirementVersionRow.requirement_version_id
                == requirement.requirement_version_id
            )
        )
        command_status = await session.scalar(
            select(TransitionCommandRow.status).where(
                TransitionCommandRow.command_id == command.command_id
            )
        )

    assert requirement_count == 0
    assert command_status == "CHECKPOINTED"
