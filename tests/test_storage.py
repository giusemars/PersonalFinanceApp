import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

import pytest

from core.jobs import Job, Pay, PaymentKind, ThirteenthPayment
from core.months import Month
from core.paychecks import Breakdown, Paycheck, PaymentId
from core.ports import DataStoreError
from core.statements import Import, Movement, MovementKind, Settled
from core.transactions import Category, Transaction, TransactionKind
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


def test_jobs_are_kept_exactly(tmp_path: Path) -> None:
    contract = Job.create("Contract", Month(2026, 3), 36, 1850_55, ThirteenthPayment(12, 1700_01))
    contract = contract.with_pay(Pay(Month(2027, 1), 1900_00))
    open_ended = Job.create("Bakery", Month(2026, 1), None, 500_00)
    store = SqliteDataStore(tmp_path)
    store.save_job(contract)
    store.save_job(open_ended)
    assert SqliteDataStore(tmp_path).jobs() == [open_ended, contract]

    changed = contract.without_pay(Month(2027, 1))
    store.save_job(changed)
    assert store.jobs() == [open_ended, changed]


def test_deleting_a_job_removes_its_pay(tmp_path: Path) -> None:
    job = Job.create("Bakery", Month(2026, 1), None, 500_00)
    store = SqliteDataStore(tmp_path)
    store.save_job(job)
    store.delete_job(job.id)
    assert store.jobs() == []
    assert query(tmp_path / FILE_NAME, "SELECT count(*) FROM job_pay") == 0


def test_jobs_saved_before_paychecks_existed_are_kept(tmp_path: Path) -> None:
    path = tmp_path / FILE_NAME
    upgrade(path, load_migrations()[:2])
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("INSERT INTO job VALUES ('a', 'Bakery', '2026-01', NULL)")
        connection.execute("INSERT INTO job_pay VALUES ('a', '2026-01', 50000, NULL, NULL)")
    [job] = SqliteDataStore(tmp_path).jobs()
    assert job == Job("a", "Bakery", Month(2026, 1), None, (Pay(Month(2026, 1), 500_00),))


def test_paychecks_are_kept_until_their_job_is_deleted(tmp_path: Path) -> None:
    job = Job.create("Bakery", Month(2026, 1), None, 500_00, has_pdfs=False)
    store = SqliteDataStore(tmp_path)
    store.save_job(job)
    regular = PaymentId(job.id, Month(2026, 1), PaymentKind.REGULAR)
    extra = PaymentId(job.id, Month(2026, 1), PaymentKind.THIRTEENTH)
    full = Paycheck(regular, 510_01, Breakdown(700_01, 50_00, -10_00, 150_00, 50_00))
    store.save_paycheck(Paycheck(regular, 1), b"old")
    store.save_paycheck(full, b"%PDF")
    store.save_paycheck(Paycheck(extra, 0), None)
    store.save_job(job)
    assert store.jobs() == [job]
    assert store.paychecks() == [full, Paycheck(extra, 0)]
    assert store.paycheck_pdf(regular) == b"%PDF"
    assert store.paycheck_pdf(extra) is None

    store.delete_paycheck(extra)
    assert store.paychecks() == [full]
    store.delete_job(job.id)
    assert store.paychecks() == []


def test_transactions_are_kept_newest_first(tmp_path: Path) -> None:
    store = SqliteDataStore(tmp_path)
    food = Category("food", "Food", TransactionKind.EXPENSE)
    fun = Category("fun", "fun", TransactionKind.EXPENSE)
    store.save_category(fun)
    store.save_category(food)
    old = Transaction("a", date(2026, 1, 1), 1_01, "food", "Bread")
    first = Transaction("b", date(2026, 1, 2), 2_00, "food")
    second = Transaction("c", date(2026, 1, 2), 2_00, "food")
    for transaction in (first, second, old, first):
        store.save_transaction(transaction)
    assert SqliteDataStore(tmp_path).categories() == [food, fun]
    assert SqliteDataStore(tmp_path).transactions() == [second, first, old]

    with pytest.raises(sqlite3.IntegrityError):
        store.delete_category("food", None)
    store.delete_category("food", "fun")
    assert store.categories() == [fun]
    assert {t.category_id for t in store.transactions()} == {"fun"}


def test_transactions_saved_before_refunds_existed_are_kept(tmp_path: Path) -> None:
    path = tmp_path / FILE_NAME
    upgrade(path, load_migrations()[:5])
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("INSERT INTO category VALUES ('food', 'Food', 'expense')")
        for name in "ab":
            connection.execute(
                'INSERT INTO "transaction" VALUES (?, ?, ?, ?, ?)',
                (name, "2026-01-01", 1_00, "food", "Bread"),
            )
    store = SqliteDataStore(tmp_path)
    assert [t.id for t in store.transactions()] == ["b", "a"]
    refund = Transaction("c", date(2026, 1, 2), -1_00, "food")
    store.save_transaction(refund)
    assert store.transactions()[0] == refund


def test_import_is_saved_completely_or_not_at_all(tmp_path: Path) -> None:
    store = SqliteDataStore(tmp_path)
    store.save_category(Category("food", "Food", TransactionKind.EXPENSE))
    day = date(2026, 1, 2)
    movement = Movement(day, day, -1_00, MovementKind.CARD, "Bar", "POS BAR", "Bar, Rome")
    bought = Transaction("t", day, 1_00, "food")
    settled = (Settled("a", movement, "t"), Settled("b", movement))
    with pytest.raises(sqlite3.IntegrityError):
        store.save_import(Import((*settled, Settled("c", movement, "missing")), (bought,), ()))
    assert (store.transactions(), store.settled_movements()) == ([], [])

    store.save_import(Import(settled, (bought,), ()))
    assert store.settled_movements() == list(settled)
    store.delete_transaction("t")
    store.forget_movement("b")
    assert store.settled_movements() == []
