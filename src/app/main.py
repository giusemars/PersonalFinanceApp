"""Startup: the only place that connects storage to the rest of the app."""

import argparse
import contextlib
import socket
import sys
import webbrowser
from pathlib import Path

import uvicorn

from app.config import load_config
from app.security import HOST
from app.web import create_app
from core.defaults import default_categories
from core.masking import mask
from core.pdf import PdfError
from core.ports import DataStore, DataStoreError
from storage.mooney import read_statement
from storage.pdf import read_words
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


def add_default_categories(store: DataStore) -> None:
    """Give the user something to start with, unless they have categories already (FR-002)."""
    if not store.categories():
        for category in default_categories():
            store.save_category(category)


def run() -> None:
    parser = argparse.ArgumentParser(prog="finance", description="Start Personal Finance.")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    arguments = parser.parse_args()
    try:
        config = load_config()
        store = SqliteDataStore(config.data_folder)
        add_default_categories(store)
    except (ValueError, DataStoreError) as error:
        sys.exit(str(error))

    server_config = uvicorn.Config(
        create_app(store, read_words, read_statement),
        host=HOST,
        port=config.port,
        log_level="warning",
    )
    # Uvicorn repeats Ctrl+C after it has shut down cleanly.
    with contextlib.suppress(KeyboardInterrupt):
        Server(server_config, open_browser=not arguments.no_browser).run()


def run_mask() -> None:
    """Write the layout of a paycheck PDF to a text file, with personal details hidden."""
    parser = argparse.ArgumentParser(
        prog="finance-mask",
        description="Copy the layout of a paycheck PDF to a text file, hiding names and numbers. "
        "The PDF is not changed, and nothing leaves this PC.",
    )
    parser.add_argument("pdf", type=Path, help="the paycheck")
    parser.add_argument("output", type=Path, help="the text file to create")
    parser.add_argument(
        "--keep", nargs="+", default=[], metavar="WORD", help="harmless words to leave readable"
    )
    arguments = parser.parse_args()
    try:
        words = mask(read_words(arguments.pdf.read_bytes()), arguments.keep)
        with arguments.output.open("x", encoding="utf-8") as file:
            file.write("page\tleft\tright\ttop\tbottom\ttext\n")
            for w in words:
                file.write(f"{w.page}\t{w.left}\t{w.right}\t{w.top}\t{w.bottom}\t{w.text}\n")
    except FileExistsError:
        sys.exit(f"{arguments.output} already exists. Choose another name.")
    except (OSError, PdfError) as error:
        sys.exit(str(error))
    print(f"Wrote {len(words)} words to {arguments.output}")
    print("Read it before you share it: check that no name or other personal detail is left.")
