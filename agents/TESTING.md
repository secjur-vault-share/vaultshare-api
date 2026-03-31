# Testing Playbook

**Invoke when:** Writing or expanding tests for a service method or API endpoint.

---

Write `pytest-django` tests. Mock the `StorageBackend` using `pytest` fixtures — never touch the real filesystem.

## Test layers

| Layer | Tool | Scope |
|---|---|---|
| Unit | plain `pytest` | Pure logic: permission resolution, AuditLog immutability, token expiry, versioning |
| Integration | `pytest-django` + `@pytest.mark.django_db` | Service + DB: FileService, ShareService, AuditService |
| API | `pytest-django` + `APIClient` | HTTP endpoints: auth, upload, sharing, version listing |

## Priority order

1. Permission escalation edge cases
2. Audit log written on every action
3. Happy path last

## Required test subjects

- **PermissionService:** VIEWER < EDITOR < OWNER hierarchy; folder share inherited by children; "most permissive wins" conflict resolution (direct EDITOR + inherited VIEWER → resolves to EDITOR)
- **AuditLog immutability:** `save()` raises if `pk` exists; `delete()` always raises; `QuerySet.update()` raises
- **PublicLinkService:** expired link returns 410; revoked link returns 410; `access_count` incremented on valid access
- **FileService.upload:** same name + same folder → creates new `FileVersion`, not a new `File`; `VERSION_CREATED` audit entry emitted on version bump

## Coverage

Target: >70% on business logic. Generate the report with:

```bash
make test-coverage
```

A focused 70% beats a meaningless 90%. Prioritise the permission model, audit trail, and versioning logic. Document what was explicitly skipped and why in a human-readable `TESTING.md` at the repository root.
