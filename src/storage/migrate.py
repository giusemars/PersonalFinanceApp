"""Upgrade a data file to the newest format (NFR-004)."""

import re
import sqlite3
from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from importlib import resources
from pathlib import Path

from core.ports import DataStoreError

APPLICATION_ID = 0x5046494E


@dataclass(frozen=True, slots=True)
class Migration:
    version: int
    sql: str


def load_migrations() -> list[Migration]:
    migrations = []
    for file in resources.files("storage.migrations").iterdir():
        if match := re.fullmatch(r"(\d{4})_\w+\.sql", file.name):
            migrations.append(Migration(int(match[1]), file.read_text(encoding="utf-8")))
    migrations.sort(key=lambda m: m.version)
    if [m.version for m in migrations] != list(range(1, len(migrations) + 1)):
        raise RuntimeError("Migration numbers must start at 1 and have no gaps")
    return migrations


def format_version(connection: sqlite3.Connection) -> int:
    return int(connection.execute("PRAGMA user_version").fetchone()[0])


def upgrade(path: Path, migrations: Sequence[Migration]) -> None:
    """Apply every missing migration, copying existing data first."""
    with closing(sqlite3.connect(path, autocommit=True)) as connection:
        try:
            current = format_version(connection)
            _check_is_ours(connection, path, current)
        except sqlite3.DatabaseError as error:
            raise DataStoreError(f"{path} is not a readable data file: {error}") from error

        if current > len(migrations):
            raise DataStoreError(
                f"{path} uses data format {current}, but this version of the app only "
                f"supports up to {len(migrations)}. Use a newer version of the app."
            )
        pending = migrations[current:]
        if pending and current > 0:
            _back_up(connection, path, current)
        for migration in pending:
            _apply(connection, migration)


def _check_is_ours(connection: sqlite3.Connection, path: Path, current: int) -> None:
    application_id = connection.execute("PRAGMA application_id").fetchone()[0]
    objects = connection.execute("SELECT count(*) FROM sqlite_schema").fetchone()[0]
    is_new = application_id == 0 and current == 0 and objects == 0
    if not is_new and application_id != APPLICATION_ID:
        raise DataStoreError(f"{path} belongs to another program, so it was left unchanged.")


def _back_up(connection: sqlite3.Connection, path: Path, version: int) -> None:
    folder = path.parent / "backups"
    folder.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target = folder / f"{path.stem}-format{version}-{stamp}{path.suffix}"
    with closing(sqlite3.connect(target)) as copy:
        connection.backup(copy)


def _apply(connection: sqlite3.Connection, migration: Migration) -> None:
    try:
        connection.executescript(
            f"BEGIN IMMEDIATE;\n{migration.sql}\n"
            f"PRAGMA user_version = {migration.version};\nCOMMIT;"
        )
    except sqlite3.Error as error:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise DataStoreError(
            f"Upgrading the data to format {migration.version} failed, "
            f"so it was left at the previous format: {error}"
        ) from error
