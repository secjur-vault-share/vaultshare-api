from rest_framework import serializers

from apps.sharing.constants import PermissionLevel
from apps.sharing.models import FileShare, FolderShare
from apps.storage.serializers import FileSerializer


class ShareCreateSerializer(serializers.Serializer):  # type: ignore[misc]
    recipient_email = serializers.EmailField()
    permission = serializers.ChoiceField(
        choices=[(level.name, level.name) for level in PermissionLevel],
    )


class FileShareSerializer(serializers.ModelSerializer):  # type: ignore[misc]
    shared_with_email = serializers.EmailField(source="shared_with.email", read_only=True)
    shared_by_email = serializers.EmailField(source="shared_by.email", read_only=True)
    file = FileSerializer(read_only=True)

    class Meta:
        model = FileShare
        fields = [
            "id",
            "file",
            "shared_with_email",
            "shared_by_email",
            "permission",
            "created_at",
        ]


class FolderShareSerializer(serializers.ModelSerializer):  # type: ignore[misc]
    shared_with_email = serializers.EmailField(source="shared_with.email", read_only=True)
    shared_by_email = serializers.EmailField(source="shared_by.email", read_only=True)
    folder_id = serializers.UUIDField(source="folder.id", read_only=True)
    folder_name = serializers.CharField(source="folder.name", read_only=True)

    class Meta:
        model = FolderShare
        fields = [
            "id",
            "folder_id",
            "folder_name",
            "shared_with_email",
            "shared_by_email",
            "permission",
            "created_at",
        ]


class SharedWithMeSerializer(serializers.Serializer):  # type: ignore[misc]
    files = FileShareSerializer(many=True)
    folders = FolderShareSerializer(many=True)
