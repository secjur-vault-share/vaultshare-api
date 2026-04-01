import uuid
from typing import cast

import pytest
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.audit.models import AuditAction, AuditLog
from apps.sharing.constants import PermissionLevel
from apps.sharing.services import ShareService
from apps.storage.models import File, Folder


@pytest.fixture
def owner() -> User:
    return cast(
        User,
        User.objects.create_user(
            email=f"owner-{uuid.uuid4().hex[:8]}@example.com", password="testpass123"
        ),
    )


@pytest.fixture
def recipient() -> User:
    return cast(
        User,
        User.objects.create_user(
            email=f"recipient-{uuid.uuid4().hex[:8]}@example.com", password="testpass123"
        ),
    )


@pytest.fixture
def file(owner: User) -> File:
    return File.objects.create(name="shared.txt", owner=owner)


@pytest.fixture
def folder(owner: User) -> Folder:
    return Folder.objects.create(name="shared_folder", owner=owner)


@pytest.mark.django_db
class TestShareService:
    def test_share_file_success(self, owner: User, recipient: User, file: File) -> None:
        share = ShareService.share(
            owner=owner,
            target=file,
            recipient_email=recipient.email,
            permission=PermissionLevel.VIEWER,
            ip="127.0.0.1",
        )
        assert share.shared_with == recipient
        assert share.permission == "VIEWER"
        assert AuditLog.objects.filter(target_id=file.id, action=AuditAction.SHARE).exists()

    def test_share_with_self_raises(self, owner: User, file: File) -> None:
        with pytest.raises(ValidationError, match="Cannot share with yourself"):
            ShareService.share(
                owner=owner,
                target=file,
                recipient_email=owner.email,
                permission=PermissionLevel.VIEWER,
                ip="127.0.0.1",
            )

    def test_share_user_not_found_raises(self, owner: User, file: File) -> None:
        with pytest.raises(ValidationError, match="User not found"):
            ShareService.share(
                owner=owner,
                target=file,
                recipient_email="nonexistent@example.com",
                permission=PermissionLevel.VIEWER,
                ip="127.0.0.1",
            )

    def test_revoke_share_success(self, owner: User, recipient: User, file: File) -> None:
        share = ShareService.share(
            owner=owner,
            target=file,
            recipient_email=recipient.email,
            permission=PermissionLevel.VIEWER,
            ip="127.0.0.1",
        )

        ShareService.revoke(owner=owner, share_id=share.id, target_type="file", ip="127.0.0.1")

        share.refresh_from_db()
        assert share.revoked_at is not None
        assert AuditLog.objects.filter(target_id=file.id, action=AuditAction.REVOKE).exists()

    def test_list_shared_with_me(
        self, owner: User, recipient: User, file: File, folder: Folder
    ) -> None:
        ShareService.share(
            owner=owner,
            target=file,
            recipient_email=recipient.email,
            permission=PermissionLevel.VIEWER,
            ip="127.0.0.1",
        )
        ShareService.share(
            owner=owner,
            target=folder,
            recipient_email=recipient.email,
            permission=PermissionLevel.EDITOR,
            ip="127.0.0.1",
        )

        shared = ShareService.list_shared_with_me(recipient)
        assert shared["files"].count() == 1
        assert shared["folders"].count() == 1
