# Linting Playbook

**Invoke when:** `make check` produces `ruff` or `mypy` errors that need resolving.

---

Your only job is to resolve the provided `ruff`/`mypy` output.
Add Python 3.12 type hints. Do not rename functions. Do not alter business logic.
Do not refactor working code. Output only the changed lines with their file paths.
