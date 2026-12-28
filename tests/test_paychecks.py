from dataclasses import replace

import pytest

from core.errors import InvalidInput
from core.jobs import Job, PaymentKind, ThirteenthPayment
from core.months import Month
from core.paychecks import (
    Breakdown,
    Comparison,
    Paycheck,
    PaymentId,
    YearOverview,
    year_overview,
)

JUNE = Month(2026, 6)
CONTRACT = Job.create("Contract", Month(2026, 1), 36, 1000_00, ThirteenthPayment(12, 1500_00))
ONE_OFF = Job.create("Translation", JUNE, 1, 300_50)
OLD = Job.create("Old", Month(2020, 1), 12, 900_00)
JOBS = [CONTRACT, ONE_OFF, OLD]


def paid(job: Job, month: int, net: int, kind: PaymentKind = PaymentKind.REGULAR) -> Paycheck:
    return Paycheck(PaymentId(job.id, Month(2026, month), kind), net)


def overview(*paychecks: Paycheck) -> YearOverview:
    return year_overview(JOBS, paychecks, 2026, current=JUNE)


def test_without_paychecks_only_estimates_count() -> None:
    year = overview()
    assert year.jobs == (CONTRACT, ONE_OFF)
    assert year.total == Comparison(expected=13800_50, counted=13800_50)
    assert [total.counted for total in year.job_totals] == [13500_00, 300_50]
    assert year.total_so_far.counted == 6300_50
    assert [month.has_arrived for month in year.months] == [True] * 6 + [False] * 6


def test_a_paycheck_replaces_the_estimate_of_that_payment_only() -> None:
    year = overview(paid(CONTRACT, 2, 1120_00), paid(CONTRACT, 3, 950_00))
    february, march, april = year.months[1:4]
    assert february.total == Comparison(1000_00, 1120_00, 1120_00, paychecks=1)
    assert (february.total.difference, march.total.difference) == (120_00, -50_00)
    assert april.total == Comparison(1000_00, 0, 1000_00)
    assert year.total.counted == 13800_50 + 70_00
    assert year.job_totals[1] == Comparison(expected=300_50, counted=300_50)


def test_thirteenth_payment_is_separate_from_the_regular_one() -> None:
    december = overview(paid(CONTRACT, 12, 1400_00, PaymentKind.THIRTEENTH)).months[11]
    assert december.total == Comparison(2500_00, 1400_00, 2400_00, paychecks=1)


def test_unexpected_paychecks_count_in_full() -> None:
    year = overview(paid(OLD, 1, 80_00))
    assert OLD in year.jobs
    assert year.months[0].total.difference == 80_00


def test_only_past_paychecks_of_jobs_with_pdfs_are_missing() -> None:
    assert overview().missing == 5
    assert overview(paid(CONTRACT, 2, 1000_00)).missing == 4
    without = replace(CONTRACT, has_pdfs=False)
    assert year_overview([without], [], 2026, JUNE).missing == 0


def test_breakdown_adds_up_to_net() -> None:
    parts = Breakdown(2000_00, 300_00, taxes=400_00, contributions=180_00, other_deductions=-20_00)
    assert parts.net == 1440_00
    paycheck = replace(paid(CONTRACT, 2, 1440_00), breakdown=parts)
    assert paycheck.gap == 0
    assert replace(paycheck, net=1450_00).gap == 10_00


def test_impossible_figures_are_refused() -> None:
    with pytest.raises(InvalidInput, match="part of gross"):
        Breakdown(100, bonuses=101)
    with pytest.raises(InvalidInput, match="negative"):
        Breakdown(-1)
    with pytest.raises(InvalidInput, match="negative"):
        paid(CONTRACT, 2, -1)
