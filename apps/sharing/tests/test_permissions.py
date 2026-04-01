import uuid
from typing import cast

import pytest
from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import User
from apps.sharing.constants import PermissionLevel
from apps.sharing.models import FileShare, FolderShare
from apps.sharing.services import PermissionService
from apps.storage.models import File, Folder


@pytest.fixture
def user() -> User:
    user = User.objects.create_user(
        email=f"tester-{uuid.uuid4().hex[:8]}@example.com", password="testpass123"
    )
    return cast(User, user)


@pytest.fixture
def other_user() -> User:
    user = User.objects.create_user(
        email=f"other-{uuid.uuid4().hex[:8]}@example.com", password="testpass123"
    )
    return cast(User, user)


@pytest.fixture
def folder(user: User) -> Folder:
    return Folder.objects.create(name="Top Folder", owner=user)


@pytest.fixture
def subfolder(user: User, folder: Folder) -> Folder:
    return Folder.objects.create(name="Sub Folder", owner=user, parent=folder)


@pytest.fixture
def file_in_subfolder(user: User, subfolder: Folder) -> File:
    return File.objects.create(name="test.txt", owner=user, folder=subfolder)


@pytest.mark.django_db
class TestPermissionService:
    def test_owner_has_owner_permission(self, user: User, folder: Folder) -> None:
        assert PermissionService.resolve(user, folder) == PermissionLevel.OWNER

    def test_direct_file_share(self, user: User, other_user: User, file_in_subfolder: File) -> None:
        FileShare.objects.create(
            file=file_in_subfolder,
            shared_with=other_user,
            shared_by=user,
            permission="VIEWER",
        )
        assert PermissionService.resolve(other_user, file_in_subfolder) == PermissionLevel.VIEWER

    def test_inherited_folder_share(
        self, user: User, other_user: User, folder: Folder, file_in_subfolder: File
    ) -> None:
        FolderShare.objects.create(
            folder=folder,
            shared_with=other_user,
            shared_by=user,
            permission="EDITOR",
        )
        # Inherits from top folder
        assert PermissionService.resolve(other_user, file_in_subfolder) == PermissionLevel.EDITOR

    def test_most_permissive_wins(
        self, user: User, other_user: User, folder: Folder, file_in_subfolder: File
    ) -> None:
        # Inherited VIEWER
        FolderShare.objects.create(
            folder=folder,
            shared_with=other_user,
            shared_by=user,
            permission="VIEWER",
        )
        # Direct EDITOR
        FileShare.objects.create(
            file=file_in_subfolder,
            shared_with=other_user,
            shared_by=user,
            permission="EDITOR",
        )
        assert PermissionService.resolve(other_user, file_in_subfolder) == PermissionLevel.EDITOR

    def test_revoked_share_ignored(self, user: User, other_user: User, folder: Folder) -> None:
        from django.utils import timezone

        FolderShare.objects.create(
            folder=folder,
            shared_with=other_user,
            shared_by=user,
            permission="OWNER",
            revoked_at=timezone.now(),
        )
        assert PermissionService.resolve(other_user, folder) is None

    def test_require_raises_permission_denied(self, other_user: User, folder: Folder) -> None:
        with pytest.raises(PermissionDenied):
            PermissionService.require(other_user, folder, PermissionLevel.VIEWER)

    def test_require_passes_on_correct_level(
        self, user: User, other_user: User, folder: Folder
    ) -> None:
        FolderShare.objects.create(
            folder=folder,
            shared_with=other_user,
            shared_by=user,
            permission="EDITOR",
        )
        # Should NOT raise
        PermissionService.require(other_user, folder, PermissionLevel.VIEWER)
        PermissionService.require(other_user, folder, PermissionLevel.EDITOR)

        # Should raise for OWNER
        with pytest.raises(PermissionDenied):
            PermissionService.require(other_user, folder, PermissionLevel.OWNER)

    def test_folder_owner_inherits_owner_on_files_uploaded_by_editors(
        self, user: User, other_user: User, folder: Folder
    ) -> None:
        # Give other_user EDITOR permission on folder
        FolderShare.objects.create(
            folder=folder,
            shared_with=other_user,
            shared_by=user,
            permission="EDITOR",
        )

        # other_user uploads a file to the folder
        file = File.objects.create(name="editor_file.txt", owner=other_user, folder=folder)

        # Folder owner (user) should have OWNER permission on this file
        assert PermissionService.resolve(user, file) == PermissionLevel.OWNER
