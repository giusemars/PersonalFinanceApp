"""Pages for income and expense categories (FR-002)."""

from collections import Counter
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request, Response
from fastapi.responses import HTMLResponse

from app.pages import go_to, templates
from core.errors import InvalidInput
from core.ports import DataStore
from core.transactions import Category, TransactionKind

Text = Annotated[str, Form()]


def category_pages(store: DataStore) -> APIRouter:
    router = APIRouter()

    def find(category_id: str) -> Category:
        for category in store.categories():
            if category.id == category_id:
                return category
        raise HTTPException(404, "This category does not exist. It may have been deleted.")

    def list_page(
        request: Request, name: str = "", kind: str = "expense", error: str = ""
    ) -> HTMLResponse:
        context = {
            "categories": store.categories(),
            "counts": Counter(t.category_id for t in store.transactions()),
            "kinds": list(TransactionKind),
            "name": name,
            "kind": kind,
            "error": error,
        }
        status = 422 if error else 200
        return templates.TemplateResponse(request, "categories.html", context, status_code=status)

    def category_page(
        request: Request,
        category: Category,
        *,
        name: str | None = None,
        name_error: str = "",
        delete_error: str = "",
    ) -> HTMLResponse:
        context = {
            "category": category,
            "count": sum(t.category_id == category.id for t in store.transactions()),
            "others": [
                other
                for other in store.categories()
                if other.kind == category.kind and other.id != category.id
            ],
            "name": category.name if name is None else name,
            "name_error": name_error,
            "delete_error": delete_error,
        }
        status = 422 if name_error or delete_error else 200
        return templates.TemplateResponse(request, "category.html", context, status_code=status)

    @router.get("/categories")
    def show_categories(request: Request) -> HTMLResponse:
        return list_page(request)

    @router.post("/categories")
    def add_category(request: Request, name: Text = "", kind: Text = "") -> Response:
        try:
            category = Category.create(name, TransactionKind.parse(kind), store.categories())
        except InvalidInput as error:
            return list_page(request, name, kind, str(error))
        store.save_category(category)
        return go_to("/categories")

    @router.get("/categories/{category_id}")
    def show_category(request: Request, category_id: str) -> HTMLResponse:
        return category_page(request, find(category_id))

    @router.post("/categories/{category_id}")
    def rename_category(request: Request, category_id: str, name: Text = "") -> Response:
        category = find(category_id)
        try:
            renamed = category.renamed(name, store.categories())
        except InvalidInput as error:
            return category_page(request, category, name=name, name_error=str(error))
        store.save_category(renamed)
        return go_to("/categories")

    @router.post("/categories/{category_id}/delete")
    def delete_category(request: Request, category_id: str, move_to: Text = "") -> Response:
        category = find(category_id)
        in_use = any(t.category_id == category_id for t in store.transactions())
        allowed = {
            other.id
            for other in store.categories()
            if other.kind == category.kind and other.id != category_id
        }
        if in_use and move_to not in allowed:
            message = f"Choose another {category.kind.value} category for its transactions."
            return category_page(request, category, delete_error=message)
        store.delete_category(category_id, move_to if in_use else None)
        return go_to("/categories")

    return router
