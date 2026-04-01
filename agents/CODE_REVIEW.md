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

### Warning (should fix)

### Style (optional)

---

## Decision Log

| Finding | Severity | Decision | Rationale |
|---|---|---|---|
