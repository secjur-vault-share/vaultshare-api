from typing import Any

from django import forms
from django.contrib import admin
from django.http import HttpRequest
from django.utils.html import format_html

from .models import File, FileVersion, Folder
from .services import FileService


@admin.register(Folder)
class FolderAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name", "owner", "parent", "deleted_at", "created_at")
    list_filter = (
        ("deleted_at", admin.EmptyFieldListFilter),
        "owner",
    )
    search_fields = ("name", "owner__email")
    autocomplete_fields = ["owner", "parent"]


class FileVersionInline(admin.TabularInline):  # type: ignore[type-arg]
    model = FileVersion
    extra = 0
    readonly_fields = ("version_number", "size_bytes", "storage_key", "created_by", "created_at")
    can_delete = False

    def has_add_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


class FileAdminForm(forms.ModelForm):  # type: ignore[type-arg]
    """
    Form for adding a new File with an actual file upload field.
    Note that File model itself does NOT have a FileField (it's abstracted).
    """

    file_to_upload = forms.FileField(required=False, label="Upload file")

    class Meta:
        model = File
        fields = ("name", "owner", "folder", "mime_type", "deleted_at")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # On creation, name and mime_type will be auto-calculated from the upload.
        if not self.instance.pk:
            self.fields["name"].required = False
            self.fields["mime_type"].required = False
            self.fields["file_to_upload"].required = True


@admin.register(File)
class FileAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    form = FileAdminForm
    list_display = (
        "name",
        "owner",
        "folder",
        "mime_type",
        "current_version_link",
        "deleted_at",
        "created_at",
    )
    list_filter = (
        "mime_type",
        ("deleted_at", admin.EmptyFieldListFilter),
        "folder",
    )
    search_fields = ("name", "owner__email")
    autocomplete_fields = ["owner", "folder"]
    readonly_fields = ("current_version", "created_at", "updated_at")
    inlines = [FileVersionInline]

    def current_version_link(self, obj: File) -> str | None:
        if obj.current_version:
            return format_html("v{}", obj.current_version.version_number)
        return None

    current_version_link.short_description = "Current Version"

    def save_model(self, request: HttpRequest, obj: File, form: Any, change: bool) -> None:
        """
        Intercept save to use FileService.upload() for new files or version updates.
        """
        upload_file = form.cleaned_data.get("file_to_upload")

        if not change:
            # CREATE CASE: Use FileService.upload()
            FileService.upload(
                owner=obj.owner,
                file_obj=upload_file,
                name=upload_file.name,
                folder=obj.folder,
                ip=request.META.get("REMOTE_ADDR"),
            )
        else:
            # UPDATE CASE
            if upload_file:
                # If a file was provided during an update, treat it as a new version.
                FileService.upload(
                    owner=obj.owner,
                    file_obj=upload_file,
                    name=upload_file.name,
                    folder=obj.folder,
                    ip=request.META.get("REMOTE_ADDR"),
                )
            else:
                # Standard save for other field updates (like renaming or soft-delete).
                super().save_model(request, obj, form, change)


@admin.register(FileVersion)
class FileVersionAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = (
        "file",
        "version_number",
        "size_bytes",
        "storage_key",
        "created_by",
        "created_at",
    )
    search_fields = ["file__name", "created_by__email"]
    list_filter = ["created_at"]
    readonly_fields = [f.name for f in FileVersion._meta.get_fields() if hasattr(f, "name")]

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False
