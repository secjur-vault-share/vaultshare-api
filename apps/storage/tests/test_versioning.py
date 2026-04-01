import io
import uuid
import pytest
from apps.accounts.models import User
from apps.audit.models import AuditAction, AuditLog
from apps.storage.models import File, FileVersion
from apps.storage.services import FileService

@pytest.fixture
def user() -> User:
    return User.objects.create_user(
        email=f"tester-{uuid.uuid4().hex[:8]}@example.com", password="testpass123"
    )

@pytest.mark.django_db
class TestFileVersioning:
    def test_upload_creates_first_version(self, user: User) -> None:
        content = b"version 1 content"
        file = FileService.upload(
            owner=user,
            file_obj=io.BytesIO(content),
            name="test.txt",
            folder=None,
            ip="127.0.0.1"
        )
        assert file.versions.count() == 1
        assert file.current_version.version_number == 1
        assert AuditLog.objects.filter(target_id=file.id, action=AuditAction.UPLOAD).exists()

    def test_upload_same_name_creates_new_version(self, user: User) -> None:
        name = "test.txt"
        FileService.upload(
            owner=user,
            file_obj=io.BytesIO(b"content v1"),
            name=name,
            folder=None,
            ip="127.0.0.1"
        )
        
        file = FileService.upload(
            owner=user,
            file_obj=io.BytesIO(b"content v2"),
            name=name,
            folder=None,
            ip="127.0.0.1"
        )
        
        assert File.objects.count() == 1
        assert file.versions.count() == 2
        assert file.current_version.version_number == 2
        assert AuditLog.objects.filter(target_id=file.id, action=AuditAction.VERSION_CREATED).exists()

    def test_upload_different_folders_unique_files(self, user: User) -> None:
        from apps.storage.models import Folder
        f1 = Folder.objects.create(name="folder1", owner=user)
        f2 = Folder.objects.create(name="folder2", owner=user)
        
        FileService.upload(owner=user, file_obj=io.BytesIO(b"c1"), name="test.txt", folder=f1, ip="127.0.0.1")
        FileService.upload(owner=user, file_obj=io.BytesIO(b"c2"), name="test.txt", folder=f2, ip="127.0.0.1")
        
        assert File.objects.count() == 2
        assert FileVersion.objects.count() == 2
