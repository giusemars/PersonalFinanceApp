"""Startup: the only place that connects storage to the rest of the app."""

import argparse
import contextlib
import socket
import sys
import webbrowser

import uvicorn

from app.config import load_config
from app.security import HOST
from app.web import create_app
from core.ports import DataStoreError
from storage.sqlite_store import SqliteDataStore


class Server(uvicorn.Server):
    """Opens the browser once the app is ready to answer."""

    def __init__(self, config: uvicorn.Config, open_browser: bool) -> None:
        super().__init__(config)
        self._open_browser = open_browser

    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        await super().startup(sockets)
        if self.started:
            url = f"http://{self.config.host}:{self.config.port}"
            print(f"Personal Finance is running at {url} (press Ctrl+C to stop)", flush=True)
            if self._open_browser:
                webbrowser.open(url)


def run() -> None:
    parser = argparse.ArgumentParser(prog="finance", description="Start Personal Finance.")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    arguments = parser.parse_args()
    try:
        config = load_config()
        store = SqliteDataStore(config.data_folder)
    except (ValueError, DataStoreError) as error:
        sys.exit(str(error))

    server_config = uvicorn.Config(
        create_app(store), host=HOST, port=config.port, log_level="warning"
    )
    # Uvicorn repeats Ctrl+C after it has shut down cleanly.
    with contextlib.suppress(KeyboardInterrupt):
        Server(server_config, open_browser=not arguments.no_browser).run()
