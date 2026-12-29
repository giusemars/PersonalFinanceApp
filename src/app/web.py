"""Pages of the app."""

from collections.abc import Callable
from datetime import date

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.categories import category_pages
from app.imports import import_pages
from app.jobs import job_pages
from app.pages import FOLDER
from app.paychecks import paycheck_pages
from app.security import protect
from app.transactions import transaction_pages
from core.ports import DataStore, PdfReader, StatementReader


def create_app(
    store: DataStore,
    read_pdf: PdfReader,
    read_statement: StatementReader,
    today: Callable[[], date] = date.today,
) -> FastAPI:
    # The built-in API pages load files from the internet, so they are turned off.
    app = FastAPI(title="Personal Finance", docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=FOLDER / "static"), name="static")
    protect(app)
    app.include_router(paycheck_pages(store, read_pdf, today))
    app.include_router(job_pages(store, today))
    app.include_router(transaction_pages(store, today))
    app.include_router(category_pages(store))
    app.include_router(import_pages(store, read_statement))
    return app
