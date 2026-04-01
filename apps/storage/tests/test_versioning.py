import io
import uuid
from typing import cast

import pytest
from rest_framework.exceptions import NotFound, PermissionDenied

from apps.accounts.models import User
from apps.audit.models import AuditAction, AuditLog
from apps.sharing.constants import PermissionLevel
from apps.sharing.services import ShareService
from apps.storage.models import File, FileVersion, Folder
from apps.storage.services import FileService


@pytest.fixture
def user() -> User:
    return cast(
        User,
        User.objects.create_user(
            email=f"tester-{uuid.uuid4().hex[:8]}@example.com", password="testpass123"
        ),
    )


@pytest.mark.django_db
class TestFileVersioning:
    def test_upload_creates_first_version(self, user: User) -> None:
        content = b"version 1 content"
        file = FileService.upload(
            owner=user, file_obj=io.BytesIO(content), name="test.txt", folder=None, ip="127.0.0.1"
        )
        assert file.versions.count() == 1
        assert file.current_version is not None
        assert file.current_version.version_number == 1
        assert AuditLog.objects.filter(target_id=file.id, action=AuditAction.UPLOAD).exists()

    def test_upload_same_name_creates_new_version(self, user: User) -> None:
        name = "test.txt"
        FileService.upload(
            owner=user, file_obj=io.BytesIO(b"content v1"), name=name, folder=None, ip="127.0.0.1"
        )

        file = FileService.upload(
            owner=user, file_obj=io.BytesIO(b"content v2"), name=name, folder=None, ip="127.0.0.1"
        )

        assert File.objects.count() == 1
        assert file.versions.count() == 2
        assert file.current_version is not None
        assert file.current_version.version_number == 2
        assert AuditLog.objects.filter(
            target_id=file.id, action=AuditAction.VERSION_CREATED
        ).exists()

    def test_upload_different_folders_unique_files(self, user: User) -> None:
        from apps.storage.models import Folder

        f1 = Folder.objects.create(name="folder1", owner=user)
        f2 = Folder.objects.create(name="folder2", owner=user)

        FileService.upload(
            owner=user, file_obj=io.BytesIO(b"c1"), name="test.txt", folder=f1, ip="127.0.0.1"
        )
        FileService.upload(
            owner=user, file_obj=io.BytesIO(b"c2"), name="test.txt", folder=f2, ip="127.0.0.1"
        )

        assert File.objects.count() == 2
        assert FileVersion.objects.count() == 2

    def test_list_versions_returns_all_versions(self, user: User) -> None:
        file = FileService.upload(
            owner=user,
            file_obj=io.BytesIO(b"v1"),
            name="v.txt",
            folder=None,
            ip="127.0.0.1",
        )
        FileService.upload(
            owner=user,
            file_obj=io.BytesIO(b"v2"),
            name="v.txt",
            folder=None,
            ip="127.0.0.1",
        )

        versions = FileService.list_versions(user=user, file_id=file.id)
        assert versions.count() == 2
        assert list(versions.values_list("version_number", flat=True)) == [1, 2]

    def test_list_versions_requires_viewer_permission(self, user: User) -> None:
        other_user = User.objects.create_user(email="other@ex.com", password="pw")
        file = FileService.upload(
            owner=user, file_obj=io.BytesIO(b"v1"), name="v.txt", folder=None, ip="127.0.0.1"
        )

        with pytest.raises(PermissionDenied):
            FileService.list_versions(user=other_user, file_id=file.id)

    def test_download_version_returns_correct_stream(self, user: User) -> None:
        file = FileService.upload(
            owner=user, file_obj=io.BytesIO(b"v1 bytes"), name="v.txt", folder=None, ip="127.0.0.1"
        )
        FileService.upload(
            owner=user, file_obj=io.BytesIO(b"v2 bytes"), name="v.txt", folder=None, ip="127.0.0.1"
        )

        _, v1, s1 = FileService.download_version(
            user=user, file_id=file.id, version_number=1, ip="127.0.0.1"
        )
        assert s1.read() == b"v1 bytes"
        assert v1.version_number == 1

        _, v2, s2 = FileService.download_version(
            user=user, file_id=file.id, version_number=2, ip="127.0.0.1"
        )
        assert s2.read() == b"v2 bytes"
        assert v2.version_number == 2

    def test_download_version_emits_audit_with_version_number(self, user: User) -> None:
        file = FileService.upload(
            owner=user, file_obj=io.BytesIO(b"v1"), name="v.txt", folder=None, ip="127.0.0.1"
        )

        FileService.download_version(user=user, file_id=file.id, version_number=1, ip="127.0.0.1")

        audit = AuditLog.objects.filter(
            action=AuditAction.VERSION_DOWNLOADED, target_id=file.id
        ).first()
        assert audit is not None
        assert audit.metadata["version_number"] == 1

    def test_download_version_requires_viewer_permission(self, user: User) -> None:
        other_user = User.objects.create_user(email="other2@ex.com", password="pw")
        file = FileService.upload(
            owner=user, file_obj=io.BytesIO(b"v1"), name="v.txt", folder=None, ip="127.0.0.1"
        )

        with pytest.raises(PermissionDenied):
            FileService.download_version(
                user=other_user, file_id=file.id, version_number=1, ip="127.0.0.1"
            )

    def test_download_version_not_found_raises_404(self, user: User) -> None:
        file = FileService.upload(
            owner=user, file_obj=io.BytesIO(b"v1"), name="v.txt", folder=None, ip="127.0.0.1"
        )

        with pytest.raises(NotFound):
            FileService.download_version(
                user=user, file_id=file.id, version_number=99, ip="127.0.0.1"
            )

    def test_download_version_on_deleted_file_raises_404(self, user: User) -> None:
        file = FileService.upload(
            owner=user, file_obj=io.BytesIO(b"v1"), name="v.txt", folder=None, ip="127.0.0.1"
        )
        FileService.soft_delete(user=user, file_id=file.id, ip="127.0.0.1")

        with pytest.raises(NotFound):
            FileService.download_version(
                user=user, file_id=file.id, version_number=1, ip="127.0.0.1"
            )

    def test_upload_version_in_shared_folder(self, user: User) -> None:
        editor = User.objects.create_user(email="editor@ex.com", password="pw")
        folder = Folder.objects.create(name="shared", owner=user)
        ShareService.share(
            owner=user,
            target=folder,
            recipient_email=editor.email,
            permission=PermissionLevel.EDITOR,
            ip="127.0.0.1",
        )

        # User uploads v1
        file = FileService.upload(
            owner=user, file_obj=io.BytesIO(b"v1"), name="f.txt", folder=folder, ip="127.0.0.1"
        )

        # Editor uploads v2
        FileService.upload(
            owner=editor, file_obj=io.BytesIO(b"v2"), name="f.txt", folder=folder, ip="127.0.0.1"
        )

        file.refresh_from_db()
        assert file.versions.count() == 2
        assert file.current_version is not None
        assert file.current_version.version_number == 2
        assert file.current_version.created_by == editor
