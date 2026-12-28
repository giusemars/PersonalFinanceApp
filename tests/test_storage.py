import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from core.ports import DataStoreError
from storage.migrate import Migration, load_migrations, upgrade
from storage.sqlite_store import FILE_NAME, SqliteDataStore

ADD_NOTES = Migration(2, "CREATE TABLE note (text TEXT); INSERT INTO note VALUES ('kept');")
BROKEN = Migration(3, "DELETE FROM note; INSERT INTO missing VALUES (1);")


def query(path: Path, sql: str) -> object:
    with closing(sqlite3.connect(path)) as connection:
        return connection.execute(sql).fetchone()[0]


def test_new_data_file_is_created_in_the_newest_format(tmp_path: Path) -> None:
    store = SqliteDataStore(tmp_path / "new folder")
    assert store.info().format_version == len(load_migrations())
    assert Path(store.info().location) == (tmp_path / "new folder" / FILE_NAME).resolve()
    assert not (tmp_path / "new folder" / "backups").exists()


def test_reopening_changes_nothing(tmp_path: Path) -> None:
    before = SqliteDataStore(tmp_path).info()
    assert SqliteDataStore(tmp_path).info() == before
    assert not (tmp_path / "backups").exists()


def test_upgrade_copies_existing_data_first(tmp_path: Path) -> None:
    path = tmp_path / FILE_NAME
    first = load_migrations()[:1]
    upgrade(path, first)
    upgrade(path, [*first, ADD_NOTES])
    assert query(path, "PRAGMA user_version") == 2
    [backup] = (tmp_path / "backups").iterdir()
    assert query(backup, "PRAGMA user_version") == 1


def test_failed_upgrade_leaves_data_unchanged(tmp_path: Path) -> None:
    path = tmp_path / FILE_NAME
    working = [*load_migrations()[:1], ADD_NOTES]
    upgrade(path, working)
    with pytest.raises(DataStoreError, match="format 3 failed"):
        upgrade(path, [*working, BROKEN])
    assert query(path, "PRAGMA user_version") == 2
    assert query(path, "SELECT text FROM note") == "kept"


def test_data_from_a_newer_app_is_refused(tmp_path: Path) -> None:
    path = tmp_path / FILE_NAME
    first = load_migrations()[:1]
    upgrade(path, [*first, ADD_NOTES])
    with pytest.raises(DataStoreError, match="newer version"):
        upgrade(path, first)


def test_another_programs_database_is_refused(tmp_path: Path) -> None:
    with closing(sqlite3.connect(tmp_path / FILE_NAME)) as connection:
        connection.execute("CREATE TABLE theirs (id INTEGER)")
    with pytest.raises(DataStoreError, match="another program"):
        SqliteDataStore(tmp_path)


def test_a_file_that_is_not_a_database_is_refused(tmp_path: Path) -> None:
    (tmp_path / FILE_NAME).write_text("not a database" * 100)
    with pytest.raises(DataStoreError, match="not a readable data file"):
        SqliteDataStore(tmp_path)
    assert (tmp_path / FILE_NAME).read_text() == "not a database" * 100
