"""Pages for income and expenses (FR-003, FR-004, FR-006)."""

from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse

from app.pages import go_to, templates
from core.errors import InvalidInput
from core.money import format_plain, parse_signed_euro
from core.months import Month
from core.ports import DataStore
from core.transactions import (
    Category,
    Filter,
    Selection,
    Transaction,
    TransactionKind,
    parse_day,
    select,
)

Text = Annotated[str, Form()]
Values = Mapping[str, str]


def transaction_pages(store: DataStore, today: Callable[[], date]) -> APIRouter:
    router = APIRouter()

    def find(transaction_id: str) -> Transaction:
        for transaction in store.transactions():
            if transaction.id == transaction_id:
                return transaction
        raise HTTPException(404, "This transaction does not exist. It may have been deleted.")

    def form_page(
        request: Request, values: Values, transaction: Transaction | None = None, error: str = ""
    ) -> HTMLResponse:
        context = {
            "transaction": transaction,
            "values": values,
            "categories": store.categories(),
            "kinds": list(TransactionKind),
            "error": error,
        }
        status = 422 if error else 200
        return templates.TemplateResponse(request, "transaction.html", context, status_code=status)

    def read(day: str, amount: str, category: str, description: str) -> Transaction:
        return Transaction.create(
            parse_day(day), parse_signed_euro(amount), _category(category, store), description
        )

    @router.get("/transactions")
    def show_transactions(
        request: Request,
        first: Annotated[str, Query(alias="from")] = "",
        last: Annotated[str, Query(alias="to")] = "",
        kind: Annotated[str, Query(alias="type")] = "",
        category: str = "",
    ) -> HTMLResponse:
        if not request.query_params:
            first, last = _month_of(today())
        transactions, categories = store.transactions(), store.categories()
        error = ""
        try:
            wanted = Filter(
                parse_day(first) if first else None,
                parse_day(last) if last else None,
                TransactionKind.parse(kind) if kind else None,
                category or None,
            )
            selection = select(transactions, categories, wanted)
        except InvalidInput as problem:
            selection, error = Selection(), str(problem)
        context = {
            "selection": selection,
            "has_any": bool(transactions),
            "categories": categories,
            "kinds": list(TransactionKind),
            "values": {"from": first, "to": last, "type": kind, "category": category},
            "error": error,
        }
        status = 422 if error else 200
        return templates.TemplateResponse(request, "transactions.html", context, status_code=status)

    @router.get("/transactions/new")
    def new_transaction(request: Request) -> HTMLResponse:
        return form_page(request, {"day": today().isoformat()})

    @router.post("/transactions")
    def add_transaction(
        request: Request,
        day: Text = "",
        amount: Text = "",
        category: Text = "",
        description: Text = "",
    ) -> Response:
        try:
            transaction = read(day, amount, category, description)
        except InvalidInput as error:
            values = _values(day, amount, category, description)
            return form_page(request, values, error=str(error))
        store.save_transaction(transaction)
        return _go_to_month(transaction.day)

    @router.get("/transactions/{transaction_id}")
    def show_transaction(request: Request, transaction_id: str) -> HTMLResponse:
        found = find(transaction_id)
        values = _values(
            found.day.isoformat(), format_plain(found.cents), found.category_id, found.description
        )
        return form_page(request, values, found)

    @router.post("/transactions/{transaction_id}")
    def change_transaction(
        request: Request,
        transaction_id: str,
        day: Text = "",
        amount: Text = "",
        category: Text = "",
        description: Text = "",
    ) -> Response:
        found = find(transaction_id)
        try:
            changed = replace(read(day, amount, category, description), id=found.id)
        except InvalidInput as error:
            values = _values(day, amount, category, description)
            return form_page(request, values, found, str(error))
        store.save_transaction(changed)
        return _go_to_month(changed.day)

    @router.post("/transactions/{transaction_id}/delete")
    def delete_transaction(transaction_id: str) -> Response:
        found = find(transaction_id)
        store.delete_transaction(transaction_id)
        return _go_to_month(found.day)

    return router


def _category(category_id: str, store: DataStore) -> Category:
    for category in store.categories():
        if category.id == category_id:
            return category
    raise InvalidInput("Choose a category.")


def _values(day: str, amount: str, category: str, description: str) -> Values:
    return {"day": day, "amount": amount, "category": category, "description": description}


def _month_of(day: date) -> tuple[str, str]:
    """The first and last day of the month."""
    month = Month.of(day)
    # Day 28 plus 4 days always falls in the next month.
    after = day.replace(day=28) + timedelta(days=4)
    return f"{month}-01", (after - timedelta(days=after.day)).isoformat()


def _go_to_month(day: date) -> Response:
    """Show the month of a transaction, so that the change is visible."""
    first, last = _month_of(day)
    return go_to(f"/transactions?from={first}&to={last}")
