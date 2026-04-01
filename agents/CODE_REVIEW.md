# Architecture Review Playbook

**Invoke when:** Doing a review pass before marking a phase done or before making the repository public.

---

## Prompt

Act as a skeptical Principal Engineer reviewing a Django REST API.

Examine the provided code for: race conditions, N+1 queries, missing permission checks,
DRF serializer validation gaps, and structlog misuse.

Note: watch out for QuerySet `.update()` calls which bypass `auto_now` on `updated_at` fields. If bulk updates are needed, ensure the timestamp is updated explicitly, otherwise prefer `.save()`.

Output findings grouped by: Critical (must fix), Warning (should fix), Style (optional).
For each finding: file path + line number, description, suggested fix.
Do not suggest architectural refactors beyond the described patterns.

### Known documented trade-offs — do not re-escalate

These are intentional shortcuts with documented upgrade paths (see `vaultshare-docs/ARCHITECTURE.md` §9):

- **Folder hierarchy uses Adjacency List** — O(N) queries for deep trees. Upgrade path: `django-treebeard` MP_Node or PostgreSQL LTREE.
- **PublicLink does not revalidate creator permission on access** — a downgraded or removed owner's links remain valid until expiry or explicit revocation. Fix: add `check_creator_permission` step in `PublicLinkService.access`.

---

## Review Output

<!-- Populated after running the review agent against the codebase. -->

### Critical (must fix)

- **`apps/storage/views.py:37`**: `FileListCreateView.post` still uses an inline ownership check (`owner=request.user`) for folders. This causes a bug where users cannot upload files to folders shared with them as `EDITOR`, even though the architecture intended for it.
    - **Fix**: Replace the manual ownership filter with a lookup and `PermissionService.require(request.user, folder, PermissionLevel.EDITOR)`.
- **`apps/sharing/services.py:111, 183`**: Missing database transaction boundaries. `ShareService.share` and `ShareService.revoke` create/modify records and append to audit logs in separate steps. A failure in audit log creation would leave an orphan permission change without a trail.
    - **Fix**: Wrap these service methods in `transaction.atomic()`.

### Warning (should fix)

- **`apps/sharing/services.py:136, 188`**: `AuditService.append` is called with a positional/mapped `metadata` dict which leads to double-nesting in the JSON field: `{"metadata": {"shared_with": "..."}}`.
    - **Fix**: Call `AuditService.append` using flat keyword arguments for better queryability.
- **`apps/sharing/services.py:73`**: Use of `PermissionLevel(max(level.value for level in levels))`.
    - **Fix**: PermissionLevel is an `IntEnum`; `max(levels)` works directly and is more idiomatic.
- **`apps/sharing/services.py:55-59`**: O(N) query potential in `PermissionService.resolve` for deep folder trees as reported in the blueprint.
    - **Fix**: Caller should pre-fetch parent IDs or accept the latency tradeoff. Since `select_related` is not used in the recursion, each `.parent` access will hit the DB.

### Style (optional)

- **`apps/storage/services.py:144`**: Recursive circular import avoidance (inline imports) are used.
    - **Fix**: Use `from __future__ import annotations` or `TYPE_CHECKING` for type hints, and manage runtime imports to minimize these if possible.


---

## Decision Log

| Finding | Severity | Decision | Rationale |
|---|---|---|---|
| Inline ownership in `FileListCreateView.post` | Critical | Resolved | Bypasses permission system for shared folder uploads. |
| Missing `transaction.atomic` in ShareService | Critical | Resolved | Risk of inconsistent DB/Audit log state. |
| Audit metadata double-nesting | Warning | Resolved | Reduces queryability of audit logs. |
| O(N) recursion in `PermissionService` | Warning | Resolved | Known trade-off in first pass (Section 3.C). Added safe lookup. |
