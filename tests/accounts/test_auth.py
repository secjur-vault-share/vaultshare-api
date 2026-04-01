import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.mark.django_db
def test_register_user(api_client: APIClient) -> None:
    url = reverse("register")
    data = {"email": "test@vaultshare.local", "password": "StrongPassword123"}
    response = api_client.post(url, data, format="json")

    assert response.status_code == status.HTTP_201_CREATED
    assert "data" in response.data
    assert response.data["data"]["email"] == "test@vaultshare.local"
    assert "id" in response.data["data"]

    # Verify db
    user = User.objects.get(email="test@vaultshare.local")
    assert user.storage_quota_bytes > 0


@pytest.mark.django_db
def test_register_duplicate_email(api_client: APIClient) -> None:
    User.objects.create_user(email="test@vaultshare.local", password="abc")

    url = reverse("register")
    data = {"email": "test@vaultshare.local", "password": "StrongPassword123"}
    response = api_client.post(url, data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "error" in response.data
    assert response.data["error"]["code"] == "VALIDATION_FAILED"


@pytest.mark.django_db
def test_login_and_refresh(api_client: APIClient) -> None:
    User.objects.create_user(email="login@vaultshare.local", password="StrongPassword123")

    # 1. Login
    login_url = reverse("login")
    response = api_client.post(
        login_url,
        {"email": "login@vaultshare.local", "password": "StrongPassword123"},
        format="json",
    )
    assert response.status_code == status.HTTP_200_OK
    assert "data" in response.data

    tokens = response.data["data"]
    assert "access" in tokens
    assert "refresh" in tokens

    # 2. Refresh
    refresh_url = reverse("token_refresh")
    refresh_response = api_client.post(refresh_url, {"refresh": tokens["refresh"]}, format="json")
    assert refresh_response.status_code == status.HTTP_200_OK
    assert "data" in refresh_response.data
    assert "access" in refresh_response.data["data"]
