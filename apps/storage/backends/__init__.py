from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .base import StorageBackend
from .local import LocalDiskBackend
from .s3 import S3Backend


def get_storage_backend() -> StorageBackend:
    backend_type = getattr(settings, "STORAGE_BACKEND", "local")
    if backend_type == "local":
        return LocalDiskBackend()
    elif backend_type == "s3":
        return S3Backend()
    else:
        raise ImproperlyConfigured(f"Unknown DEFAULT_STORAGE backend: {backend_type}")


# Singleton instance
storage_backend = get_storage_backend()
