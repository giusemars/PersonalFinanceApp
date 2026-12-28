"""Data store backed by a single SQLite file."""

import sqlite3
from contextlib import closing
from pathlib import Path

from core.jobs import Job, Pay, PaymentKind, ThirteenthPayment
from core.months import Month
from core.paychecks import Breakdown, Paycheck, PaymentId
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

    def jobs(self) -> list[Job]:
        with closing(self._connect()) as connection:
            pay: dict[str, list[Pay]] = {}
            for job_id, start, cents, extra_month, extra_cents in connection.execute(
                "SELECT job_id, start_month, cents, thirteenth_month, thirteenth_cents "
                "FROM job_pay ORDER BY job_id, start_month"
            ):
                extra = None if extra_month is None else ThirteenthPayment(extra_month, extra_cents)
                pay.setdefault(job_id, []).append(Pay(Month.parse(start), cents, extra))
            return [
                Job(
                    job_id,
                    name,
                    Month.parse(first),
                    None if last is None else Month.parse(last),
                    tuple(pay[job_id]),
                    bool(has_pdfs),
                )
                for job_id, name, first, last, has_pdfs in connection.execute(
                    "SELECT id, name, first_month, last_month, has_pdfs FROM job "
                    "ORDER BY first_month, name COLLATE NOCASE, id"
                )
            ]

    def save_job(self, job: Job) -> None:
        last = None if job.last is None else str(job.last)
        with closing(self._connect()) as connection, connection:
            connection.execute(
                "INSERT INTO job (id, name, first_month, last_month, has_pdfs) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET name = excluded.name, "
                "first_month = excluded.first_month, last_month = excluded.last_month, "
                "has_pdfs = excluded.has_pdfs",
                (job.id, job.name, str(job.first), last, job.has_pdfs),
            )
            connection.execute("DELETE FROM job_pay WHERE job_id = ?", (job.id,))
            connection.executemany(
                "INSERT INTO job_pay "
                "(job_id, start_month, cents, thirteenth_month, thirteenth_cents) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        job.id,
                        str(pay.start),
                        pay.cents,
                        pay.thirteenth.month_number if pay.thirteenth else None,
                        pay.thirteenth.cents if pay.thirteenth else None,
                    )
                    for pay in job.pay
                ],
            )

    def delete_job(self, job_id: str) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute("DELETE FROM job WHERE id = ?", (job_id,))

    def paychecks(self) -> list[Paycheck]:
        with closing(self._connect()) as connection:
            return [
                Paycheck(
                    PaymentId(job_id, Month.parse(month), PaymentKind(kind)),
                    net,
                    None if breakdown[0] is None else Breakdown(*breakdown),
                )
                for job_id, month, kind, net, *breakdown in connection.execute(
                    "SELECT job_id, month, kind, net_cents, gross_cents, bonuses_cents, "
                    "taxes_cents, contributions_cents, other_deductions_cents "
                    "FROM paycheck ORDER BY month, job_id, kind"
                )
            ]

    def save_paycheck(self, paycheck: Paycheck, pdf: bytes | None) -> None:
        parts = paycheck.breakdown
        with closing(self._connect()) as connection, connection:
            connection.execute(
                "INSERT OR REPLACE INTO paycheck (job_id, month, kind, net_cents, gross_cents, "
                "bonuses_cents, taxes_cents, contributions_cents, other_deductions_cents, pdf) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    *_key(paycheck.id),
                    paycheck.net,
                    parts and parts.gross,
                    parts and parts.bonuses,
                    parts and parts.taxes,
                    parts and parts.contributions,
                    parts and parts.other_deductions,
                    pdf,
                ),
            )

    def paycheck_pdf(self, payment_id: PaymentId) -> bytes | None:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT pdf FROM paycheck WHERE job_id = ? AND month = ? AND kind = ?",
                _key(payment_id),
            ).fetchone()
        return None if row is None else row[0]

    def delete_paycheck(self, payment_id: PaymentId) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute(
                "DELETE FROM paycheck WHERE job_id = ? AND month = ? AND kind = ?",
                _key(payment_id),
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection


def _key(payment_id: PaymentId) -> tuple[str, str, str]:
    return payment_id.job_id, str(payment_id.month), payment_id.kind.value
