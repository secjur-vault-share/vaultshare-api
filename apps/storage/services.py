import mimetypes
import uuid
from pathlib import Path
from typing import BinaryIO, cast

from django.db import IntegrityError, models, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.accounts.models import User
from apps.audit.models import AuditAction
from apps.audit.services import AuditService
from apps.sharing.constants import PermissionLevel
from apps.sharing.services import PermissionService

from .backends import get_storage_backend
from .models import File, FileVersion, Folder


class FileService:
    @staticmethod
    @transaction.atomic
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

        # 1. Search for potential files to version (same name in same folder)
        candidates = File.objects.select_for_update().filter(
            name=safe_name,
            folder=folder,
            deleted_at__isnull=True,
        )

        existing_file = None

        # Priority 1: A file with this name that the uploader owns.
        for cand in candidates:
            if cand.owner_id == owner.pk:
                existing_file = cand
                break

        # Priority 2: A file with this name that the uploader has EDITOR access to.
        # This handles the case where an editor versions another user's file.
        if not existing_file:
            for cand in candidates:
                effective = PermissionService.resolve(owner, cand)
                if effective and effective >= PermissionLevel.EDITOR:
                    existing_file = cand
                    break

        if existing_file:
            # If we found a file to version, we MUST have EDITOR permission on it.
            # (Already checked in Priority 2, but require handles the audit 
            # path if needed)
            PermissionService.require(owner, existing_file, PermissionLevel.EDITOR)
            file = existing_file
            last_version = file.current_version
            version_number = (last_version.version_number + 1) if last_version else 1
            action = AuditAction.VERSION_CREATED
        else:
            # 2. Creating a NEW file.
            if folder:
                # To create a NEW file in a folder, the user MUST have EDITOR permission on the folder.
                PermissionService.require(owner, folder, PermissionLevel.EDITOR)

            try:
                # Use a sub-transaction to handle the IntegrityError gracefully
                with transaction.atomic():
                    file = File.objects.create(
                        name=safe_name,
                        owner=owner,
                        folder=folder,
                        mime_type=mime_type,
                    )
                version_number = 1
                action = AuditAction.UPLOAD
            except IntegrityError:
                # Race condition: someone (likely the same uploader) created the file simultaneously
                file = (
                    File.objects.select_for_update()
                    .filter(
                        name=safe_name,
                        folder=folder,
                        owner=owner,
                        deleted_at__isnull=True,
                    )
                    .get()
                )
                last_version = file.current_version
                version_number = (last_version.version_number + 1) if last_version else 1
                action = AuditAction.VERSION_CREATED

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
            action=action,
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

        PermissionService.require(user, file, PermissionLevel.VIEWER)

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

        PermissionService.require(user, file, PermissionLevel.OWNER)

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
    ) -> models.QuerySet[File]:
        from typing import Any

        from apps.sharing.models import FileShare

        query_folder_id = cast(Any, folder_id)

        owned = File.objects.filter(
            owner=user,
            folder_id=query_folder_id,
            deleted_at__isnull=True,
        )

        shared_file_ids = FileShare.objects.filter(
            shared_with=user,
            revoked_at__isnull=True,
            file__folder_id=query_folder_id,
            file__deleted_at__isnull=True,
        ).values_list("file_id", flat=True)

        shared = File.objects.filter(
            pk__in=shared_file_ids,
            deleted_at__isnull=True,
        )

        qs = (owned | shared).distinct()

        # Check if user has a folder share granting access to this folder
        if folder_id is not None:
            folder = Folder.objects.filter(pk=folder_id, deleted_at__isnull=True).first()
            if folder is not None:
                effective = PermissionService.resolve(user, folder)
                if effective is not None:
                    # User has access to the folder — show all active files in it
                    folder_files = File.objects.filter(
                        folder_id=folder_id,
                        deleted_at__isnull=True,
                    )
                    qs = (qs | folder_files).distinct()

        return qs.select_related("current_version").annotate(version_count=models.Count("versions"))

    @staticmethod
    def list_versions(
        *,
        user: User,
        file_id: uuid.UUID,
    ) -> models.QuerySet[FileVersion]:
        """
        Returns all versions of a file, ordered by version_number ascending.
        Requires at least VIEWER permission on the file.
        Does NOT write an audit entry — listing versions is a read-only metadata
        operation equivalent to loading file metadata.
        """
        try:
            file = File.objects.get(pk=file_id, deleted_at__isnull=True)
        except File.DoesNotExist:
            raise NotFound("File not found.") from None

        PermissionService.require(user, file, PermissionLevel.VIEWER)

        return file.versions.order_by("version_number")

    @staticmethod
    def download_version(
        *,
        user: User,
        file_id: uuid.UUID,
        version_number: int,
        ip: str | None,
    ) -> tuple[File, FileVersion, BinaryIO]:
        """
        Downloads a specific version of a file by version number.
        Requires at least VIEWER permission on the file.
        Emits AuditAction.VERSION_DOWNLOADED.
        """
        try:
            file = File.objects.get(pk=file_id, deleted_at__isnull=True)
        except File.DoesNotExist:
            raise NotFound("File not found.") from None

        PermissionService.require(user, file, PermissionLevel.VIEWER)

        try:
            version = file.versions.get(version_number=version_number)
        except FileVersion.DoesNotExist:
            raise NotFound(f"Version {version_number} not found.") from None

        backend = get_storage_backend()
        stream = backend.retrieve(version.storage_key)

        AuditService.append(
            actor=user,
            action=AuditAction.VERSION_DOWNLOADED,
            target_type="file",
            target_id=file.id,
            target_name=file.name,
            ip=ip,
            version_number=version_number,
        )

        return file, version, stream
