import re
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from statements import ITEMS, card, make_statement

from app.web import create_app
from core.jobs import Job, PaymentKind
from core.months import Month
from core.paychecks import Paycheck, PaymentId
from core.statements import Movement, MovementKind, Statement
from core.transactions import Category, Transaction, TransactionKind
from storage.mooney import read_statement
from storage.pdf import read_words
from storage.sqlite_store import SqliteDataStore

ORIGIN = "http://127.0.0.1:8765"
FOOD = Category("food", "Food", TransactionKind.EXPENSE)
GIFTS = Category("gifts", "Gifts", TransactionKind.INCOME)
JOB = Job.create("Bakery", Month(2026, 1), None, 1210_00)
PAY = PaymentId(JOB.id, Month(2026, 1), PaymentKind.REGULAR)
PDF = make_statement()


@pytest.fixture
def store(tmp_path: Path) -> SqliteDataStore:
    store = SqliteDataStore(tmp_path)
    store.save_category(FOOD)
    store.save_category(GIFTS)
    store.save_job(JOB)
    return store


@pytest.fixture
def client(store: SqliteDataStore) -> TestClient:
    app = create_app(store, read_words, read_statement, today=lambda: date(2026, 12, 28))
    return TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN})


def choose(client: TestClient, pdf: bytes = PDF) -> Response:
    return client.post("/import", files={"pdf": ("s.pdf", pdf, "application/pdf")})


def form(page: Response) -> dict[str, str]:
    """The values a browser would send without any change by the user."""
    values = dict(re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', page.text))
    for name, options in re.findall(r'(?s)<select name="([^"]+)".*?>(.*?)</select>', page.text):
        chosen = re.search(r'value="([^"]*)" selected', options)
        first = re.search(r'value="([^"]*)"', options)
        assert first
        values[name] = (chosen or first)[1]
    return values


def send(client: TestClient, page: Response, **changes: str) -> Response:
    values = form(page) | {name.replace("_", "-"): value for name, value in changes.items()}
    return client.post(str(page.url), data=values)


def test_nothing_is_saved_until_categories_are_chosen(
    client: TestClient, store: SqliteDataStore
) -> None:
    page = choose(client)
    assert page.status_code == 200
    assert "8 movements to import" in page.text
    assert "do not add up" not in page.text
    assert store.settled_movements() == []
    # Only the salary has a suggestion, so only that is imported.
    page = send(client, page)
    assert "7 movements to import" in page.text
    assert store.transactions() == []
    assert store.paychecks() == [Paycheck(PAY, 1200_00)]


def test_statement_is_imported_once(client: TestClient, store: SqliteDataStore) -> None:
    page = choose(client)
    page = send(
        client,
        page,
        group_0="category:food",
        row_2="later",
        group_3="category:food",
        group_4="category:food",
        group_6="internal",
        group_7="category:food",
    )
    assert "1 movement to import" in page.text
    assert sorted(t.cents for t in store.transactions()) == [-13_99, 90, 2_00, 3_50, 1013_99]
    assert "€1,006.40" in client.get("/transactions?from=&to=").text

    # The other identical payment is still new, and its category is suggested.
    again = choose(client)
    assert form(again)["group-2"] == "category:food"
    page = send(client, again)
    assert "Everything is imported" in page.text
    assert len(store.transactions()) == 6
    assert "Everything is imported" in choose(client).text


def test_form_cannot_be_saved_twice(client: TestClient, store: SqliteDataStore) -> None:
    page = choose(client)
    assert send(client, page, group_0="category:food").status_code == 200
    refused = send(client, page, group_0="category:food")
    assert refused.status_code == 422
    assert "nothing was saved" in refused.text
    assert len(store.transactions()) == 3


def test_hand_entered_transaction_is_matched(client: TestClient, store: SqliteDataStore) -> None:
    store.save_transaction(Transaction("mine", date(2026, 1, 8), 3_50, "food", "Coffee"))
    page = choose(client)
    assert "Maybe already recorded" in page.text
    assert form(page)["row-1"] == "later"
    send(client, page, row_1="recorded")
    assert len(store.transactions()) == 1
    assert "Maybe already recorded" not in choose(client).text


def test_deleting_what_was_imported_makes_it_new_again(
    client: TestClient, store: SqliteDataStore
) -> None:
    send(client, choose(client), group_3="category:food")
    assert "6 movements to import" in choose(client).text
    client.post(f"/transactions/{store.transactions()[0].id}/delete")
    assert "7 movements to import" in choose(client).text
    # Changing the paycheck keeps the match, and removing it does not.
    url = f"/paychecks/{JOB.id}/2026-01/regular"
    client.post(url, data={"net": "1199"})
    assert "7 movements to import" in choose(client).text
    client.post(f"{url}/remove")
    assert "8 movements to import" in choose(client).text


def test_internal_movement_can_be_undone(client: TestClient, store: SqliteDataStore) -> None:
    page = send(client, choose(client), group_6="internal")
    [internal] = [s for s in store.settled_movements() if not s.payment_id]
    [paid] = [s for s in store.settled_movements() if s.payment_id]
    page = send(client, page, group_0="category:food", undo=paid.id)
    assert len(store.settled_movements()) == 2
    page = send(client, page, group_0="category:food", undo=internal.id)
    assert "7 movements to import" in page.text
    # Undoing saves nothing else and keeps the other choices.
    assert store.transactions() == []
    assert form(page)["group-0"] == "category:food"


@pytest.mark.parametrize(
    "wrong",
    [
        {"group_0": "category:gifts"},
        {"group_0": "category:missing"},
        {"group_0": "recorded"},
        {"group_0": f"payment:{JOB.id}:2026-01:regular"},
        {"row_4": f"payment:{JOB.id}:2026-01:regular"},
    ],
)
def test_impossible_choices_save_nothing(
    client: TestClient, store: SqliteDataStore, wrong: dict[str, str]
) -> None:
    page = send(client, choose(client), group_7="category:food", **wrong)
    assert page.status_code == 422
    assert 'role="alert"' in page.text
    assert store.settled_movements() == []
    assert store.transactions() == []


def test_unusable_files_are_explained(client: TestClient) -> None:
    assert "Choose a PDF" in choose(client, b"text").text
    assert "not a statement" in choose(client, make_statement(title="Other")).text
    assert "no longer in memory" in client.get("/import/gone").text
    assert "no longer in memory" in client.post("/import/gone").text


def test_unexplained_balance_is_shown(client: TestClient) -> None:
    page = choose(client, make_statement(ITEMS[1:]))
    assert "do not add up" in page.text
    assert "-€0.90" in page.text


def test_bank_text_is_shown_as_plain_text(client: TestClient) -> None:
    item = card("10/01", "08/01/2026", "1,00", "ROMA (ITA) <script>")
    assert "<script>" not in choose(client, make_statement((item,))).text.split("<main>")[1]


def test_long_statements_fit_in_one_form(store: SqliteDataStore) -> None:
    day = date(2026, 1, 8)
    movements = tuple(
        Movement(day, day, -1_00, MovementKind.CARD, f"Bar {n}", f"POS {n}", f"Bar {n}")
        for n in range(1200)
    )
    long = Statement(day, 1200_00, 0, movements)
    app = create_app(store, read_words, lambda pdf: long)
    client = TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN})
    page = send(client, choose(client), group_1199="category:food")
    assert "1199 movements to import" in page.text
    assert len(store.transactions()) == 1
