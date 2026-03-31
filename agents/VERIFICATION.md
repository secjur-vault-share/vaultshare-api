# Acceptance & Verification Playbook

**Invoke when:** Running or extending the acceptance suite; verifying a phase is complete before moving on.

---

The acceptance suite runs end-to-end against the live Docker stack using only HTTP responses — no source code knowledge required.

## Running

```bash
make up
make seed
make verify
```

Exit code `0` = all scenarios pass.
Exit code `1` = failure prints the scenario name and the failing assertion.

## Test file map

| File | Phase | Scenarios |
|---|---|---|
| `tests/acceptance/test_core.py` | 3 | Upload→download round trip; soft delete removes from listing but remains in DB; audit log entry written |
| `tests/acceptance/test_permissions.py` | 4 | VIEWER cannot delete (403); EDITOR cannot revoke (403); owner revoke removes access from shared view |
| `tests/acceptance/test_versioning.py` | 5 | Same-name upload creates v2; v1 and v2 bytes are distinct; `VERSION_CREATED` audit entry exists |
| `tests/acceptance/test_folders.py` | 6 | File uploaded into folder appears in listing; ZIP download is valid; ZIP entry paths preserve folder structure |
| `tests/acceptance/test_public_links.py` | 7 | No-auth access returns 200; expired link returns 410 + `LINK_EXPIRED`; revoked link returns 410; `LINK_ACCESSED` audit entry written on valid access |

`make verify` is functional from Phase 3 onward and grows with each phase. If development stops at any phase, all scenarios up to that phase are already verifiable.

## Assertion style

Always include the response body in failure messages so a reviewer can diagnose the failure without reading the source:

```python
assert response.status_code == 200, \
    f"[upload] expected 200, got {response.status_code}: {response.json()}"

assert "id" in data, \
    f"[upload] missing 'id' in response: {data}"

assert len(versions) == 2, \
    f"[versioning] expected 2 versions, got {len(versions)}: {versions}"
```

## Feature coverage

| Feature | Verified by |
|---|---|
| File upload + download | `test_core.py` scenario 1 |
| Soft delete | `test_core.py` scenario 2 |
| Audit log written | `test_core.py` scenario 3 |
| Permission enforcement | `test_permissions.py` scenarios 4–6 |
| File versioning | `test_versioning.py` scenarios 7–9 |
| Folder hierarchy + ZIP | `test_folders.py` scenarios 10–11 |
| Public links | `test_public_links.py` scenarios 12–15 |
