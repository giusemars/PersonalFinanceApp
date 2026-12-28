"""Pages of the app."""

from collections.abc import Callable
from datetime import date

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.jobs import job_pages
from app.pages import FOLDER
from app.paychecks import paycheck_pages
from app.security import protect
from core.ports import DataStore, PdfReader


def create_app(
    store: DataStore, read_pdf: PdfReader, today: Callable[[], date] = date.today
) -> FastAPI:
    # The built-in API pages load files from the internet, so they are turned off.
    app = FastAPI(title="Personal Finance", docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=FOLDER / "static"), name="static")
    protect(app)
    app.include_router(paycheck_pages(store, read_pdf, today))
    app.include_router(job_pages(store, today))
    return app
