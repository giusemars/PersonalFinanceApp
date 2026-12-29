from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from app.main import add_default_categories
from core.defaults import (
    _RECEIVED,
    _SENT,
    _SHOPS,
    EXPENSES,
    INCOMES,
    default_categories,
    shop_category,
    transfer_category,
)
from core.statements import Movement, MovementKind, Settled, Statement, review
from core.transactions import Entry, Transaction, TransactionKind
from storage.sqlite_store import SqliteDataStore

DAY = date(2026, 1, 8)
CATEGORIES = default_categories()
NAMES = {category.id: (category.kind.value, category.name) for category in CATEGORIES}


def movement(who: str, cents: int = -1_00, kind: MovementKind = MovementKind.CARD) -> Movement:
    return Movement(DAY, DAY, cents, kind, who, who, who)


def suggested(*movements: Movement) -> list[tuple[str, str] | None]:
    statement = Statement(DAY, 0, 0, movements)
    groups = review(statement, [], [], [], [], CATEGORIES).groups
    return [NAMES.get(group.suggested_category or "") for group in groups]


def test_defaults_are_added_only_when_there_are_no_categories(tmp_path: Path) -> None:
    store = SqliteDataStore(tmp_path)
    add_default_categories(store)
    assert len(store.categories()) == len(EXPENSES) + len(INCOMES)
    for category in store.categories()[1:]:
        store.delete_category(category.id, None)
    kept = store.categories()
    add_default_categories(store)
    assert store.categories() == kept


def test_every_rule_leads_to_a_default_category() -> None:
    assert {name for name, _ in (*_SHOPS, *_SENT)} <= set(EXPENSES)
    assert {name for name, _ in _RECEIVED} <= set(INCOMES)


@pytest.mark.parametrize(
    ("shop", "name"),
    [
        ("CONAD CITY", "Groceries"),
        ("AMAZON PRIME", "Subscriptions"),
        ("AMAZON.IT", "Shopping"),
        ("PAYPAL PLAYSTATION", "Games and apps"),
        ("PV1234", "Car and fuel"),
        ("Farmacia Verdi", "Health"),
        ("MC DONALD S", "Eating out"),
        ("BAR ROSSI", "Coffee and snacks"),
        ("BARBARA VERDI", None),
        ("PAYPAL", None),
    ],
)
def test_shops_are_recognised_by_whole_words(shop: str, name: str | None) -> None:
    assert shop_category(shop) == name


def test_transfers_are_recognised_by_direction() -> None:
    assert transfer_category("TIZIO VERDINI REGALO", received=False) == "Gifts"
    assert transfer_category("TIZIO VERDINI REGALO", received=True) == "Family and gifts"
    assert transfer_category("TIZIO VERDINI", received=True) is None


def test_categories_are_suggested_for_new_shops() -> None:
    assert suggested(movement("CONAD")) == [("expense", "Groceries")]
    assert suggested(movement("CONAD", 1_00, MovementKind.REFUND)) == [("expense", "Groceries")]
    assert suggested(movement("Bollo", kind=MovementKind.FEE)) == [("expense", "Fees and taxes")]
    assert suggested(movement("Cash", kind=MovementKind.CASH)) == [("expense", "Cash withdrawals")]
    gift = movement("TIZIO REGALO", 1_00, MovementKind.TRANSFER)
    assert suggested(gift) == [("income", "Family and gifts")]


def test_nothing_is_suggested_when_movements_of_a_person_differ() -> None:
    gift = replace(
        movement("TIZIO", 1_00, MovementKind.TRANSFER), description="TIZIO REGALO", text="a"
    )
    assert suggested(gift, movement("TIZIO", 2_00, MovementKind.TRANSFER)) == [None]
    # A salary must never become income by itself, because its paycheck is counted.
    assert suggested(gift, movement("TIZIO", 2_00, MovementKind.SALARY)) == [None]
    assert suggested(movement("REGALO", 2_00, MovementKind.SALARY)) == [None]


def test_the_category_used_before_wins_and_missing_ones_are_not_suggested() -> None:
    other = next(c for c in CATEGORIES if c.name == "Other" and c.kind == TransactionKind.EXPENSE)
    old = Settled("s", movement("CONAD", -2_00), "t")
    entry = Entry(Transaction("t", DAY, 2_00, other.id), other)
    statement = Statement(DAY, 0, 0, (movement("CONAD"),))
    [group] = review(statement, [old], [entry], [], [], CATEGORIES).groups
    assert group.suggested_category == other.id
    [group] = review(statement, [], [], [], [], [other]).groups
    assert group.suggested_category is None
