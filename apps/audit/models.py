import uuid
from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models


class AuditAction(models.TextChoices):
    UPLOAD = "UPLOAD"
    DOWNLOAD = "DOWNLOAD"
    DELETE = "DELETE"
    SHARE = "SHARE"
    REVOKE = "REVOKE"
    VERSION_CREATED = "VERSION_CREATED"
    LINK_GENERATED = "LINK_GENERATED"
    LINK_ACCESSED = "LINK_ACCESSED"
    PERMISSION_CHANGED = "PERMISSION_CHANGED"


class AuditLogQuerySet(models.QuerySet["AuditLog"]):
    def update(self, **kwargs: object) -> int:
        raise ImproperlyConfigured("AuditLog is append-only.")

    def delete(self) -> tuple[int, dict[str, int]]:
        raise ImproperlyConfigured("AuditLog entries cannot be deleted.")


class AuditLogManager(models.Manager["AuditLog"]):
    def get_queryset(self) -> AuditLogQuerySet:
        return AuditLogQuerySet(self.model, using=self._db)


class AuditLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_actions",
    )
    action = models.CharField(max_length=64, choices=AuditAction.choices)
    target_type = models.CharField(max_length=32)
    target_id = models.UUIDField()
    target_name = models.CharField(max_length=255)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    metadata = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    objects: AuditLogManager = AuditLogManager()

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self._state.adding is False:
            raise ImproperlyConfigured("AuditLog is append-only.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise ImproperlyConfigured("AuditLog entries cannot be deleted.")

    def __str__(self) -> str:
        return f"{self.action} on {self.target_type}:{self.target_name}"
