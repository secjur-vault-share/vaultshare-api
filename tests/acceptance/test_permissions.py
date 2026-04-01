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


@pytest.fixture(scope="module")
def alice_headers() -> dict[str, str]:
    return get_auth_headers("alice@vaultshare.io", "alice1234")


@pytest.fixture(scope="module")
def bob_headers() -> dict[str, str]:
    return get_auth_headers("bob@vaultshare.io", "bob1234")


def test_shared_with_me_listing(
    demo_headers: dict[str, str],
    alice_headers: dict[str, str],
) -> None:
    # Based on seed: demo shared readme.txt with alice
    response = httpx.get(
        f"{BASE_URL}/api/v1/shared-with-me/",
        headers=alice_headers,
    )
    assert response.status_code == 200
    files = response.json()["data"]["files"]
    shared_filenames = [f["file"]["name"] for f in files]
    assert "readme.txt" in shared_filenames

    # Check that alice can see it in regular listing too (if folder_id=None)
    listing = httpx.get(
        f"{BASE_URL}/api/v1/files/",
        headers=alice_headers,
    )
    assert listing.status_code == 200
    filenames = [f["name"] for f in listing.json()["data"]]
    assert "readme.txt" in filenames


def test_permission_enforcement_viewer(
    demo_headers: dict[str, str],
    alice_headers: dict[str, str],
) -> None:
    # alice is VIEWER of readme.txt
    response = httpx.get(
        f"{BASE_URL}/api/v1/shared-with-me/",
        headers=alice_headers,
    )
    readme_share = next(
        f for f in response.json()["data"]["files"] if f["file"]["name"] == "readme.txt"
    )
    file_id = readme_share["file"]["id"]

    # Download should work (VIEWER level)
    download = httpx.get(
        f"{BASE_URL}/api/v1/files/{file_id}/download/",
        headers=alice_headers,
    )
    assert download.status_code == 200

    # Delete should fail (OWNER level required)
    delete = httpx.delete(
        f"{BASE_URL}/api/v1/files/{file_id}/",
        headers=alice_headers,
    )
    assert delete.status_code == 403
    assert delete.json()["error"]["code"] == "PERMISSION_DENIED"


def test_permission_enforcement_unauthorized(
    alice_headers: dict[str, str],
    bob_headers: dict[str, str],
) -> None:
    # alice has data.csv. bob has no access to it.
    alice_files = httpx.get(
        f"{BASE_URL}/api/v1/files/",
        headers=alice_headers,
    )
    data_csv = next(f for f in alice_files.json()["data"] if f["name"] == "data.csv")
    file_id = data_csv["id"]

    # bob tries to download
    download = httpx.get(
        f"{BASE_URL}/api/v1/files/{file_id}/download/",
        headers=bob_headers,
    )
    assert download.status_code == 403
    assert download.json()["error"]["code"] == "PERMISSION_DENIED"


def test_share_flow_and_audit(
    alice_headers: dict[str, str],
    bob_headers: dict[str, str],
) -> None:
    # alice shares data.csv with bob
    alice_files = httpx.get(
        f"{BASE_URL}/api/v1/files/",
        headers=alice_headers,
    )
    data_csv = next(f for f in alice_files.json()["data"] if f["name"] == "data.csv")
    file_id = data_csv["id"]

    share_payload = {
        "recipient_email": "bob@vaultshare.io",
        "permission": "VIEWER",
    }
    share_response = httpx.post(
        f"{BASE_URL}/api/v1/shares/files/{file_id}/",
        headers=alice_headers,
        json=share_payload,
    )
    assert share_response.status_code == 201
    share_id = share_response.json()["data"]["id"]

    # Verify bob now has access
    bob_shared = httpx.get(
        f"{BASE_URL}/api/v1/shared-with-me/",
        headers=bob_headers,
    )
    shared_filenames = [f["file"]["name"] for f in bob_shared.json()["data"]["files"]]
    assert "data.csv" in shared_filenames

    # Revoke share
    revoke = httpx.delete(
        f"{BASE_URL}/api/v1/shares/{share_id}/",
        headers=alice_headers,
        params={"type": "file"},
    )
    assert revoke.status_code == 204

    # Verify bob lost access
    bob_shared_post = httpx.get(
        f"{BASE_URL}/api/v1/shared-with-me/",
        headers=bob_headers,
    )
    shared_filenames_post = [f["file"]["name"] for f in bob_shared_post.json()["data"]["files"]]
    assert "data.csv" not in shared_filenames_post

    # Check audit log for SHARE and REVOKE
    audit = httpx.get(
        f"{BASE_URL}/api/v1/audit/",
        headers=alice_headers,
        params={"target_id": file_id, "target_type": "file"},
    )
    assert audit.status_code == 200
    actions = [entry["action"] for entry in audit.json()["data"]]
    assert "SHARE" in actions
    assert "REVOKE" in actions
