"""What the app needs from storage. `storage` provides the implementations."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from core.jobs import Job
from core.paychecks import Paycheck, PaymentId
from core.pdf import Word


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

    def jobs(self) -> Sequence[Job]:
        """All jobs, by first month and then name."""
        ...

    def save_job(self, job: Job) -> None:
        """Add the job, or replace the one with the same ID."""
        ...

    def delete_job(self, job_id: str) -> None:
        """Delete the job and everything that belongs to it, if it exists."""
        ...

    def paychecks(self) -> Sequence[Paycheck]:
        """The actual paychecks of every job, by month."""
        ...

    def save_paycheck(self, paycheck: Paycheck, pdf: bytes | None) -> None:
        """Add the paycheck with its PDF, or replace the one with the same ID.

        Without a PDF, one that was kept before is deleted.
        """
        ...

    def paycheck_pdf(self, payment_id: PaymentId) -> bytes | None:
        """The PDF kept with the paycheck, if there is one."""
        ...

    def delete_paycheck(self, payment_id: PaymentId) -> None:
        """Delete the paycheck and its PDF, if it exists."""
        ...


class PdfReader(Protocol):
    def __call__(self, pdf: bytes) -> Sequence[Word]:
        """The words of a PDF. Raises PdfError if there is no text to read."""
        ...
