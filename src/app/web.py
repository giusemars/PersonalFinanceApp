"""Pages of the app."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.security import protect
from core.ports import DataStore

FOLDER = Path(__file__).parent
templates = Jinja2Templates(directory=FOLDER / "templates")


def create_app(store: DataStore) -> FastAPI:
    # The built-in API pages load files from the internet, so they are turned off.
    app = FastAPI(title="Personal Finance", docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=FOLDER / "static"), name="static")
    protect(app)

    @app.get("/")
    def home(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(request, "home.html", {"data": store.info()})

    return app
