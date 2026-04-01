from typing import Any

from django.contrib import admin
from django.http import HttpRequest

from .models import FileVersion


@admin.register(FileVersion)
class FileVersionAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = [
        "file",
        "version_number",
        "size_bytes",
        "created_by",
        "created_at",
    ]
    search_fields = ["file__name", "created_by__email"]
    readonly_fields = [f.name for f in FileVersion._meta.get_fields() if hasattr(f, "name")]

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False
