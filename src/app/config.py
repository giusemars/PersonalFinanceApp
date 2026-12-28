"""Settings, read from environment variables."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PORT = 8765


@dataclass(frozen=True, slots=True)
class Config:
    data_folder: Path
    port: int


def load_config(environment: Mapping[str, str] = os.environ) -> Config:
    folder = environment.get("FINANCE_DATA_DIR")
    port = environment.get("FINANCE_PORT") or str(DEFAULT_PORT)
    if not port.isdecimal() or not 1 <= int(port) <= 65535:
        raise ValueError(f"FINANCE_PORT must be a number from 1 to 65535, not {port!r}")
    return Config(
        data_folder=Path(folder) if folder else Path.home() / "Documents" / "PersonalFinance",
        port=int(port),
    )
