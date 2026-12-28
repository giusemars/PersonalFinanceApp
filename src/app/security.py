"""Protect the app from other websites open in the same browser (NFR-006, NFR-007)."""

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.responses import PlainTextResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

HOST = "127.0.0.1"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
HEADERS = {
    # The browser may only load from, and send to, this app. ECharts needs inline styles.
    "Content-Security-Policy": (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
    "Cross-Origin-Resource-Policy": "same-origin",
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
}

PDF_POLICY = "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'self'"


def protect(app: FastAPI) -> None:
    @app.middleware("http")
    async def check_origin(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response: Response
        if request.method not in SAFE_METHODS and not _is_same_origin(request):
            response = PlainTextResponse("Request from another website refused.", 403)
        else:
            response = await call_next(request)
        response.headers.update(HEADERS)
        if response.headers.get("Content-Type") == "application/pdf":
            # The app shows paychecks inside its own pages.
            response.headers["Content-Security-Policy"] = PDF_POLICY
        return response

    # Refuses other host names, so a website cannot reach the app by pointing its domain here.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[HOST, "localhost"], www_redirect=False)


def _is_same_origin(request: Request) -> bool:
    expected = f"{request.url.scheme}://{request.headers.get('host')}"
    return request.headers.get("origin") == expected
