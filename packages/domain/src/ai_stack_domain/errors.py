class PhaseOneDomainError(Exception):
    code = "PHASE_ONE_DOMAIN_ERROR"

    def __init__(self, message: str) -> None:
        super().__init__(message)


class IllegalRunTransition(PhaseOneDomainError):
    code = "ILLEGAL_RUN_TRANSITION"


class IdempotencyKeyReused(PhaseOneDomainError):
    code = "IDEMPOTENCY_KEY_REUSED"


class CheckpointMissing(PhaseOneDomainError):
    code = "CHECKPOINT_MISSING"


class RecoveryInconsistent(PhaseOneDomainError):
    code = "RECOVERY_INCONSISTENT"


class AnalystSchemaInvalid(PhaseOneDomainError):
    code = "ANALYST_SCHEMA_INVALID"


class VersionConflict(PhaseOneDomainError):
    def __init__(
        self,
        message: str,
        *,
        current_run_version: int,
        current_requirement_version: int | None,
    ) -> None:
        super().__init__(message)
        self.current_run_version = current_run_version
        self.current_requirement_version = current_requirement_version


class RunVersionConflict(VersionConflict):
    code = "RUN_VERSION_CONFLICT"


class RequirementVersionConflict(VersionConflict):
    code = "REQUIREMENT_VERSION_CONFLICT"
