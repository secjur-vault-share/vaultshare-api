from collections.abc import Iterator
from typing import BinaryIO

from .base import StorageBackend


class S3Backend(StorageBackend):
    def __init__(self) -> None:
        pass

    def save(self, key: str, file_obj: BinaryIO) -> str:
        """Uploads a file chunk by chunk to S3 using boto3.s3.transfer."""
        raise NotImplementedError("S3 storage backend is not implemented yet.")

    def retrieve(self, key: str) -> BinaryIO:
        """Downloads a file into a MemoryIO blob."""
        raise NotImplementedError("S3 storage backend is not implemented yet.")

    def delete(self, key: str) -> None:
        """Deletes a file object from S3."""
        raise NotImplementedError("S3 storage backend is not implemented yet.")

    def exists(self, key: str) -> bool:
        """Checks S3 bucket list objects for a key."""
        raise NotImplementedError("S3 storage backend is not implemented yet.")

    def size(self, key: str) -> int:
        """Returns the content-length metadata of the object on S3."""
        raise NotImplementedError("S3 storage backend is not implemented yet.")

    def stream(self, key: str, chunk_size: int = 8192) -> Iterator[bytes]:
        """Provides a streaming Iterator wrapper around boto3 Body.iter_chunks."""
        raise NotImplementedError("S3 storage backend is not implemented yet.")
