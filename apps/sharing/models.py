from django.conf import settings
from django.db import models

from apps.core.models import BaseModel
from apps.sharing.constants import PermissionLevel


class FileShare(BaseModel):
    file = models.ForeignKey(
        "storage.File",
        on_delete=models.CASCADE,
        related_name="shares",
    )
    shared_with = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_file_shares",
    )
    shared_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_file_shares",
    )
    permission = models.CharField(
        max_length=16,
        choices=[(level.name, level.name) for level in PermissionLevel],
    )
    revoked_at = models.DateTimeField(null=True, blank=True, default=None)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["file", "shared_with"],
                condition=models.Q(revoked_at__isnull=True),
                name="unique_active_file_share_per_user",
            )
        ]


class FolderShare(BaseModel):
    folder = models.ForeignKey(
        "storage.Folder",
        on_delete=models.CASCADE,
        related_name="shares",
    )
    shared_with = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_folder_shares",
    )
    shared_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_folder_shares",
    )
    permission = models.CharField(
        max_length=16,
        choices=[(level.name, level.name) for level in PermissionLevel],
    )
    revoked_at = models.DateTimeField(null=True, blank=True, default=None)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["folder", "shared_with"],
                condition=models.Q(revoked_at__isnull=True),
                name="unique_active_folder_share_per_user",
            )
        ]
