from abc import ABC, abstractmethod
from collections.abc import Iterator
from typing import BinaryIO


class StorageBackend(ABC):
    @abstractmethod
    def save(self, key: str, file_obj: BinaryIO) -> str:
        """Saves a file and returns the updated key.

        Note: The returned key may differ from the input key if the backend
        implements renaming logic.
        """
        ...

    @abstractmethod
    def retrieve(self, key: str) -> BinaryIO:
        """Retrieves a file as a binary stream."""
        ...

    @abstractmethod
    def delete(self, key: str) -> None:
        """Deletes a file by its key."""
        ...

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Checks if a file exists."""
        ...

    @abstractmethod
    def size(self, key: str) -> int:
        """Returns the size of the file in bytes."""
        ...

    @abstractmethod
    def stream(self, key: str, chunk_size: int = 8192) -> Iterator[bytes]:
        """Provides a memory-efficient binary stream of the file."""
        ...
