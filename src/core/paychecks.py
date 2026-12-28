"""Actual paychecks, and how they compare with the estimates (FR-017, FR-018)."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from core.errors import InvalidInput
from core.jobs import Job, PaymentKind
from core.months import Month


@dataclass(frozen=True, slots=True)
class Breakdown:
    """How gross pay becomes net pay. Bonuses are part of gross pay.

    Taxes, contributions and other deductions are negative when money is given back.
    """

    gross: int
    bonuses: int = 0
    taxes: int = 0
    contributions: int = 0
    other_deductions: int = 0

    def __post_init__(self) -> None:
        if self.gross < 0 or self.bonuses < 0:
            raise InvalidInput("Gross pay and bonuses cannot be negative.")
        if self.bonuses > self.gross:
            raise InvalidInput("Bonuses are part of gross pay, so they cannot be more than it.")

    @property
    def net(self) -> int:
        return self.gross - self.taxes - self.contributions - self.other_deductions


@dataclass(frozen=True, slots=True)
class PaymentId:
    """A job makes at most one payment of each kind in a month."""

    job_id: str
    month: Month
    kind: PaymentKind


@dataclass(frozen=True, slots=True)
class Paycheck:
    """What a job actually paid. The breakdown is optional."""

    id: PaymentId
    net: int
    breakdown: Breakdown | None = None

    def __post_init__(self) -> None:
        if self.net < 0:
            raise InvalidInput("Net pay cannot be negative.")

    @property
    def gap(self) -> int:
        """How far the net pay is from what the breakdown adds up to."""
        return 0 if self.breakdown is None else self.net - self.breakdown.net


@dataclass(frozen=True, slots=True)
class Comparison:
    """Estimated and actual amounts, for one payment or for many together."""

    expected: int = 0
    actual: int = 0
    # The actual pay where there is a paycheck, otherwise the estimate.
    counted: int = 0
    paychecks: int = 0

    @property
    def difference(self) -> int:
        """Actual minus estimated. Payments without a paycheck make no difference."""
        return self.counted - self.expected


@dataclass(frozen=True, slots=True)
class Payment:
    id: PaymentId
    expected: int | None
    paycheck: Paycheck | None
    has_arrived: bool
    is_missing: bool

    @property
    def amounts(self) -> Comparison:
        expected = self.expected or 0
        if self.paycheck is None:
            return Comparison(expected, counted=expected)
        return Comparison(expected, self.paycheck.net, self.paycheck.net, paychecks=1)


@dataclass(frozen=True, slots=True)
class MonthOverview:
    """Payments in one month, with one entry per job in the overview."""

    month: Month
    payments: tuple[tuple[Payment, ...], ...]
    has_arrived: bool

    @property
    def total(self) -> Comparison:
        return add_up(payment for job in self.payments for payment in job)


@dataclass(frozen=True, slots=True)
class YearOverview:
    jobs: tuple[Job, ...]
    months: tuple[MonthOverview, ...]

    @property
    def total(self) -> Comparison:
        return add_up(self._payments())

    @property
    def total_so_far(self) -> Comparison:
        return add_up(payment for payment in self._payments() if payment.has_arrived)

    @property
    def job_totals(self) -> tuple[Comparison, ...]:
        return tuple(
            add_up(payment for month in self.months for payment in month.payments[index])
            for index in range(len(self.jobs))
        )

    @property
    def missing(self) -> int:
        """How many paychecks of past months have not been added."""
        return sum(payment.is_missing for payment in self._payments())

    def _payments(self) -> list[Payment]:
        return [payment for month in self.months for job in month.payments for payment in job]


def add_up(payments: Iterable[Payment]) -> Comparison:
    amounts = [payment.amounts for payment in payments]
    return Comparison(
        expected=sum(a.expected for a in amounts),
        actual=sum(a.actual for a in amounts),
        counted=sum(a.counted for a in amounts),
        paychecks=sum(a.paychecks for a in amounts),
    )


def month_overview(
    jobs: Sequence[Job], paychecks: Iterable[Paycheck], month: Month, current: Month
) -> MonthOverview:
    """Each payment of `month` once: expected, actually paid, or both."""
    actual = {paycheck.id: paycheck for paycheck in paychecks}

    def payments(job: Job) -> tuple[Payment, ...]:
        expected = {payment.kind: payment.cents for payment in job.expected_payments(month)}
        found = []
        for kind in PaymentKind:
            payment_id = PaymentId(job.id, month, kind)
            paycheck = actual.get(payment_id)
            if kind in expected or paycheck:
                is_missing = paycheck is None and job.has_pdfs and month < current
                found.append(
                    Payment(payment_id, expected.get(kind), paycheck, month <= current, is_missing)
                )
        return tuple(found)

    return MonthOverview(month, tuple(payments(job) for job in jobs), month <= current)


def year_overview(
    jobs: Sequence[Job], paychecks: Sequence[Paycheck], year: int, current: Month
) -> YearOverview:
    """The payments of each month of `year`, for the jobs that have any in it."""
    months = [Month(year, number) for number in range(1, 13)]
    paid = {paycheck.id.job_id for paycheck in paychecks if paycheck.id.month.year == year}
    active = tuple(
        job for job in jobs if job.id in paid or any(job.includes(month) for month in months)
    )
    overviews = (month_overview(active, paychecks, month, current) for month in months)
    return YearOverview(active, tuple(overviews))
