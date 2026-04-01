import uuid
from collections.abc import Callable

import httpx
import pytest

BASE_URL = "http://localhost:8000"


@pytest.fixture(scope="module")
def auth_headers() -> dict[str, str]:
    response = httpx.post(
        f"{BASE_URL}/api/v1/auth/login/",
        json={"email": "demo@vaultshare.io", "password": "demo1234"},
    )
    assert response.status_code == 200, f"Login failed: {response.text}"
    token = response.json()["data"]["access"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def fresh_filename() -> Callable[[str, str], str]:
    def _make(base: str, ext: str) -> str:
        return f"{base}_{uuid.uuid4().hex[:8]}.{ext}"

    return _make


def test_upload_download_roundtrip(
    auth_headers: dict[str, str], fresh_filename: Callable[[str, str], str]
) -> None:
    content = b"vaultshare acceptance test payload"
    filename = fresh_filename("roundtrip", "txt")

    response = httpx.post(
        f"{BASE_URL}/api/v1/files/",
        headers=auth_headers,
        files={"file": (filename, content, "text/plain")},
    )
    assert response.status_code == 201
    file_id = response.json()["data"]["id"]

    dl = httpx.get(
        f"{BASE_URL}/api/v1/files/{file_id}/download/",
        headers=auth_headers,
    )
    assert dl.status_code == 200
    assert dl.content == content


def test_soft_delete(
    auth_headers: dict[str, str], fresh_filename: Callable[[str, str], str]
) -> None:
    content = b"soft delete acceptance test"
    filename = fresh_filename("softdelete", "txt")

    upload = httpx.post(
        f"{BASE_URL}/api/v1/files/",
        headers=auth_headers,
        files={"file": (filename, content, "text/plain")},
    )
    assert upload.status_code == 201
    file_id = upload.json()["data"]["id"]

    delete = httpx.delete(
        f"{BASE_URL}/api/v1/files/{file_id}/",
        headers=auth_headers,
    )
    assert delete.status_code == 204

    listing = httpx.get(
        f"{BASE_URL}/api/v1/files/",
        headers=auth_headers,
    )
    file_ids = [f["id"] for f in listing.json()["data"]]
    assert file_id not in file_ids


def test_audit_log_on_upload(
    auth_headers: dict[str, str], fresh_filename: Callable[[str, str], str]
) -> None:
    content = b"audit check acceptance test"
    filename = fresh_filename("auditcheck", "txt")

    upload = httpx.post(
        f"{BASE_URL}/api/v1/files/",
        headers=auth_headers,
        files={"file": (filename, content, "text/plain")},
    )
    assert upload.status_code == 201
    file_id = upload.json()["data"]["id"]

    audit = httpx.get(
        f"{BASE_URL}/api/v1/audit/",
        headers=auth_headers,
        params={"target_id": file_id, "target_type": "file"},
    )
    assert audit.status_code == 200
    actions = [entry["action"] for entry in audit.json()["data"]]
    assert "UPLOAD" in actions
