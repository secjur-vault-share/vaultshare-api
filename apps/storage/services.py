import mimetypes
import uuid
from pathlib import Path
from typing import BinaryIO

from django.db.models import QuerySet
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.models import User
from apps.audit.models import AuditAction
from apps.audit.services import AuditService

from .backends import get_storage_backend
from .models import File, FileVersion, Folder


class FileService:
    @staticmethod
    def upload(
        *,
        owner: User,
        file_obj: BinaryIO,
        name: str,
        folder: Folder | None,
        ip: str | None,
    ) -> File:
        safe_name = Path(name).name
        if not safe_name:
            raise ValidationError("Invalid filename.")

        mime_type, _ = mimetypes.guess_type(safe_name)
        if not mime_type:
            mime_type = "application/octet-stream"

        file_obj.seek(0, 2)
        size_bytes = file_obj.tell()
        file_obj.seek(0)

        file = File.objects.create(
            name=safe_name,
            owner=owner,
            folder=folder,
            mime_type=mime_type,
        )

        version_number = 1
        storage_key = f"{owner.id}/{file.id}/{version_number}/{safe_name}"

        file_obj.seek(0)
        backend = get_storage_backend()
        backend.save(storage_key, file_obj)

        version = FileVersion.objects.create(
            file=file,
            version_number=version_number,
            storage_key=storage_key,
            size_bytes=size_bytes,
            created_by=owner,
        )

        file.current_version = version
        file.save()

        AuditService.append(
            actor=owner,
            action=AuditAction.UPLOAD,
            target_type="file",
            target_id=file.id,
            target_name=file.name,
            ip=ip,
        )

        return file

    @staticmethod
    def download(
        *,
        user: User,
        file_id: uuid.UUID,
        ip: str | None,
    ) -> tuple[File, FileVersion, BinaryIO]:
        try:
            file = File.objects.select_related("current_version").get(
                pk=file_id, deleted_at__isnull=True
            )
        except File.DoesNotExist:
            raise NotFound("File not found.") from None

        # Phase 3 inline ownership check (replaced by PermissionService in Phase 4)
        if file.owner_id != user.pk:
            raise PermissionDenied("You do not have permission to access this file.")

        version = file.current_version
        if version is None:
            raise NotFound("File has no version.")

        backend = get_storage_backend()
        stream = backend.retrieve(version.storage_key)

        AuditService.append(
            actor=user,
            action=AuditAction.DOWNLOAD,
            target_type="file",
            target_id=file.id,
            target_name=file.name,
            ip=ip,
        )

        return file, version, stream

    @staticmethod
    def soft_delete(
        *,
        user: User,
        file_id: uuid.UUID,
        ip: str | None,
    ) -> None:
        try:
            file = File.objects.get(pk=file_id, deleted_at__isnull=True)
        except File.DoesNotExist:
            raise NotFound("File not found.") from None

        # Phase 3 inline ownership check (replaced by PermissionService in Phase 4)
        if file.owner_id != user.pk:
            raise PermissionDenied("You do not have permission to delete this file.")

        file.deleted_at = timezone.now()
        file.save()

        AuditService.append(
            actor=user,
            action=AuditAction.DELETE,
            target_type="file",
            target_id=file.id,
            target_name=file.name,
            ip=ip,
        )

    @staticmethod
    def list(
        *,
        user: User,
        folder_id: uuid.UUID | str | None,
    ) -> QuerySet[File]:
        qs = File.objects.filter(
            owner=user,
            deleted_at__isnull=True,
        )
        if folder_id is not None:
            qs = qs.filter(folder_id=folder_id)
        else:
            qs = qs.filter(folder__isnull=True)
        return qs.select_related("current_version")
