"""The layers stay separate (NFR-001). The rules are in pyproject.toml."""

import subprocess
import sys


def test_layers_follow_the_import_rules() -> None:
    command = "from importlinter.cli import lint_imports_command; lint_imports_command()"
    result = subprocess.run([sys.executable, "-c", command], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
