import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import DEFAULT_PORT, load_config
from app.web import create_app
from core.jobs import Job
from core.paychecks import Paycheck, PaymentId
from core.ports import DataStoreInfo
from core.statements import Import, Settled
from core.transactions import Category, Transaction
from storage.mooney import read_statement

ORIGIN = "http://127.0.0.1:8765"


class FakeStore:
    def info(self) -> DataStoreInfo:
        return DataStoreInfo("made-up location", 7)

    def jobs(self) -> list[Job]:
        return []

    def save_job(self, job: Job) -> None: ...

    def delete_job(self, job_id: str) -> None: ...

    def paychecks(self) -> list[Paycheck]:
        return []

    def save_paycheck(self, paycheck: Paycheck, pdf: bytes | None) -> None: ...

    def paycheck_pdf(self, payment_id: PaymentId) -> bytes | None:
        return None

    def delete_paycheck(self, payment_id: PaymentId) -> None: ...

    def categories(self) -> list[Category]:
        return []

    def save_category(self, category: Category) -> None: ...

    def delete_category(self, category_id: str, move_to: str | None) -> None: ...

    def transactions(self) -> list[Transaction]:
        return []

    def save_transaction(self, transaction: Transaction) -> None: ...

    def delete_transaction(self, transaction_id: str) -> None: ...

    def settled_movements(self) -> list[Settled]:
        return []

    def save_import(self, imported: Import) -> None: ...

    def forget_movement(self, settled_id: str) -> None: ...


@pytest.fixture
def app() -> FastAPI:
    app = create_app(FakeStore(), read_pdf=lambda pdf: [], read_statement=read_statement)

    @app.post("/change")
    def change() -> str:
        return "changed"

    return app


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app, base_url=ORIGIN)


def test_home_works_with_any_data_store(client: TestClient) -> None:
    page = client.get("/")
    assert page.status_code == 200
    assert "made-up location" in page.text


def test_page_files_are_served_by_the_app_itself(client: TestClient) -> None:
    links = re.findall(r'(?:src|href)="([^"]+)"', client.get("/").text)
    assert len(links) >= 4
    for link in links:
        assert link.startswith("/")
        assert client.get(link).status_code == 200


def test_changes_from_the_app_are_accepted(client: TestClient) -> None:
    assert client.post("/change", headers={"Origin": ORIGIN}).status_code == 200


@pytest.mark.parametrize("origin", ["https://example.com", "http://127.0.0.1:3000", "null", None])
def test_changes_from_elsewhere_are_refused(client: TestClient, origin: str | None) -> None:
    headers = {"Origin": origin} if origin else {}
    assert client.post("/change", headers=headers).status_code == 403


def test_other_host_names_are_refused(client: TestClient) -> None:
    assert client.get("/", headers={"Host": "example.com"}).status_code == 400


def test_browser_may_only_contact_the_app(client: TestClient) -> None:
    assert "default-src 'self'" in client.get("/").headers["Content-Security-Policy"]


def test_config_defaults_and_overrides(tmp_path: Path) -> None:
    default = load_config({})
    assert default.data_folder == Path.home() / "Documents" / "PersonalFinance"
    assert default.port == DEFAULT_PORT
    custom = load_config({"FINANCE_DATA_DIR": str(tmp_path), "FINANCE_PORT": "9000"})
    assert (custom.data_folder, custom.port) == (tmp_path, 9000)


@pytest.mark.parametrize("port", ["abc", "0", "70000"])
def test_invalid_port_is_refused(port: str) -> None:
    with pytest.raises(ValueError, match="FINANCE_PORT"):
        load_config({"FINANCE_PORT": port})
