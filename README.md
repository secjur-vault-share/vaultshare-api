# VaultShare API

Django 6 + Django REST Framework backend for VaultShare. Modular monolith architecture
with domain-driven app boundaries and a strict service layer pattern.

## Features (Implemented)

- **JWT Authentication** — email-first custom User model, register/login/refresh endpoints
- **File Management** — upload, download (streaming), soft delete, folder-scoped listing
- **File Versioning** — uploading a same-name file into the same folder
  automatically creates a new `FileVersion`. Full support for listing versions
  and downloading specific historical versions via dedicated endpoints.
- **Sharing & Permissions** — file and folder sharing with three permission levels
  (Viewer, Editor, Owner). Permission inheritance from folders to their contents.
  "Most permissive wins" conflict resolution
- **Append-Only Audit Trail** — every meaningful action is recorded. `AuditLog` is
  immutable at the model level (`save`, `delete`, and QuerySet `update`/`delete` all raise)
- **Django Admin UI** — a premium management interface for system operators to
  manage users, browse file structures, audit shares, and view activity logs. All
  sensitive operations (uploads, sharing) route through the existing service layer.
- **Storage Abstraction** — `StorageBackend` ABC with `LocalDiskBackend` (full) and
  `S3Backend` (stub with `boto3` mapping)
- **Structured Logging** — `structlog` with JSON output, `request_id` propagation via
  contextvars, configurable log level

## Project Structure

```
vaultshare-api/
├── config/
│   ├── settings/
│   │   ├── base.py            # Shared settings
│   │   ├── development.py     # Debug, permissive CORS
│   │   └── production.py      # Security hardened
│   └── urls.py                # Root URL configuration
├── apps/
│   ├── core/                  # BaseModel (UUID PK), custom exceptions, health check
│   ├── accounts/              # User model, JWT auth, UserService
│   ├── storage/               # File, Folder, FileVersion, StorageBackend
│   ├── sharing/               # FileShare, FolderShare, PermissionService, ShareService
│   └── audit/                 # AuditLog (append-only), AuditService
├── tests/
│   └── acceptance/            # httpx tests against live stack (make verify)
├── agents/                    # AI agent playbooks
├── Makefile
└── pyproject.toml             # ruff + mypy configuration
```

Rule: views are thin — validate input, call a service, return the response. All business
logic lives in `apps/*/services.py`. No ORM queries in views.

## API Endpoints

Base URL: `/api/v1/`

```
Auth
  POST   /auth/register/                      # Create account
  POST   /auth/login/                         # Obtain JWT pair
  POST   /auth/token/refresh/                 # Refresh access token

Files
  GET    /files/                               # List files (optionally ?folder={id})
  POST   /files/                               # Upload file
  GET    /files/{id}/                          # File metadata
  DELETE /files/{id}/                          # Soft delete
  GET    /files/{id}/download/                 # Download current version
  GET    /files/{id}/versions/                 # List all versions
  GET    /files/{id}/versions/{n}/download/    # Download specific version

Sharing
  POST   /shares/files/{file_id}/              # Share a file
  POST   /shares/folders/{folder_id}/          # Share a folder
  DELETE /shares/{share_id}/?type=file|folder  # Revoke share
  GET    /shared-with-me/                      # Files and folders shared with me

Audit
  GET    /audit/?target_id={id}&target_type=file|folder  # Activity log (owner only)

System UI
  GET    /admin/                               # Django Admin dashboard (staff only)
```

All responses use a consistent envelope: `{ "data": { ... } }` or
`{ "error": { "code": "...", "message": "..." } }`.

## Development

Dependencies are managed with [uv](https://github.com/astral-sh/uv). Everything runs
via Docker from the `vaultshare-infra` stack — no host-level Python required.

Make commands can be run from `vaultshare-infra` (preferred) or directly from this directory:

```bash
make up              # Start the entire platform (DB, Redis, API, Frontend, Celery)
make down            # Stop all services
make test            # Run unit and integration tests (excludes acceptance)
make test-coverage   # Run tests with HTML coverage report
make seed            # Populate DB with demo data (3 users, versioned files, shares, audit)
make verify          # Run acceptance tests against the live stack
make check           # Ruff + Mypy — read-only CI gate
make format          # Ruff auto-fix + format
make logs            # Tail all container logs
make shell           # Django shell inside the API container
make createsuperuser # Create a staff account for the admin panel
```

## Testing

- **Unit tests** — permission resolution, audit log immutability, soft delete, versioning logic
- **Integration tests** — services + database: FileService, ShareService, AuditService
- **API tests** — HTTP endpoints via DRF `APIClient`: auth flow, upload/download, sharing
- **Acceptance tests** — `httpx` against the live Docker stack (`make verify`)

See [agents/TESTING.md](agents/TESTING.md) for the full testing strategy and patterns.

## Agent Playbooks

AI agent instructions for this codebase live in [`agents/`](agents/):

| File | Purpose |
|---|---|
| [IMPLEMENTATION.md](agents/IMPLEMENTATION.md) | Service layer rules and feature implementation order |
| [TESTING.md](agents/TESTING.md) | Testing strategy and pytest-django patterns |
| [VERIFICATION.md](agents/VERIFICATION.md) | Acceptance test suite and `make verify` scope |
| [CODE_REVIEW.md](agents/CODE_REVIEW.md) | Review persona, focus areas, and output format |
| [LINTING.md](agents/LINTING.md) | Resolving `ruff`/`mypy` errors — invoked after `make check` |

## Known Trade-offs

**Adjacency List for folder hierarchy** — `Folder.parent = FK(self)` is O(N) queries
for tree traversal. Acceptable at demo scale where folder trees are shallow. Production
upgrade: materialized paths via `django-treebeard` (medium effort) or PostgreSQL LTREE
(high effort, best performance).

**"Most permissive wins" permission resolution** — when a user has both a direct file
share and an inherited folder share, the higher permission applies. This avoids the
complexity of deny-permission concepts but means you cannot restrict a specific file
if the user has broader folder access. Matches Google Drive's model.

**Public link creator permission not re-validated** — planned for Phase 7. A public link
would remain valid even if the creator's access is later revoked. The fix: add a
`check_creator_permission` step in `PublicLinkService.access`.

**No cascading soft delete** — soft-deleting a folder does not cascade to its children.
This is a conscious simplification; production would add a `FolderService.soft_delete_tree`
using the folder walk.

## What I'd Do Next

- **Streaming ZIP for folders** — implement `FolderService.walk_tree()` as a generator
  feeding `stream-zip` via `StreamingHttpResponse`. Avoids holding the entire archive
  in memory. For folders >500MB, defer to a Celery task that writes the ZIP to storage
  and returns a download URL.
- **Public links with expiry** — `PublicLink` model with `secrets.token_urlsafe(32)`,
  `expires_at` enforcement, and a Celery Beat cleanup task. Re-validate creator permission
  on each access to handle cascading revocation.
- **Full-text search** — `SearchVectorField` on `File.name` + `Folder.name` backed by
  PostgreSQL `django.contrib.postgres`. Lightweight and requires no external service.
- **Storage quotas** — `User.storage_used_bytes` updated atomically in
  `FileService.upload` and `soft_delete`. Upload rejects with `HTTP 413` when
  `used + incoming > quota`. On soft delete, deduct bytes of all active versions.
- **Adjacency list to materialized paths** — migrate to `django-treebeard` `MP_Node`
  if folder depth > 10 causes measurable query degradation. PostgreSQL LTREE is the
  highest-performance option but requires raw SQL migration.
