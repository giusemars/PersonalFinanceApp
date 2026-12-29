from dataclasses import replace
from datetime import date

import pytest
from pdfs import PAYCHECK
from statements import ITEMS, SHOP, card, make_statement, salary

from core.errors import InvalidInput
from core.jobs import Job, PaymentKind, ThirteenthPayment
from core.months import Month
from core.paychecks import Paycheck, PaymentId
from core.statements import (
    Mark,
    MovementKind,
    Settled,
    Statement,
    StatementError,
    decide,
    review,
)
from core.transactions import Category, Entry, Transaction, TransactionKind
from storage.mooney import read_statement

FOOD = Category("food", "Food", TransactionKind.EXPENSE)
GIFTS = Category("gifts", "Gifts", TransactionKind.INCOME)
JAN = Month(2026, 1)


@pytest.fixture(scope="module")
def statement() -> Statement:
    return read_statement(make_statement())


def test_statement_is_read_across_pages(statement: Statement) -> None:
    assert (statement.opening, statement.closing, statement.gap) == (1000_00, 1090_10, 0)
    assert statement.closing_day == date(2026, 1, 31)
    assert [(m.booked.isoformat(), m.day.isoformat(), m.cents) for m in statement.movements] == [
        ("2026-01-02", "2025-12-31", -90),
        ("2026-01-10", "2026-01-08", -3_50),
        ("2026-01-10", "2026-01-08", -3_50),
        ("2026-01-12", "2026-01-11", -1013_99),
        ("2026-01-20", "2026-01-19", 13_99),
        ("2026-01-27", "2026-01-27", 1200_00),
        ("2026-01-28", "2026-01-28", -100_00),
        ("2026-01-31", "2026-01-31", -2_00),
    ]


def test_kind_and_shop_are_recognised(statement: Statement) -> None:
    found = [(m.kind, m.who, m.description) for m in statement.movements[2:]]
    assert found == [
        (MovementKind.CARD, "BAR ROSSI", "BAR ROSSI, ROMA"),
        (MovementKind.CARD, "WEB SHOP", "WEB SHOP 441GW7J"),
        (MovementKind.REFUND, "WEB SHOP", "WEB SHOP 9X2AB31"),
        (MovementKind.SALARY, "FORNO VERDI", "FORNO VERDI EMOLUMENTI"),
        (MovementKind.TRANSFER, "TIZIO VERDINI", "TIZIO VERDINI RISPARMI"),
        (MovementKind.FEE, "Imposta di bollo", "Imposta di bollo: su e/c"),
    ]


def test_booking_year_is_worked_out_from_the_closing_day() -> None:
    items = (card("31/12", "30/12/2025", "1,00", "ROMA (ITA) BAR"), SHOP)
    read = read_statement(make_statement(items))
    assert [m.booked for m in read.movements] == [date(2025, 12, 31), date(2026, 1, 10)]


def test_wrong_balance_is_noticed() -> None:
    assert read_statement(make_statement(ITEMS[1:])).gap == -90


@pytest.mark.parametrize(
    ("pdf", "reason"),
    [
        (PAYCHECK, "not a statement"),
        (make_statement(title="RENDICONTO"), "not a statement"),
        (b"%PDF-1.4 broken", "damaged"),
        (make_statement((("99/01", *SHOP[1:]),)), "99/01"),
        (make_statement((("10/01", "", *SHOP[2:]),)), "cannot be read"),
        (make_statement((("10/01", "08/01/2026", "", "", SHOP[4]),)), "Page 1 has a line"),
        (make_statement((("10/01", "08/01/2026", "1,00", "2,00", SHOP[4]),)), "Page 1 has a line"),
    ],
)
def test_statement_that_is_not_understood_is_refused(pdf: bytes, reason: str) -> None:
    with pytest.raises(StatementError, match=reason):
        read_statement(pdf)


def test_identical_movements_are_counted_not_merged(statement: Statement) -> None:
    first = Settled("s", statement.movements[1])
    found = review(statement, [first], [], [], [])
    assert [row.index for row in found.settled] == [1]
    [shop] = [group for group in found.groups if group.who == "BAR ROSSI"]
    assert [row.index for row in shop.rows] == [0, 2]


def test_a_movement_is_recognised_if_the_text_is_spaced_differently(statement: Statement) -> None:
    movement = statement.movements[1]
    old = Settled("s", replace(movement, text=movement.text.replace(" ", "")))
    assert len(review(statement, [old], [], [], []).settled) == 1


def test_hand_entered_transactions_are_flagged_once(statement: Statement) -> None:
    near = Entry(Transaction("t", date(2026, 1, 9), 3_50, "food"), FOOD)
    far = Entry(Transaction("u", date(2026, 1, 20), 90, "food"), FOOD)
    income = Entry(Transaction("v", date(2026, 1, 11), 1013_99, "gifts"), GIFTS)
    found = review(statement, [], [near, far, income], [], [])
    flagged = [(r.index, r.recorded) for g in found.groups for r in g.rows if r.recorded]
    assert flagged == [(1, near)]


def test_category_of_a_shop_is_remembered(statement: Statement) -> None:
    entry = Entry(Transaction("t", date(2026, 1, 8), 3_50, "food"), FOOD)
    old = Settled("s", statement.movements[1], transaction_id="t")
    found = review(statement, [old], [entry], [], [])
    assert {g.who: g.suggested_category for g in found.groups}["BAR ROSSI"] == "food"


def test_refund_lowers_spending_and_income_does_not(statement: Statement) -> None:
    rows = {row.index: row for g in review(statement, [], [], [], []).groups for row in g.rows}
    done = decide([(rows[3], FOOD), (rows[4], FOOD), (rows[5], GIFTS)], [])
    assert [t.cents for t in done.transactions] == [1013_99, -13_99, 1200_00]
    assert [s.transaction_id for s in done.settled] == [t.id for t in done.transactions]
    assert done.transactions[0].day == date(2026, 1, 11)
    with pytest.raises(InvalidInput):
        decide([(rows[3], GIFTS)], [])
    with pytest.raises(InvalidInput):
        decide([(rows[3], Mark.RECORDED)], [])
    assert decide([(rows[6], Mark.INTERNAL)], []).transactions == ()


def test_salaries_are_paired_with_the_closest_payments() -> None:
    job = Job.create("Bakery", Month(2025, 12), None, 1210_00, ThirteenthPayment(1, 800_00))
    items = (salary("27/01", "27/01/2026", "790,00"), salary("27/01", "27/01/2026", "1.200,00"))
    [group] = review(read_statement(make_statement(items)), [], [], [job], []).groups
    regular = PaymentId(job.id, JAN, PaymentKind.REGULAR)
    extra = PaymentId(job.id, JAN, PaymentKind.THIRTEENTH)
    assert [row.suggested_payment for row in group.rows] == [extra, regular]

    done = decide([(group.rows[0], extra), (group.rows[1], regular)], [Paycheck(regular, 1200_00)])
    assert done.transactions == ()
    # A paycheck that is already there is left alone.
    assert done.paychecks == (Paycheck(extra, 790_00),)
    with pytest.raises(InvalidInput, match="same payment"):
        decide([(group.rows[0], regular), (group.rows[1], regular)], [])


def test_payment_is_offered_only_once(statement: Statement) -> None:
    job = Job.create("Bakery", JAN, None, 1200_00)
    payment = PaymentId(job.id, JAN, PaymentKind.REGULAR)
    other = Settled("s", replace(statement.movements[5], cents=5), payment_id=payment)
    rows = [row for g in review(statement, [other], [], [job], []).groups for row in g.rows]
    assert all(row.payments == () for row in rows)
