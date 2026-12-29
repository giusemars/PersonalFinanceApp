"""Pages that import a bank statement (FR-007, FR-008, FR-015, FR-018)."""

from collections.abc import Mapping
from dataclasses import dataclass
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile
from fastapi.responses import HTMLResponse
from starlette.datastructures import FormData

from app.drafts import Drafts, read_pdf_upload
from app.pages import go_to, templates
from core.errors import InvalidInput
from core.paychecks import PaymentId
from core.ports import DataStore, StatementReader
from core.statements import (
    Choice,
    Group,
    Mark,
    Review,
    Row,
    Settled,
    Statement,
    StatementError,
    decide,
    review,
)
from core.transactions import Category, Filter, TransactionKind, select

Values = Mapping[str, str]

# Values of the lists on the page, besides categories and payments.
AS_GROUP = ""
LATER = "later"

LOST_DRAFT = "The statement is no longer in memory. Choose it again."
CHANGED = "Your data changed since this page was opened, so nothing was saved. Check it again."
# A statement has one field for each movement, more than forms may have by default.
MAX_FIELDS = 20_000


@dataclass(frozen=True, slots=True)
class Page:
    """What the review page shows, worked out again from the saved data each time."""

    review: Review
    categories: list[Category]
    settled: list[Settled]

    @property
    def version(self) -> str:
        """Changes with every import, so that a form cannot be saved twice."""
        return f"{len(self.settled)}-{self.settled[-1].id if self.settled else ''}"


async def _form(request: Request) -> FormData:
    return await request.form(max_fields=MAX_FIELDS)


def import_pages(store: DataStore, read_statement: StatementReader) -> APIRouter:
    router = APIRouter()
    drafts = Drafts[Statement]()
    saving = Lock()

    def load(statement: Statement) -> Page:
        categories = list(store.categories())
        entries = select(store.transactions(), categories, Filter()).entries
        settled = list(store.settled_movements())
        found = review(statement, settled, entries, store.jobs(), store.paychecks(), categories)
        return Page(found, categories, settled)

    def choose_page(request: Request, error: str = "") -> HTMLResponse:
        context = {"error": error}
        status = 422 if error else 200
        return templates.TemplateResponse(request, "import.html", context, status_code=status)

    def review_page(
        request: Request,
        draft_id: str,
        statement: Statement,
        page: Page,
        values: Values | None = None,
        error: str = "",
    ) -> HTMLResponse:
        context = {
            "url": f"/import/{draft_id}",
            "statement": statement,
            "page": page,
            "values": _suggestions(page.review) if values is None else values,
            "expenses": [c for c in page.categories if c.kind == TransactionKind.EXPENSE],
            "incomes": [c for c in page.categories if c.kind == TransactionKind.INCOME],
            "payment_value": _payment_value,
            "error": error,
        }
        status = 422 if error else 200
        return templates.TemplateResponse(
            request, "import_review.html", context, status_code=status
        )

    @router.get("/import")
    def choose_statement(request: Request) -> HTMLResponse:
        return choose_page(request)

    @router.post("/import")
    def open_statement(request: Request, pdf: Annotated[UploadFile, File()]) -> Response:
        try:
            draft_id = drafts.add(read_statement(read_pdf_upload(pdf)))
        except (InvalidInput, StatementError) as error:
            return choose_page(request, str(error))
        return go_to(f"/import/{draft_id}")

    @router.get("/import/{draft_id}")
    def show_statement(request: Request, draft_id: str) -> HTMLResponse:
        statement = drafts.get(draft_id)
        if statement is None:
            return choose_page(request, LOST_DRAFT)
        return review_page(request, draft_id, statement, load(statement))

    @router.post("/import/{draft_id}")
    def import_statement(
        request: Request, draft_id: str, form: Annotated[FormData, Depends(_form)]
    ) -> Response:
        statement = drafts.get(draft_id)
        if statement is None:
            return choose_page(request, LOST_DRAFT)
        values = {name: value for name, value in form.items() if isinstance(value, str)}
        with saving:
            page = load(statement)
            if values.get("version") != page.version:
                return review_page(request, draft_id, statement, page, values, CHANGED)
            if "undo" in values:
                internal = {
                    row.settled.id
                    for row in page.review.settled
                    if row.settled and not (row.settled.transaction_id or row.settled.payment_id)
                }
                if values["undo"] in internal:
                    store.forget_movement(values["undo"])
                return review_page(request, draft_id, statement, load(statement), values)
            try:
                store.save_import(decide(_choices(page, values), store.paychecks()))
            except InvalidInput as error:
                return review_page(request, draft_id, statement, page, values, str(error))
        return go_to(f"/import/{draft_id}")

    return router


def _payment_value(payment_id: PaymentId) -> str:
    return f"payment:{payment_id.job_id}:{payment_id.month}:{payment_id.kind.value}"


def _suggestions(found: Review) -> Values:
    values = {}
    for group in found.groups:
        if group.suggested_category:
            values[f"group-{group.key}"] = f"category:{group.suggested_category}"
        for row in group.rows:
            if row.suggested_payment:
                values[f"row-{row.index}"] = _payment_value(row.suggested_payment)
            elif row.recorded:
                values[f"row-{row.index}"] = LATER
    return values


def _choices(page: Page, values: Values) -> list[tuple[Row, Choice]]:
    """The rows that were given a meaning. The others are left for later."""
    choices = []
    for group in page.review.groups:
        for row in group.rows:
            value = values.get(f"row-{row.index}", AS_GROUP)
            if value == AS_GROUP:
                value = values.get(f"group-{group.key}", LATER)
            if value not in {AS_GROUP, LATER}:
                choices.append((row, _choice(page, group, row, value)))
    return choices


def _choice(page: Page, group: Group, row: Row, value: str) -> Choice:
    meanings: dict[str, Choice] = {mark.value: mark for mark in Mark}
    meanings |= {f"category:{category.id}": category for category in page.categories}
    meanings |= {_payment_value(option.id): option.id for option in row.payments}
    if value not in meanings:
        raise InvalidInput(f"Choose again what to do with {group.who}.")
    return meanings[value]
