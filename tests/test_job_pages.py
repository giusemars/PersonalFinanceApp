import re
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from app.web import create_app
from core.jobs import Pay, ThirteenthPayment
from core.months import Month
from storage.mooney import read_statement
from storage.pdf import read_words
from storage.sqlite_store import SqliteDataStore

ORIGIN = "http://127.0.0.1:8765"
FORM = {"name": "Bakery", "amount": "1.850,50", "first": "2026-01", "period": "no-end"}


@pytest.fixture
def store(tmp_path: Path) -> SqliteDataStore:
    return SqliteDataStore(tmp_path)


@pytest.fixture
def client(store: SqliteDataStore) -> TestClient:
    app = create_app(store, read_words, read_statement, today=lambda: date(2026, 12, 28))
    return TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN})


def add(client: TestClient, **changes: str) -> Response:
    return client.post("/jobs", data=FORM | changes)


def test_jobs_with_different_periods_are_added_up(
    client: TestClient, store: SqliteDataStore
) -> None:
    add(client, has_thirteenth="yes", thirteenth_month="12", thirteenth_amount="1700")
    add(client, name="Contract", amount="500", period="fixed", length="3", unit="years")
    add(client, name="Translation", amount="99.50", first="2026-12", period="once")

    assert {job.name: str(job.last) for job in store.jobs()} == {
        "Bakery": "None",
        "Contract": "2028-12",
        "Translation": "2026-12",
    }
    assert "€4,150.00" in client.get("/").text
    page = client.get("/paychecks").text
    assert all(name in page for name in ["Bakery", "Contract", "Translation"])
    assert "€4,150.00" in page
    assert "Translation" not in re.sub(
        r"(?s)<ul.*?</ul>", "", client.get("/paychecks?year=2027").text
    )


@pytest.mark.parametrize(
    "wrong",
    [
        {"name": " "},
        {"amount": "lots"},
        {"first": "soon"},
        {"period": ""},
        {"period": "fixed", "length": "0", "unit": "years"},
        {"period": "fixed", "length": "9999", "unit": "years"},
        {"has_thirteenth": "yes", "thirteenth_month": "12", "thirteenth_amount": ""},
        {"has_thirteenth": "yes", "thirteenth_month": "13", "thirteenth_amount": "5"},
    ],
)
def test_mistakes_are_explained_and_nothing_is_saved(
    client: TestClient, store: SqliteDataStore, wrong: dict[str, str]
) -> None:
    page = add(client, **wrong)
    assert page.status_code == 422
    assert 'role="alert"' in page.text
    if "name" not in wrong:
        assert 'value="Bakery"' in page.text
    assert store.jobs() == []


def test_pay_can_be_changed_and_the_change_removed(
    client: TestClient, store: SqliteDataStore
) -> None:
    add(client)
    url = f"/jobs/{store.jobs()[0].id}"
    extra = {"has_thirteenth": "yes", "thirteenth_month": "7", "thirteenth_amount": "900"}
    assert client.post(f"{url}/pay", data={"start": "2027-01", "amount": "2000"} | extra).is_success
    assert store.jobs()[0].pay == (
        Pay(Month(2026, 1), 1850_50),
        Pay(Month(2027, 1), 2000_00, ThirteenthPayment(7, 900_00)),
    )
    refused = client.post(f"{url}/pay", data={"start": "2025-01", "amount": "2000"})
    assert refused.status_code == 422
    assert "outside the period" in refused.text
    assert client.post(f"{url}/pay/2027-01/remove").is_success
    assert store.jobs()[0].pay == (Pay(Month(2026, 1), 1850_50),)
    assert client.post(f"{url}/pay/2026-01/remove").status_code == 422


def test_job_can_be_ended_and_deleted(client: TestClient, store: SqliteDataStore) -> None:
    add(client)
    url = f"/jobs/{store.jobs()[0].id}"
    details = {"name": "Old bakery", "first": "2026-01", "last": "2026-06"}
    assert client.post(url, data=details).is_success
    assert store.jobs()[0].last == Month(2026, 6)
    assert "Ended" in client.get("/paychecks").text
    assert client.post(url, data=details | {"last": "2025-06"}).status_code == 422

    assert client.post(f"{url}/delete").is_success
    assert store.jobs() == []
    assert client.get(url).status_code == 404


def test_names_are_shown_as_plain_text(client: TestClient) -> None:
    add(client, name="<script>alert(1)</script>")
    assert "<script>alert" not in client.get("/paychecks").text
