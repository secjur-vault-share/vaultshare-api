from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):  # type: ignore[type-arg]
    """
    Admin configuration for the User model, adapted for email-based login.
    """

    list_display = (
        "email",
        "username",
        "is_active",
        "is_staff",
        "storage_quota_bytes",
        "storage_used_bytes",
        "created_at",
    )
    list_filter = ("is_active", "is_staff")
    search_fields = ("email", "username")
    ordering = ("email",)

    # storage_used_bytes should be read-only as it's derived from file versions.
    readonly_fields = ("storage_used_bytes", "created_at", "updated_at", "last_login")

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            _("Personal info"),
            {"fields": ("username",)},
        ),
        (
            _("Storage"),
            {"fields": ("storage_quota_bytes", "storage_used_bytes")},
        ),
        (
            _("Permissions"),
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
        (
            _("Important dates"),
            {"fields": ("last_login", "date_joined", "created_at", "updated_at")},
        ),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "username"),
            },
        ),
    )

    # Since we use email as USERNAME_FIELD, we need to handle this in forms.
    # But for now, we follow the plan's list_display and fieldsets.
