from typing import Any

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.sharing.constants import PermissionLevel
from apps.sharing.models import FileShare, FolderShare
from apps.sharing.services import ShareService


class BaseShareAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = (
        "get_target_name",
        "shared_with",
        "shared_by",
        "permission",
        "revoked_at",
        "created_at",
    )
    list_filter = ("permission", ("revoked_at", admin.EmptyFieldListFilter))
    search_fields = ("shared_with__email", "shared_by__email")
    readonly_fields = ("shared_by", "revoked_at", "created_at", "updated_at")
    autocomplete_fields = ["shared_with"]
    actions = ["revoke_shares"]

    def get_target_name(self, obj: Any) -> str:
        raise NotImplementedError

    get_target_name.short_description = "Target"

    @admin.action(description="Revoke selected shares")
    def revoke_shares(self, request: HttpRequest, queryset: QuerySet[Any]) -> None:
        count = 0
        target_type = "file" if queryset.model == FileShare else "folder"
        for share in queryset.filter(revoked_at__isnull=True):
            ShareService.revoke(
                owner=request.user,  # type: ignore[arg-type]
                share_id=share.pk,
                target_type=target_type,
                ip=request.META.get("REMOTE_ADDR"),
            )
            count += 1
        self.message_user(request, f"Revoked {count} shares.", messages.SUCCESS)

    def save_model(self, request: HttpRequest, obj: Any, form: Any, change: bool) -> None:
        if not change:
            # CREATE CASE: Use ShareService.share()
            recipient_email = obj.shared_with.email
            permission = getattr(PermissionLevel, obj.permission)
            target = getattr(obj, "file" if isinstance(obj, FileShare) else "folder")

            ShareService.share(
                owner=request.user,  # type: ignore[arg-type]
                target=target,
                recipient_email=recipient_email,
                permission=permission,
                ip=request.META.get("REMOTE_ADDR"),
            )
        else:
            # UPDATE CASE: Standard save for permission updates,
            # though usually shares aren't edited, just revoked/re-created.
            super().save_model(request, obj, form, change)


@admin.register(FileShare)
class FileShareAdmin(BaseShareAdmin):  # type: ignore[type-arg]
    autocomplete_fields = BaseShareAdmin.autocomplete_fields + ["file"]

    def get_target_name(self, obj: FileShare) -> str:
        return obj.file.name


@admin.register(FolderShare)
class FolderShareAdmin(BaseShareAdmin):  # type: ignore[type-arg]
    autocomplete_fields = BaseShareAdmin.autocomplete_fields + ["folder"]

    def get_target_name(self, obj: FolderShare) -> str:
        return obj.folder.name
