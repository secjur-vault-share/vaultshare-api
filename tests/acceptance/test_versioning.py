import io

import httpx
import pytest

BASE_URL = "http://localhost:8000"


def get_auth_headers(email: str, password: str) -> dict[str, str]:
    response = httpx.post(
        f"{BASE_URL}/api/v1/auth/login/",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, f"Login failed for {email}: {response.text}"
    token = response.json()["data"]["access"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def demo_headers() -> dict[str, str]:
    return get_auth_headers("demo@vaultshare.io", "demo1234")


def test_same_name_upload_creates_new_version(demo_headers: dict[str, str]) -> None:
    """
    Upload test.txt → upload test.txt again → assert versions.count == 2.
    Uses a fresh unique filename to avoid interference with seed data.
    """
    import uuid

    filename = f"versioning_test_{uuid.uuid4().hex[:8]}.txt"

    # Upload v1
    v1_content = b"version 1 content"
    upload1 = httpx.post(
        f"{BASE_URL}/api/v1/files/",
        headers=demo_headers,
        files={"file": (filename, io.BytesIO(v1_content), "text/plain")},
    )
    assert upload1.status_code == 201
    file_id = upload1.json()["data"]["id"]
    assert upload1.json()["data"]["current_version"]["version_number"] == 1

    # Upload v2 (same name)
    v2_content = b"version 2 content - different bytes"
    upload2 = httpx.post(
        f"{BASE_URL}/api/v1/files/",
        headers=demo_headers,
        files={"file": (filename, io.BytesIO(v2_content), "text/plain")},
    )
    assert upload2.status_code == 201
    assert upload2.json()["data"]["id"] == file_id  # same file, not a new one
    assert upload2.json()["data"]["current_version"]["version_number"] == 2

    # Confirm version list
    versions_resp = httpx.get(
        f"{BASE_URL}/api/v1/files/{file_id}/versions/",
        headers=demo_headers,
    )
    assert versions_resp.status_code == 200
    assert len(versions_resp.json()["data"]) == 2


def test_version_specific_download_returns_correct_bytes(
    demo_headers: dict[str, str],
) -> None:
    """
    Upload two distinct versions. Download v1 → assert original bytes.
    Download v2 → assert updated bytes.
    """
    import uuid

    filename = f"bytes_test_{uuid.uuid4().hex[:8]}.txt"

    v1_content = b"this is the original v1 payload"
    v2_content = b"this is the updated v2 payload - completely different"

    upload1 = httpx.post(
        f"{BASE_URL}/api/v1/files/",
        headers=demo_headers,
        files={"file": (filename, io.BytesIO(v1_content), "text/plain")},
    )
    file_id = upload1.json()["data"]["id"]

    httpx.post(
        f"{BASE_URL}/api/v1/files/",
        headers=demo_headers,
        files={"file": (filename, io.BytesIO(v2_content), "text/plain")},
    )

    dl_v1 = httpx.get(
        f"{BASE_URL}/api/v1/files/{file_id}/versions/1/download/",
        headers=demo_headers,
    )
    assert dl_v1.status_code == 200
    assert dl_v1.content == v1_content

    dl_v2 = httpx.get(
        f"{BASE_URL}/api/v1/files/{file_id}/versions/2/download/",
        headers=demo_headers,
    )
    assert dl_v2.status_code == 200
    assert dl_v2.content == v2_content

    # Confirm the two payloads are distinct (guard against a backend key collision bug)
    assert dl_v1.content != dl_v2.content


def test_version_created_audit_entry_written(demo_headers: dict[str, str]) -> None:
    """
    Upload a file twice. Assert a VERSION_CREATED audit entry exists for the second upload.
    """
    import uuid

    filename = f"audit_version_{uuid.uuid4().hex[:8]}.txt"

    upload1 = httpx.post(
        f"{BASE_URL}/api/v1/files/",
        headers=demo_headers,
        files={"file": (filename, io.BytesIO(b"v1"), "text/plain")},
    )
    file_id = upload1.json()["data"]["id"]

    httpx.post(
        f"{BASE_URL}/api/v1/files/",
        headers=demo_headers,
        files={"file": (filename, io.BytesIO(b"v2"), "text/plain")},
    )

    audit_resp = httpx.get(
        f"{BASE_URL}/api/v1/audit/",
        headers=demo_headers,
        params={"target_id": file_id, "target_type": "file"},
    )
    assert audit_resp.status_code == 200
    actions = [entry["action"] for entry in audit_resp.json()["data"]]
    assert "UPLOAD" in actions  # first upload
    assert "VERSION_CREATED" in actions  # second upload
