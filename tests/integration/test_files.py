import io
import uuid

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import AuditAction, AuditLog
from apps.storage.models import File, FileVersion


@pytest.fixture
def user_a() -> User:
    user: User = User.objects.create_user(
        email=f"user-a-{uuid.uuid4().hex[:8]}@example.com",
        password="testpass123",
    )
    return user


@pytest.fixture
def user_b() -> User:
    user: User = User.objects.create_user(
        email=f"user-b-{uuid.uuid4().hex[:8]}@example.com",
        password="testpass123",
    )
    return user


@pytest.fixture
def client_a(user_a: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user_a)
    return client


@pytest.fixture
def client_b(user_b: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user_b)
    return client


def _unique_name(base: str = "test", ext: str = "txt") -> str:
    return f"{base}_{uuid.uuid4().hex[:8]}.{ext}"


def test_upload_creates_file_version_and_audit(client_a: APIClient, user_a: User) -> None:
    name = _unique_name()
    content = b"integration test content"
    response = client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(content), "name": name},
        format="multipart",
    )
    assert response.status_code == 201
    file_id = response.json()["data"]["id"]

    assert File.objects.filter(pk=file_id).exists()
    assert FileVersion.objects.filter(file_id=file_id, version_number=1).exists()
    assert AuditLog.objects.filter(target_id=file_id, action=AuditAction.UPLOAD).exists()


def test_download_returns_correct_bytes(client_a: APIClient, user_a: User) -> None:
    name = _unique_name()
    content = b"download round-trip payload"
    upload = client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(content), "name": name},
        format="multipart",
    )
    file_id = upload.json()["data"]["id"]

    dl = client_a.get(f"/api/v1/files/{file_id}/download/")
    assert dl.status_code == 200
    assert dl.getvalue() == content


def test_soft_delete_sets_deleted_at(client_a: APIClient, user_a: User) -> None:
    name = _unique_name()
    upload = client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"to be deleted"), "name": name},
        format="multipart",
    )
    file_id = upload.json()["data"]["id"]

    response = client_a.delete(f"/api/v1/files/{file_id}/")
    assert response.status_code == 204

    file = File.objects.get(pk=file_id)
    assert file.deleted_at is not None


def test_deleted_file_absent_from_list(client_a: APIClient, user_a: User) -> None:
    name = _unique_name()
    upload = client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"list test"), "name": name},
        format="multipart",
    )
    file_id = upload.json()["data"]["id"]

    client_a.delete(f"/api/v1/files/{file_id}/")

    listing = client_a.get("/api/v1/files/")
    file_ids = [f["id"] for f in listing.json()["data"]]
    assert file_id not in file_ids


def test_non_owner_cannot_download(
    client_a: APIClient,
    client_b: APIClient,
    user_a: User,
) -> None:
    name = _unique_name()
    upload = client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"owner only"), "name": name},
        format="multipart",
    )
    file_id = upload.json()["data"]["id"]

    dl = client_b.get(f"/api/v1/files/{file_id}/download/")
    assert dl.status_code == 403


def test_audit_log_on_download(client_a: APIClient, user_a: User) -> None:
    name = _unique_name()
    upload = client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"audit download test"), "name": name},
        format="multipart",
    )
    file_id = upload.json()["data"]["id"]

    client_a.get(f"/api/v1/files/{file_id}/download/")

    assert AuditLog.objects.filter(target_id=file_id, action=AuditAction.DOWNLOAD).exists()


def test_version_list_endpoint(client_a: APIClient, user_a: User) -> None:
    name = _unique_name()
    upload = client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"v1"), "name": name},
        format="multipart",
    )
    file_id = upload.json()["data"]["id"]

    client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"v2"), "name": name},
        format="multipart",
    )

    resp = client_a.get(f"/api/v1/files/{file_id}/versions/")
    assert resp.status_code == 200
    versions = resp.json()["data"]
    assert len(versions) == 2
    assert [v["version_number"] for v in versions] == [1, 2]


def test_version_download_endpoint_returns_v1_bytes(client_a: APIClient, user_a: User) -> None:
    name = _unique_name()
    client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"first"), "name": name},
        format="multipart",
    )
    upload2 = client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"second"), "name": name},
        format="multipart",
    )
    file_id = upload2.json()["data"]["id"]

    resp = client_a.get(f"/api/v1/files/{file_id}/versions/1/download/")
    assert resp.status_code == 200
    assert resp.getvalue() == b"first"


def test_version_download_endpoint_returns_v2_bytes(client_a: APIClient, user_a: User) -> None:
    name = _unique_name()
    client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"first"), "name": name},
        format="multipart",
    )
    upload2 = client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"second"), "name": name},
        format="multipart",
    )
    file_id = upload2.json()["data"]["id"]

    resp = client_a.get(f"/api/v1/files/{file_id}/versions/2/download/")
    assert resp.status_code == 200
    assert resp.getvalue() == b"second"


def test_version_list_returns_403_for_non_owner_without_share(
    client_a: APIClient, client_b: APIClient, user_a: User
) -> None:
    name = _unique_name()
    upload = client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"v1"), "name": name},
        format="multipart",
    )
    file_id = upload.json()["data"]["id"]

    resp = client_b.get(f"/api/v1/files/{file_id}/versions/")
    assert resp.status_code == 403


def test_version_download_returns_403_for_non_owner_without_share(
    client_a: APIClient, client_b: APIClient, user_a: User
) -> None:
    name = _unique_name()
    upload = client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"v1"), "name": name},
        format="multipart",
    )
    file_id = upload.json()["data"]["id"]

    resp = client_b.get(f"/api/v1/files/{file_id}/versions/1/download/")
    assert resp.status_code == 403


def test_version_download_returns_404_for_invalid_version(
    client_a: APIClient, user_a: User
) -> None:
    name = _unique_name()
    upload = client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"v1"), "name": name},
        format="multipart",
    )
    file_id = upload.json()["data"]["id"]

    resp = client_a.get(f"/api/v1/files/{file_id}/versions/99/download/")
    assert resp.status_code == 404


def test_file_serializer_includes_version_count(client_a: APIClient, user_a: User) -> None:
    name = _unique_name()
    upload1 = client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"v1"), "name": name},
        format="multipart",
    )
    file_id = upload1.json()["data"]["id"]

    client_a.post(
        "/api/v1/files/",
        {"file": io.BytesIO(b"v2"), "name": name},
        format="multipart",
    )

    resp = client_a.get("/api/v1/files/")
    files = resp.json()["data"]
    target = next(f for f in files if f["id"] == file_id)
    assert target["version_count"] == 2
