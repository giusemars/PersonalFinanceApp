"""Turns templates into pages."""

import calendar
from pathlib import Path

from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from core.money import format_euro

FOLDER = Path(__file__).parent

templates = Jinja2Templates(directory=FOLDER / "templates")
templates.env.filters["euro"] = format_euro
templates.env.globals["month_names"] = list(calendar.month_name)[1:]


def go_to(path: str) -> RedirectResponse:
    """Show another page after saving, so that reloading does not save again."""
    return RedirectResponse(path, status_code=303)
