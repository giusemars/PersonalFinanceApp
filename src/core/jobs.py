"""Jobs and the paychecks expected from them (FR-016, FR-019)."""

from dataclasses import dataclass, replace
from enum import Enum
from typing import Self
from uuid import uuid4

from core.errors import InvalidInput
from core.months import Month

MAX_NAME_LENGTH = 80


class PaymentKind(Enum):
    REGULAR = "regular"
    THIRTEENTH = "thirteenth"


@dataclass(frozen=True, slots=True)
class ThirteenthPayment:
    """An extra payment made once a year, in the given month of the year."""

    month_number: int
    cents: int

    def __post_init__(self) -> None:
        if not 1 <= self.month_number <= 12:
            raise InvalidInput("Choose the month of the 13th payment.")
        _check_amount(self.cents)


@dataclass(frozen=True, slots=True)
class Pay:
    """The expected net pay from `start` until the next change."""

    start: Month
    cents: int
    thirteenth: ThirteenthPayment | None = None

    def __post_init__(self) -> None:
        _check_amount(self.cents)


@dataclass(frozen=True, slots=True)
class ExpectedPayment:
    month: Month
    kind: PaymentKind
    cents: int


@dataclass(frozen=True, slots=True)
class Job:
    """A job, its period (`last` is None when it has no end) and its pay over time.

    `has_pdfs` is False for a job that gives no paycheck, so none is waited for.
    """

    id: str
    name: str
    first: Month
    last: Month | None
    pay: tuple[Pay, ...]
    has_pdfs: bool = True

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise InvalidInput("Give the job a name.")
        if len(self.name) > MAX_NAME_LENGTH:
            raise InvalidInput(f"Keep the name within {MAX_NAME_LENGTH} characters.")
        if self.last is not None and self.last < self.first:
            raise InvalidInput("The last month cannot be before the first month.")
        starts = [pay.start for pay in self.pay]
        if not starts or starts[0] != self.first or starts != sorted(set(starts)):
            raise ValueError("Pay must start with the job and be in order, one per month")
        if not self.includes(starts[-1]):
            raise ValueError("Pay cannot start after the job ends")

    @classmethod
    def create(
        cls,
        name: str,
        first: Month,
        length: int | None,
        cents: int,
        thirteenth: ThirteenthPayment | None = None,
        has_pdfs: bool = True,
    ) -> Self:
        """Start a job lasting `length` months, or without an end if `length` is None."""
        if length is not None and length < 1:
            raise InvalidInput("The job must last at least one month.")
        last = None if length is None else first.plus(length - 1)
        pay = Pay(first, cents, thirteenth)
        job = cls(uuid4().hex, name.strip(), first, last, (pay,), has_pdfs)
        job._check_thirteenth(pay)
        return job

    def includes(self, month: Month) -> bool:
        return self.first <= month and (self.last is None or month <= self.last)

    def pay_in(self, month: Month) -> Pay | None:
        if not self.includes(month):
            return None
        return [pay for pay in self.pay if pay.start <= month][-1]

    def expected_payments(self, month: Month) -> tuple[ExpectedPayment, ...]:
        pay = self.pay_in(month)
        if pay is None:
            return ()
        payments = [ExpectedPayment(month, PaymentKind.REGULAR, pay.cents)]
        if pay.thirteenth and pay.thirteenth.month_number == month.number:
            payments.append(ExpectedPayment(month, PaymentKind.THIRTEENTH, pay.thirteenth.cents))
        return tuple(payments)

    def with_details(self, name: str, first: Month, last: Month | None) -> Job:
        """Rename the job or change its period. Pay changes outside the period are dropped."""
        if last is not None and last < first:
            raise InvalidInput("The last month cannot be before the first month.")
        in_force = [pay for pay in self.pay if pay.start <= first]
        opening = replace(in_force[-1] if in_force else self.pay[0], start=first)
        later = [
            pay
            for pay in (self.pay if in_force else self.pay[1:])
            if pay.start > first and (last is None or pay.start <= last)
        ]
        return replace(self, name=name.strip(), first=first, last=last, pay=(opening, *later))

    def with_pay(self, pay: Pay) -> Job:
        """Change the pay from `pay.start` on. Earlier months keep what they had."""
        if not self.includes(pay.start):
            raise InvalidInput(f"{pay.start.label} is outside the period of this job.")
        self._check_thirteenth(pay)
        others = [other for other in self.pay if other.start != pay.start]
        return replace(self, pay=tuple(sorted([*others, pay], key=lambda p: p.start)))

    def without_pay(self, start: Month) -> Job:
        """Undo a pay change, so that the pay before it continues."""
        if start == self.first:
            raise InvalidInput("The first pay cannot be removed. Change its amount instead.")
        return replace(self, pay=tuple(pay for pay in self.pay if pay.start != start))

    def _check_thirteenth(self, pay: Pay) -> None:
        if pay.thirteenth is None or self.last is None:
            return
        offset = (pay.thirteenth.month_number - pay.start.number) % 12
        if pay.start.plus(offset) > self.last:
            raise InvalidInput("The job ends before the month of the 13th payment.")


def _check_amount(cents: int) -> None:
    if cents <= 0:
        raise InvalidInput("The amount must be more than zero.")
