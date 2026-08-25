# Phase 0 Code Walkthrough

This document grows with the implementation. Each checkpoint explains the business goal, architecture boundary, TDD cycle, important code paths, design trade-offs, and an interview-ready summary.

## Checkpoint 1: Domain foundation

### What we are building

The domain package defines the business language shared by the API and persistence layers. It knows what a project and an agent run are, but it does not know about HTTP, SQL, Redis, or UI frameworks.

### Why this boundary matters

Keeping domain rules independent makes them fast to test and prevents infrastructure choices from leaking into business decisions. FastAPI and SQLAlchemy will depend on these contracts later; the domain package will not depend on them.

### TDD target

The first test suite protects three observable behaviors:

1. project input is normalized and a new project begins at version 1;
2. blank tenant and project identifiers are rejected;
3. a new agent run begins in the `INTAKE` state at version 1.

### Red evidence

The first valid run used the project-managed Python 3.12.13 environment and failed during collection with:

```text
ModuleNotFoundError: No module named 'ai_stack_domain'
```

This is the intended failure: the test runner and dependencies work, while the requested business module does not exist yet. An earlier attempt accidentally reached the system Python 3.13 test runner; that was an environment failure, not a useful Red, so it was corrected before implementation.

### Green implementation

The minimal implementation is split into four files:

- `project.py` owns project input validation, the immutable `Project` model, and `new_project()`;
- `run.py` owns the run state vocabulary, immutable `AgentRun`, and `new_run()`;
- `ports.py` defines storage capabilities without choosing PostgreSQL or another database;
- `__init__.py` is the public entry point other packages import.

The verified result is:

```text
4 passed in 0.19s
Python 3.12.13
```

### Data flow

```text
raw tenant/name
      |
      v
ProjectCreate -- validate and strip whitespace
      |
      v
new_project() -- assign UUID, version=1, UTC timestamp
      |
      v
Project -- immutable domain fact
      |
      v
new_run() -- bind project and tenant, status=INTAKE, version=1
      |
      v
AgentRun -- immutable domain fact
```

### Important implementation choices

`ProjectCreate` and `Project` are separate because an input command does not yet have a database identity, version, or creation time. Mixing them would let callers supply server-owned fields.

`now` is injectable in the factory functions. Production callers omit it and receive the current UTC time; tests provide a literal time, which makes assertions deterministic without mocking the clock.

`RunStatus` is a `StrEnum`. It behaves like a domain enum in Python while serializing naturally as a string at later HTTP and database boundaries.

Repository classes are `Protocol` contracts. The domain layer says which operations it needs, while the persistence layer added in the next checkpoint decides how SQLAlchemy fulfills them. This is dependency inversion: infrastructure depends on the business contract.

### Interview-ready summary

> I start with a framework-independent domain package. Pydantic models enforce typed invariants, factory functions own identity and initial state, and repository Protocols invert the dependency on persistence. The API and SQLAlchemy layers can change independently as long as they preserve these contracts. I verify the behavior test-first, including input normalization, invalid input, version initialization, and the initial Agent state.

### Questions to check your understanding

1. Why should the client not be allowed to send `version` or `created_at` when creating a project?
2. What coupling would appear if `ProjectRepository` directly imported SQLAlchemy's `AsyncSession`?
3. Why is injecting `now` preferable to mocking the entire `datetime` module?
4. Which future phase should be responsible for changing a Run from `INTAKE` to `CLARIFY`?
