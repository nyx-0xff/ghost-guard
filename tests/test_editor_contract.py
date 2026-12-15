"""Keep the two independent report path boundaries synchronized."""

import re
from pathlib import Path

from ghost_guard import core


def test_editor_and_cli_share_the_public_path_vocabulary():
    root = Path(__file__).resolve().parents[1]
    report = (root / "editors/vscode/src/report.ts").read_text(encoding="utf-8")
    vocabulary = report.split("const publicPaths = new Set([", 1)[1].split("]);", 1)[0]
    assert {value.encode("ascii") for value in re.findall(r'"([^"]+)"', vocabulary)} == (
        core._PUBLIC_PATHS
    )
