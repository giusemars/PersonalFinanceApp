"""What the app needs from storage. `storage` provides the implementations."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class DataStoreInfo:
    location: str
    format_version: int


class DataStoreError(Exception):
    """The stored data cannot be used. The message is meant for the user."""


class DataStore(Protocol):
    def info(self) -> DataStoreInfo:
        """Describe where the data is and which format version it uses."""
        ...
