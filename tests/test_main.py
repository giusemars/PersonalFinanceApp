import signal
import socket
import sys
import webbrowser
from pathlib import Path

import pytest

from app import main


def test_ctrl_c_stops_the_app_without_an_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    monkeypatch.setenv("FINANCE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("FINANCE_PORT", str(port))
    monkeypatch.setattr(sys, "argv", ["finance"])
    opened: list[str] = []

    def press_ctrl_c(url: str) -> None:
        opened.append(url)
        signal.raise_signal(signal.SIGINT)

    monkeypatch.setattr(webbrowser, "open", press_ctrl_c)

    main.run()

    assert opened == [f"http://127.0.0.1:{port}"]
