from datetime import date

import pytest

from core.errors import InvalidInput
from core.transactions import (
    Category,
    Filter,
    Transaction,
    TransactionKind,
    parse_day,
    select,
)

FOOD = Category("food", "Food", TransactionKind.EXPENSE)
FUN = Category("fun", "Fun", TransactionKind.EXPENSE)
GIFTS = Category("gifts", "Gifts", TransactionKind.INCOME)
CATEGORIES = [FOOD, FUN, GIFTS]
TRANSACTIONS = [
    Transaction("d", date(2026, 2, 1), 40_00, "gifts"),
    Transaction("c", date(2026, 1, 31), 20_10, "fun"),
    Transaction("b", date(2026, 1, 15), 10_05, "food"),
    Transaction("a", date(2026, 1, 1), 5_00, "food"),
]


@pytest.mark.parametrize(
    ("wanted", "ids"),
    [
        (Filter(), "dcba"),
        (Filter(first=date(2026, 1, 1), last=date(2026, 1, 31)), "cba"),
        (Filter(first=date(2026, 1, 15)), "dcb"),
        (Filter(last=date(2026, 1, 15)), "ba"),
        (Filter(kind=TransactionKind.INCOME), "d"),
        (Filter(category_id="food"), "ba"),
        (Filter(kind=TransactionKind.INCOME, category_id="food"), ""),
    ],
)
def test_filters_combine_and_include_both_days(wanted: Filter, ids: str) -> None:
    chosen = select(TRANSACTIONS, CATEGORIES, wanted)
    assert "".join(entry.transaction.id for entry in chosen.entries) == ids


def test_totals_separate_income_from_expenses() -> None:
    chosen = select(TRANSACTIONS, CATEGORIES, Filter())
    assert (chosen.income, chosen.expenses, chosen.difference) == (40_00, 35_15, 4_85)


def test_period_must_be_in_order() -> None:
    with pytest.raises(InvalidInput):
        Filter(first=date(2026, 2, 1), last=date(2026, 1, 1))


def test_category_names_are_unique_within_their_kind() -> None:
    with pytest.raises(InvalidInput, match="already"):
        Category.create(" food ", TransactionKind.EXPENSE, CATEGORIES)
    with pytest.raises(InvalidInput, match="already"):
        FUN.renamed("FOOD", CATEGORIES)
    assert Category.create("Food", TransactionKind.INCOME, CATEGORIES).name == "Food"
    assert FOOD.renamed("food", CATEGORIES).name == "food"


@pytest.mark.parametrize("text", ["", "2026-02-30", "31/12/2026", "soon"])
def test_invalid_days_are_refused(text: str) -> None:
    with pytest.raises(InvalidInput):
        parse_day(text)


def test_unusable_transactions_are_refused() -> None:
    for day, cents, description in [
        (date(26, 1, 1), 1, ""),
        (date(2026, 1, 1), 0, ""),
        (date(2026, 1, 1), 1, "x" * 201),
    ]:
        with pytest.raises(InvalidInput):
            Transaction.create(day, cents, FOOD, description)
