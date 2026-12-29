from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.web import create_app
from core.transactions import Category, Transaction, TransactionKind
from storage.mooney import read_statement
from storage.pdf import read_words
from storage.sqlite_store import SqliteDataStore

ORIGIN = "http://127.0.0.1:8765"
FOOD = Category("food", "Food", TransactionKind.EXPENSE)
FUN = Category("fun", "Fun", TransactionKind.EXPENSE)
GIFTS = Category("gifts", "Gifts", TransactionKind.INCOME)
FORM = {"day": "2026-12-05", "amount": "1.234,50", "category": "food", "description": " Shop "}


@pytest.fixture
def store(tmp_path: Path) -> SqliteDataStore:
    store = SqliteDataStore(tmp_path)
    for category in (FOOD, FUN, GIFTS):
        store.save_category(category)
    return store


@pytest.fixture
def client(store: SqliteDataStore) -> TestClient:
    app = create_app(store, read_words, read_statement, today=lambda: date(2026, 12, 28))
    return TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN})


def test_transaction_is_added_edited_and_deleted(
    client: TestClient, store: SqliteDataStore
) -> None:
    page = client.post("/transactions", data=FORM)
    assert "-€1,234.50" in page.text
    [added] = store.transactions()
    assert added == Transaction(added.id, date(2026, 12, 5), 1234_50, "food", "Shop")

    url = f"/transactions/{added.id}"
    assert 'value="1234.50"' in client.get(url).text
    change = {"day": "2026-02-10", "amount": "9", "category": "gifts", "description": ""}
    page = client.post(url, data=change)
    # The page shows the whole month the transaction moved to.
    assert str(page.url).endswith("from=2026-02-01&to=2026-02-28")
    assert "+€9.00" in page.text
    assert store.transactions() == [Transaction(added.id, date(2026, 2, 10), 9_00, "gifts")]

    assert client.post(f"{url}/delete").is_success
    assert store.transactions() == []
    assert client.get(url).status_code == 404
    assert client.post(f"{url}/delete").status_code == 404


@pytest.mark.parametrize(
    "wrong", [{"day": "soon"}, {"amount": "0"}, {"category": ""}, {"category": "missing"}]
)
def test_mistakes_are_explained_and_nothing_is_saved(
    client: TestClient, store: SqliteDataStore, wrong: dict[str, str]
) -> None:
    page = client.post("/transactions", data=FORM | wrong)
    assert page.status_code == 422
    assert 'role="alert"' in page.text
    assert "Shop" in page.text
    assert store.transactions() == []


def test_list_starts_with_this_month_and_can_be_filtered(
    client: TestClient, store: SqliteDataStore
) -> None:
    for day, category, text in [
        ("2026-12-31", "food", "Dinner"),
        ("2026-11-30", "fun", "Cinema"),
        ("2026-11-02", "gifts", "Birthday"),
    ]:
        store.save_transaction(Transaction(text, date.fromisoformat(day), 1_00, category, text))

    def shown(query: str) -> set[str]:
        page = client.get(f"/transactions{query}").text
        return {text for text in ("Dinner", "Cinema", "Birthday") if text in page}

    assert shown("") == {"Dinner"}
    assert shown("?from=&to=&type=&category=") == {"Dinner", "Cinema", "Birthday"}
    assert shown("?type=income") == {"Birthday"}
    assert shown("?category=fun") == {"Cinema"}
    assert shown("?from=2026-11-01&to=2026-11-30&type=expense") == {"Cinema"}
    for wrong in ("?from=2026-12-01&to=2026-11-01", "?type=other", "?from=soon"):
        assert client.get(f"/transactions{wrong}").status_code == 422


def test_categories_are_added_and_renamed(client: TestClient, store: SqliteDataStore) -> None:
    assert client.post("/categories", data={"name": "Rent", "kind": "expense"}).is_success
    assert "Rent" in client.get("/categories").text
    assert client.post("/categories", data={"name": "rent", "kind": "expense"}).status_code == 422
    assert client.post("/categories", data={"name": "Rent", "kind": ""}).status_code == 422
    assert client.post("/categories/food", data={"name": "Fun"}).status_code == 422
    assert client.post("/categories/food", data={"name": "Groceries"}).is_success
    assert [c.name for c in store.categories()] == ["Fun", "Gifts", "Groceries", "Rent"]


def test_deleting_a_category_keeps_its_transactions(
    client: TestClient, store: SqliteDataStore
) -> None:
    client.post("/transactions", data=FORM)
    for move_to in ("", "food", "gifts", "missing"):
        refused = client.post("/categories/food/delete", data={"move_to": move_to})
        assert refused.status_code == 422
    assert client.post("/categories/food/delete", data={"move_to": "fun"}).is_success
    assert [t.category_id for t in store.transactions()] == ["fun"]
    assert client.post("/categories/gifts/delete").is_success
    assert store.categories() == [FUN]


def test_text_is_shown_as_typed(client: TestClient) -> None:
    client.post("/categories", data={"name": "<b>Odd</b>", "kind": "expense"})
    page = client.post("/transactions", data=FORM | {"description": "<script>alert(1)"})
    assert "<script>alert" not in page.text
    assert "<b>Odd" not in page.text


def test_first_transaction_needs_a_category(tmp_path: Path) -> None:
    app = create_app(SqliteDataStore(tmp_path / "empty"), read_words, read_statement)
    client = TestClient(app, base_url=ORIGIN)
    assert "Add a category first" in client.get("/transactions/new").text
    assert "No transactions yet" in client.get("/transactions").text
