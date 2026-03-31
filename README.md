# VaultShare API

Core business logic, Django models, and RESTful endpoints for VaultShare. Modular monolith architecture using Django 6 and Django REST Framework.

## Features

- Custom JWT Authentication (via `apps.accounts`)
- Storage Provider Abstraction (via `apps.storage`)
- Strict File Versioning and Folder Hierarchies
- Granular Role-Based Sharing Permissions (Viewer, Editor, Owner) (via `apps.sharing`)
- Append-Only Audit Trail for all mutating operations (via `apps.audit`)

## Development

Dependencies are managed using [uv](https://github.com/astral-sh/uv). Everything runs via Docker from the `vaultshare-infra` network — no need to boot this directly on your host machine.

Make commands can be run from `vaultshare-infra` (preferred) or directly from this directory:

```bash
make up              # Start the entire platform (DB, Redis, API, Frontend, Celery)
make down            # Stop all services
make test            # Run unit and integration tests
make test-coverage   # Run tests with HTML coverage report
make seed            # Populate the database with demo data
make verify          # Run acceptance tests against the live stack
make check           # Ruff + Mypy (read-only, CI gate)
make format          # Ruff auto-fix + format
make logs            # Tail all container logs
```

## Agent Playbooks

AI agent instructions for this codebase live in [`agents/`](agents/):

| File | Purpose |
|---|---|
| [`agents/IMPLEMENTATION.md`](agents/IMPLEMENTATION.md) | Service layer rules and feature implementation order |
| [`agents/TESTING.md`](agents/TESTING.md) | Testing strategy and pytest-django patterns |
| [`agents/VERIFICATION.md`](agents/VERIFICATION.md) | Acceptance test suite and `make verify` scope |
| [`agents/CODE_REVIEW.md`](agents/CODE_REVIEW.md) | Review persona, focus areas, and output format |
| [`agents/LINTING.md`](agents/LINTING.md) | Resolving `ruff`/`mypy` errors — invoked after `make check` |

All AI assistants working on this codebase must adhere strictly to these playbooks.
