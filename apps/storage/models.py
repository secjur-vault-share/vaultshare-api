from django.conf import settings
from django.db import models

from apps.core.models import BaseModel


class Folder(BaseModel):
    name = models.CharField(max_length=255)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="owned_folders",
    )
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="children",
    )
    deleted_at = models.DateTimeField(null=True, blank=True, default=None)

    def __str__(self) -> str:
        return self.name


class File(BaseModel):
    name = models.CharField(max_length=255)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="owned_files",
    )
    folder = models.ForeignKey(
        Folder,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="files",
    )
    mime_type = models.CharField(max_length=255, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True, default=None)
    current_version = models.OneToOneField(
        "FileVersion",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "folder", "name"],
                condition=models.Q(deleted_at__isnull=True),
                name="unique_active_file_per_folder",
            )
        ]

    def __str__(self) -> str:
        return self.name


class FileVersion(BaseModel):
    file = models.ForeignKey(
        File,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    version_number = models.PositiveIntegerField()
    storage_key = models.CharField(max_length=1024)
    size_bytes = models.BigIntegerField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_versions",
    )

    class Meta:
        unique_together = ("file", "version_number")

    def __str__(self) -> str:
        return f"{self.file.name} v{self.version_number}"
