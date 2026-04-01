from io import BytesIO
from pathlib import Path

import pytest

from apps.storage.backends.local import LocalDiskBackend


@pytest.fixture
def backend(tmp_path: Path) -> LocalDiskBackend:
    """Overrides LocalDiskBackend to write to a pytest tmp_path."""
    backend = LocalDiskBackend()
    backend.base_path = tmp_path
    return backend


def test_local_disk_backend_save_and_retrieve(backend: LocalDiskBackend) -> None:
    data = b"hello vaultshare chunking!"
    file_obj = BytesIO(data)

    key = "owner_id/file_id/1/original.txt"
    backend.save(key, file_obj)

    assert backend.exists(key) is True
    assert backend.size(key) == len(data)

    retrieved = backend.retrieve(key)
    assert retrieved.read() == data
    retrieved.close()


def test_local_disk_backend_delete(backend: LocalDiskBackend) -> None:
    data = b"delete me"
    key = "delete_folder/delete.txt"
    backend.save(key, BytesIO(data))

    assert backend.exists(key) is True
    backend.delete(key)
    assert backend.exists(key) is False


def test_local_disk_backend_stream(backend: LocalDiskBackend) -> None:
    # Write a chunk slightly larger than the read chunk_size intentionally
    chunk_size = 8
    data = b"12345678" + b"ABCDEFGH" + b"!@#"
    key = "stream_test.bin"
    backend.save(key, BytesIO(data))

    streamed_data = b""
    for chunk in backend.stream(key, chunk_size=chunk_size):
        streamed_data += chunk
        assert len(chunk) <= chunk_size

    assert streamed_data == data


def test_local_disk_backend_security_traversal(backend: LocalDiskBackend) -> None:
    """Ensures paths cannot escape MEDIA_ROOT via the key."""
    key = "../../../etc/passwd"
    with pytest.raises(ValueError, match="escapes base path"):
        backend.save(key, BytesIO(b"hack"))
