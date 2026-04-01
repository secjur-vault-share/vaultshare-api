import uuid
from typing import TYPE_CHECKING

from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.models import User
from apps.audit.models import AuditAction
from apps.audit.services import AuditService
from apps.sharing.constants import PermissionLevel

if TYPE_CHECKING:
    from apps.sharing.models import FileShare, FolderShare
    from apps.storage.models import File, Folder


class PermissionService:
    @staticmethod
    def resolve(user: User, target: "File | Folder") -> PermissionLevel | None:
        """
        Returns the effective permission level the user has on the target,
        or None if no access.

        Resolution order:
        1. Owner of target → OWNER
        2. Owner of any ancestor folder → OWNER
        3. Direct share on the target (FileShare or FolderShare)
        4. Inherited share from parent folder (FolderShare on any ancestor)
        5. Most permissive wins across all sources
        """
        from apps.sharing.models import FileShare, FolderShare
        from apps.storage.models import File

        # 1 & 2. Owner checks (including ancestors)
        # Note: This loop incurs O(N) queries due to Adjacency List.
        # This is a documented trade-off in the V1 hierarchy.
        ancestor_ids = []
        current = target.folder if isinstance(target, File) else target.parent
        while current is not None:
            if current.owner_id == user.pk:
                return PermissionLevel.OWNER
            ancestor_ids.append(current.pk)
            current = current.parent

        if target.owner_id == user.pk:
            return PermissionLevel.OWNER

        levels: list[PermissionLevel] = []

        # 3. Direct share check
        share_obj: FileShare | FolderShare | None
        if isinstance(target, File):
            share_obj = FileShare.objects.filter(
                file=target, shared_with=user, revoked_at__isnull=True
            ).first()
        else:
            share_obj = FolderShare.objects.filter(
                folder=target, shared_with=user, revoked_at__isnull=True
            ).first()

        if share_obj:
            level = getattr(PermissionLevel, share_obj.permission, None)
            if level:
                levels.append(level)

        # 4. Inherited folder share check
        if ancestor_ids:
            inherited_shares = FolderShare.objects.filter(
                folder_id__in=ancestor_ids,
                shared_with=user,
                revoked_at__isnull=True,
            )
            for inherited_share in inherited_shares:
                level = getattr(PermissionLevel, inherited_share.permission, None)
                if level:
                    levels.append(level)

        # 5. Conflict resolution
        if not levels:
            return None
        return max(levels)

    @staticmethod
    def require(
        user: User,
        target: "File | Folder",
        minimum_level: PermissionLevel,
    ) -> None:
        """
        Raises PermissionDenied if the user's effective permission on the target
        is below minimum_level, or if the user has no access at all.
        """
        effective = PermissionService.resolve(user, target)
        if effective is None or effective < minimum_level:
            raise PermissionDenied("You do not have permission to perform this action.")


class ShareService:
    @staticmethod
    @transaction.atomic
    def share(
        *,
        owner: User,
        target: "File | Folder",
        recipient_email: str,
        permission: PermissionLevel,
        ip: str | None,
    ) -> "FileShare | FolderShare":
        """
        Shares a file or folder with another user.
        """
        try:
            recipient = User.objects.get(email=recipient_email)
        except User.DoesNotExist:
            raise ValidationError({"recipient_email": ["User not found."]}) from None

        if recipient.pk == owner.pk:
            raise ValidationError({"recipient_email": ["Cannot share with yourself."]})

        PermissionService.require(owner, target, PermissionLevel.OWNER)

        from apps.sharing.models import FileShare, FolderShare
        from apps.storage.models import File

        share: FileShare | FolderShare
        try:
            if isinstance(target, File):
                share = FileShare.objects.create(
                    file=target,
                    shared_with=recipient,
                    shared_by=owner,
                    permission=permission.name,
                )
            else:
                share = FolderShare.objects.create(
                    folder=target,
                    shared_with=recipient,
                    shared_by=owner,
                    permission=permission.name,
                )
        except IntegrityError:
            raise ValidationError(
                {"recipient_email": ["This file/folder is already shared with this user."]}
            ) from None

        AuditService.append(
            actor=owner,
            action=AuditAction.SHARE,
            target_type="file" if isinstance(target, File) else "folder",
            target_id=target.id,
            target_name=target.name,
            ip=ip,
            shared_with=recipient.email,
            permission=permission.name,
        )

        return share

    @staticmethod
    @transaction.atomic
    def revoke(
        *,
        owner: User,
        share_id: uuid.UUID,
        target_type: str,
        ip: str | None,
    ) -> None:
        """
        Revokes an active share.
        """
        from apps.sharing.models import FileShare, FolderShare

        share: FileShare | FolderShare
        target: File | Folder
        if target_type == "file":
            try:
                file_share = FileShare.objects.select_related("file", "shared_with").get(
                    pk=share_id, revoked_at__isnull=True
                )
                share = file_share
                target = file_share.file
            except FileShare.DoesNotExist:
                raise NotFound("Share not found.") from None
        elif target_type == "folder":
            try:
                folder_share = FolderShare.objects.select_related("folder", "shared_with").get(
                    pk=share_id, revoked_at__isnull=True
                )
                share = folder_share
                target = folder_share.folder
            except FolderShare.DoesNotExist:
                raise NotFound("Share not found.") from None
        else:
            raise ValidationError({"type": ["Invalid target_type."]})

        PermissionService.require(owner, target, PermissionLevel.OWNER)

        share.revoked_at = timezone.now()
        share.save()

        AuditService.append(
            actor=owner,
            action=AuditAction.REVOKE,
            target_type=target_type,
            target_id=target.id,
            target_name=target.name,
            ip=ip,
            revoked_share_id=str(share_id),
            revoked_user=share.shared_with.email,
            permission=share.permission,
        )

    @staticmethod
    def list_shared_with_me(user: User) -> dict[str, "QuerySet[FileShare] | QuerySet[FolderShare]"]:
        """
        Returns all active shares where the user is the recipient.
        Result: {"files": QuerySet[FileShare], "folders": QuerySet[FolderShare]}
        """
        from apps.sharing.models import FileShare, FolderShare

        file_shares = (
            FileShare.objects.filter(
                shared_with=user,
                revoked_at__isnull=True,
                file__deleted_at__isnull=True,
            )
            .select_related("file", "file__current_version", "shared_by")
            .order_by("-created_at")
        )

        folder_shares = (
            FolderShare.objects.filter(
                shared_with=user,
                revoked_at__isnull=True,
                folder__deleted_at__isnull=True,
            )
            .select_related("folder", "shared_by")
            .order_by("-created_at")
        )

        return {"files": file_shares, "folders": folder_shares}
