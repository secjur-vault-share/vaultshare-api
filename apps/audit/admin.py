from typing import Any

from django.contrib import admin
from django.http import HttpRequest

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = [
        "created_at",
        "actor",
        "action",
        "target_type",
        "target_name",
        "ip_address",
    ]
    search_fields = ["actor__email", "target_name", "action"]
    list_filter = ["action", "target_type", "created_at"]
    readonly_fields = [f.name for f in AuditLog._meta.get_fields() if hasattr(f, "name")]

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False
