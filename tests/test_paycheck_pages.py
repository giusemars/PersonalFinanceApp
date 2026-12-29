import html
import re
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from pdfs import PAYCHECK, make_pdf

from app.web import create_app
from core.jobs import Job, PaymentKind
from core.months import Month
from core.paychecks import Breakdown, Paycheck, PaymentId
from storage.mooney import read_statement
from storage.pdf import read_words
from storage.sqlite_store import SqliteDataStore

ORIGIN = "http://127.0.0.1:8765"
JOB = Job.create("Bakery", Month(2026, 10), None, 1000_00)
NOVEMBER = PaymentId(JOB.id, Month(2026, 11), PaymentKind.REGULAR)
FORM = {"job": JOB.id, "month": "2026-11", "kind": "regular", "net": "1.120,00"}
PARTS = {"gross": "1500", "bonuses": "200", "taxes": "250", "contributions": "130"}
URL = f"/paychecks/{JOB.id}/2026-11/regular"


@pytest.fixture
def store(tmp_path: Path) -> SqliteDataStore:
    store = SqliteDataStore(tmp_path)
    store.save_job(JOB)
    return store


@pytest.fixture
def client(store: SqliteDataStore) -> TestClient:
    app = create_app(store, read_words, read_statement, today=lambda: date(2026, 12, 28))
    return TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN})


def confirmation(page: str) -> dict[str, str]:
    match = re.search(r'name="confirmed" value="([^"]*)"', page)
    assert match
    return {"confirmed": html.unescape(match[1])}


def test_actual_pay_is_compared_with_the_estimate(
    client: TestClient, store: SqliteDataStore
) -> None:
    assert "Paycheck missing" in client.get("/paychecks").text
    page = client.post("/paychecks", data=FORM | PARTS)
    assert page.is_success
    assert store.paychecks() == [
        Paycheck(NOVEMBER, 1120_00, Breakdown(1500_00, 200_00, 250_00, 130_00))
    ]
    assert "+€120.00" in page.text
    assert "€3,120.00" in page.text
    assert "Estimated: €1,000.00" in client.get(URL).text


def test_net_pay_alone_is_enough(client: TestClient, store: SqliteDataStore) -> None:
    client.post("/paychecks", data=FORM)
    assert store.paychecks() == [Paycheck(NOVEMBER, 1120_00)]


def test_figures_that_do_not_add_up_need_confirmation(
    client: TestClient, store: SqliteDataStore
) -> None:
    wrong = FORM | PARTS | {"net": "1100"}
    page = client.post("/paychecks", data=wrong)
    assert page.status_code == 422
    assert "do not add up" in page.text
    assert store.paychecks() == []

    other = wrong | confirmation(page.text) | {"net": "1090"}
    assert client.post("/paychecks", data=other).status_code == 422
    assert client.post("/paychecks", data=wrong | confirmation(page.text)).is_success
    assert store.paychecks()[0].net == 1100_00


def test_a_second_paycheck_asks_before_replacing(
    client: TestClient, store: SqliteDataStore
) -> None:
    client.post("/paychecks", data=FORM)
    second = FORM | {"net": "1200"}
    page = client.post("/paychecks", data=second)
    assert "Saving replaces it" in page.text
    assert store.paychecks()[0].net == 1120_00
    client.post("/paychecks", data=second | confirmation(page.text))
    assert [paycheck.net for paycheck in store.paychecks()] == [1200_00]

    assert client.post("/paychecks", data=FORM | {"kind": "thirteenth"}).is_success
    assert len(store.paychecks()) == 2


def test_paycheck_can_be_corrected_and_removed(client: TestClient, store: SqliteDataStore) -> None:
    client.post("/paychecks", data=FORM)
    assert client.post(URL, data={"net": "990"}).is_success
    assert store.paychecks() == [Paycheck(NOVEMBER, 990_00)]
    assert client.post(URL, data={"net": "x"}).status_code == 422
    page = client.post(f"{URL}/remove")
    assert store.paychecks() == []
    assert "Paycheck missing" in page.text
    assert client.get(URL).status_code == 404
    assert client.get(f"/paychecks/{JOB.id}/never/regular").status_code == 404


@pytest.mark.parametrize(
    "wrong",
    [
        {"job": "unknown"},
        {"month": "2027-01"},
        {"month": ""},
        {"kind": "other"},
        {"net": ""},
        {"net": "-1"},
        {"taxes": "10"},
        {"gross": "100", "bonuses": "200"},
    ],
)
def test_mistakes_are_explained_and_nothing_is_saved(
    client: TestClient, store: SqliteDataStore, wrong: dict[str, str]
) -> None:
    page = client.post("/paychecks", data=FORM | wrong)
    assert page.status_code == 422
    assert 'class="error"' in page.text
    assert store.paychecks() == []


def test_home_tells_actual_from_estimated(client: TestClient) -> None:
    assert "Estimated net pay" in client.get("/").text
    client.post("/paychecks", data=FORM | {"month": "2026-12"})
    page = client.get("/").text
    assert "€1,120.00" in page
    assert "Actual net pay" in page


def test_job_without_pdfs_has_no_missing_paychecks(
    client: TestClient, store: SqliteDataStore
) -> None:
    details = {"name": "Bakery", "first": "2026-10", "last": "", "no_pdfs": "yes"}
    client.post(f"/jobs/{JOB.id}", data=details)
    assert not store.jobs()[0].has_pdfs
    assert "Paycheck missing" not in client.get("/paychecks").text


def test_deleting_a_job_says_how_many_paychecks_go_with_it(client: TestClient) -> None:
    client.post("/paychecks", data=FORM)
    assert "deletes 1 actual paycheck you" in client.get(f"/jobs/{JOB.id}").text


def test_adding_a_paycheck_without_jobs_starts_with_a_job(
    client: TestClient, store: SqliteDataStore
) -> None:
    store.delete_job(JOB.id)
    assert "Add a job" in client.get("/paychecks/new").text


def choose(client: TestClient, pdf: bytes, url: str = "/paychecks") -> Response:
    keys = {"job": JOB.id, "month": "2026-11", "kind": "regular"}
    return client.post(f"{url}/drafts", data=keys, files={"pdf": ("paycheck.pdf", pdf)})


def draft_in(page: Response) -> dict[str, str]:
    match = re.search(r'name="draft" value="(\w+)"', page.text)
    assert match
    return {"draft": match[1]}


def test_pdf_is_shown_first_and_kept_only_when_saved(
    client: TestClient, store: SqliteDataStore
) -> None:
    page = choose(client, PAYCHECK)
    draft = draft_in(page)
    assert "does not know the layout" in page.text
    assert 'value="2026-11"' in page.text
    assert client.get(f"/paychecks/drafts/{draft['draft']}").content == PAYCHECK
    assert store.paychecks() == []

    assert client.post("/paychecks", data=FORM | draft).is_success
    assert store.paycheck_pdf(NOVEMBER) == PAYCHECK
    assert client.get(f"/paychecks/drafts/{draft['draft']}").status_code == 404
    shown = client.get(f"{URL}/pdf")
    assert shown.content == PAYCHECK
    assert "frame-ancestors 'self'" in shown.headers["Content-Security-Policy"]


def test_correcting_figures_keeps_the_pdf_unless_another_is_chosen(
    client: TestClient, store: SqliteDataStore
) -> None:
    client.post("/paychecks", data=FORM | draft_in(choose(client, PAYCHECK)))
    client.post(URL, data={"net": "990"})
    assert store.paycheck_pdf(NOVEMBER) == PAYCHECK

    other = make_pdf((50, 700, "Netto"))
    draft = draft_in(choose(client, other, URL))
    assert store.paycheck_pdf(NOVEMBER) == PAYCHECK
    client.post(URL, data={"net": "990"} | draft)
    assert store.paycheck_pdf(NOVEMBER) == other
    assert "it and its PDF" in client.post("/paychecks", data=FORM).text


def test_a_draft_survives_mistakes_and_warnings(client: TestClient, store: SqliteDataStore) -> None:
    draft = draft_in(choose(client, PAYCHECK))
    assert draft_in(client.post("/paychecks", data=FORM | draft | {"net": "x"})) == draft
    page = client.post("/paychecks", data=FORM | PARTS | draft | {"net": "5"})
    assert draft_in(page) == draft
    assert store.paychecks() == []


def test_a_scan_can_be_kept_but_other_files_are_refused(client: TestClient) -> None:
    assert "only images" in choose(client, make_pdf()).text
    refused = choose(client, b"<script>alert(1)</script>")
    assert refused.status_code == 422
    assert "Choose a PDF file" in refused.text


def test_a_forgotten_pdf_is_not_silently_left_out(
    client: TestClient, store: SqliteDataStore
) -> None:
    page = client.post("/paychecks", data=FORM | {"draft": "gone"})
    assert "Choose it again" in page.text
    assert store.paychecks() == []


def test_paycheck_without_a_pdf_has_none_to_show(client: TestClient) -> None:
    client.post("/paychecks", data=FORM)
    assert "<iframe" not in client.get(URL).text
    assert client.get(f"{URL}/pdf").status_code == 404
