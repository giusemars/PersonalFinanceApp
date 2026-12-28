import pytest

from core.errors import InvalidInput
from core.jobs import Job, Pay, PaymentKind, ThirteenthPayment
from core.months import Month

JAN = Month(2026, 1)
DEC = Month(2026, 12)
IN_DECEMBER = ThirteenthPayment(12, 1500_00)


def job(length: int | None = None, thirteenth: ThirteenthPayment | None = None) -> Job:
    return Job.create("Bakery", JAN, length, 1000_00, thirteenth)


def amounts(job: Job, month: Month) -> list[int]:
    return [payment.cents for payment in job.expected_payments(month)]


def test_months_cross_years() -> None:
    assert DEC.plus(1) == Month(2027, 1)
    assert JAN.plus(-1) == Month(2025, 12)
    assert JAN.plus(36) == Month(2029, 1)
    assert Month.parse(str(DEC)) == DEC


@pytest.mark.parametrize("text", ["", "2026", "2026-13", "2026-00", "12-2026", "0001-01"])
def test_invalid_months_are_refused(text: str) -> None:
    with pytest.raises(InvalidInput):
        Month.parse(text)


def test_one_off_job_pays_once() -> None:
    once = job(length=1)
    assert amounts(once, JAN) == [1000_00]
    assert amounts(once, JAN.plus(1)) == amounts(once, JAN.plus(-1)) == []


def test_three_year_job_pays_36_times() -> None:
    paid = [month for n in range(-5, 60) if amounts(job(36), month := JAN.plus(n))]
    assert (len(paid), paid[0], paid[-1]) == (36, JAN, Month(2028, 12))


def test_job_without_end_keeps_paying() -> None:
    assert amounts(job(), Month(2100, 6)) == [1000_00]


def test_thirteenth_payment_is_added_in_its_month() -> None:
    payments = job(thirteenth=IN_DECEMBER).expected_payments(DEC)
    assert [(p.kind, p.cents) for p in payments] == [
        (PaymentKind.REGULAR, 1000_00),
        (PaymentKind.THIRTEENTH, 1500_00),
    ]
    assert amounts(job(thirteenth=IN_DECEMBER), DEC.plus(-1)) == [1000_00]


def test_thirteenth_payment_that_would_never_happen_is_refused() -> None:
    with pytest.raises(InvalidInput, match="13th"):
        job(length=11, thirteenth=IN_DECEMBER)
    assert job(length=12, thirteenth=IN_DECEMBER)


def test_new_pay_leaves_earlier_months_unchanged() -> None:
    raised = job().with_pay(Pay(Month(2026, 6), 1200_00))
    assert amounts(raised, Month(2026, 5)) == [1000_00]
    assert amounts(raised, Month(2026, 6)) == [1200_00]
    corrected = raised.with_pay(Pay(Month(2026, 6), 1300_00))
    assert len(corrected.pay) == 2
    assert amounts(corrected, DEC) == [1300_00]
    assert corrected.without_pay(Month(2026, 6)) == job_like(corrected)


def job_like(other: Job) -> Job:
    return Job(other.id, other.name, JAN, None, (Pay(JAN, 1000_00),))


def test_pay_outside_the_job_is_refused() -> None:
    with pytest.raises(InvalidInput, match="outside"):
        job(length=3).with_pay(Pay(Month(2026, 4), 1200_00))
    with pytest.raises(InvalidInput, match="first pay"):
        job().without_pay(JAN)


def test_ending_a_job_keeps_its_history() -> None:
    raised = job().with_pay(Pay(Month(2026, 3), 1200_00)).with_pay(Pay(DEC, 1400_00))
    ended = raised.with_details("Bakery", JAN, Month(2026, 6))
    assert amounts(ended, JAN) == [1000_00]
    assert amounts(ended, Month(2026, 6)) == [1200_00]
    assert amounts(ended, Month(2026, 7)) == []
    assert len(ended.pay) == 2


def test_moving_the_start_keeps_the_pay_in_force() -> None:
    raised = job().with_pay(Pay(Month(2026, 3), 1200_00))
    later = raised.with_details("Bakery", Month(2026, 5), None)
    assert later.pay == (Pay(Month(2026, 5), 1200_00),)
    earlier = raised.with_details("Bakery", Month(2025, 11), None)
    assert amounts(earlier, Month(2025, 11)) == [1000_00]
    assert amounts(earlier, Month(2026, 3)) == [1200_00]


def test_end_before_start_is_refused() -> None:
    with pytest.raises(InvalidInput, match="before the first"):
        job().with_details("Bakery", JAN, Month(2025, 12))
    with pytest.raises(InvalidInput, match="name"):
        job().with_details("  ", JAN, None)
