"""Data store backed by a single SQLite file."""

import sqlite3
from contextlib import closing
from pathlib import Path

from core.ports import DataStoreError, DataStoreInfo
from storage.migrate import format_version, load_migrations, upgrade

FILE_NAME = "finance.db"


class SqliteDataStore:
    def __init__(self, folder: Path) -> None:
        """Open the data file in `folder`, creating or upgrading it if needed."""
        self._path = folder.resolve() / FILE_NAME
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            upgrade(self._path, load_migrations())
        except (OSError, sqlite3.Error) as error:
            raise DataStoreError(f"Cannot open the data in {self._path}: {error}") from error

    def info(self) -> DataStoreInfo:
        with closing(self._connect()) as connection:
            return DataStoreInfo(str(self._path), format_version(connection))

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection
