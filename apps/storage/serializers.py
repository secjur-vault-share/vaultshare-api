from rest_framework import serializers

from .models import File, FileVersion


class FileVersionSerializer(serializers.ModelSerializer):  # type: ignore[misc]
    class Meta:
        model = FileVersion
        fields = ["id", "version_number", "size_bytes", "created_at"]


class FileSerializer(serializers.ModelSerializer):  # type: ignore[misc]
    current_version = FileVersionSerializer(read_only=True)
    version_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = File
        fields = [
            "id",
            "name",
            "mime_type",
            "folder",
            "current_version",
            "version_count",
            "created_at",
            "updated_at",
        ]


class UploadSerializer(serializers.Serializer):  # type: ignore[misc]
    file = serializers.FileField()
    folder = serializers.UUIDField(required=False, allow_null=True)
    name = serializers.CharField(required=False, max_length=255)
