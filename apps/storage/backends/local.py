from collections.abc import Iterator
from pathlib import Path
from typing import BinaryIO

from django.conf import settings

from .base import StorageBackend


class LocalDiskBackend(StorageBackend):
    def __init__(self) -> None:
        self.base_path = Path(settings.MEDIA_ROOT)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _get_absolute_path(self, key: str) -> Path:
        """Resolves key to an absolute filesystem path, preventing directory traversal."""
        path = (self.base_path / key).resolve()
        if not str(path).startswith(str(self.base_path.resolve())):
            raise ValueError(f"Invalid key '{key}': escapes base path.")
        return path

    def save(self, key: str, file_obj: BinaryIO) -> str:
        target = self._get_absolute_path(key)
        target.parent.mkdir(parents=True, exist_ok=True)

        # Read/Write chunks to avoid purely memory buffering
        file_obj.seek(0)
        with open(target, "wb") as f:
            while chunk := file_obj.read(8192):
                f.write(chunk)

        return key

    def retrieve(self, key: str) -> BinaryIO:
        target = self._get_absolute_path(key)
        if not target.exists():
            raise FileNotFoundError(f"Key not found: {key}")
        return open(target, "rb")

    def delete(self, key: str) -> None:
        target = self._get_absolute_path(key)
        if target.exists():
            target.unlink()

    def exists(self, key: str) -> bool:
        return self._get_absolute_path(key).exists()

    def size(self, key: str) -> int:
        target = self._get_absolute_path(key)
        return target.stat().st_size if target.exists() else 0

    def stream(self, key: str, chunk_size: int = 8192) -> Iterator[bytes]:
        target = self._get_absolute_path(key)
        if not target.exists():
            raise FileNotFoundError(f"Key not found: {key}")

        with open(target, "rb") as f:
            while chunk := f.read(chunk_size):
                yield chunk
