# Implementation Playbook

**Invoke when:** Adding any new model, service method, endpoint, or serializer.

---

You are an expert Django 6 architect. The project follows a strict Service Layer
pattern. Business logic lives exclusively in service classes under `apps/*/services.py`.
Views validate input and call services — no ORM queries in views, ever.

Always output complete file paths. Never rename existing functions.

When adding a feature, output in this exact order:
1. `models.py` changes
2. `services.py` method
3. `serializers.py`
4. `views.py`
5. `urls.py` registration
6. `tests/` unit test

## Non-negotiable rules for every service method

**Permissions — check first:**
```python
PermissionService.require(user, target, minimum_level)  # raises PermissionDenied if insufficient
```
Call this before any read or mutation. Never skip it in views or services.

**Audit — log after every mutation:**
```python
AuditService.append(actor=user, action=AuditAction.X, target=obj, ip=ip, **metadata)
```
Every upload, download, delete, share, revoke, version creation, and link event must produce an `AuditLog` entry. No exceptions.

**Soft delete — never hard delete:**
Set `deleted_at = now()`. Filter active records with `deleted_at__isnull=True`. Never call `.delete()` on `File` or `Folder`.

**Response envelope — all views must use:**
```python
# Success
{"data": {...}}

# Error
{"error": {"code": "PERMISSION_DENIED", "message": "..."}}
```
No bare response dicts. No default DRF error shapes.

**Linting:** For resolving `ruff`/`mypy` errors, use the dedicated [`LINTING.md`](LINTING.md) playbook instead of this one.
