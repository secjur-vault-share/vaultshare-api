from rest_framework import serializers

from .models import User


class UserSerializer(serializers.ModelSerializer[User]):  # type: ignore[misc]
    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "username",
            "storage_quota_bytes",
            "storage_used_bytes",
            "date_joined",
        ]
        read_only_fields = [
            "id",
            "storage_quota_bytes",
            "storage_used_bytes",
            "date_joined",
        ]


class RegisterSerializer(serializers.Serializer[User]):  # type: ignore[misc]
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    username = serializers.CharField(required=False, allow_blank=True, default="")
