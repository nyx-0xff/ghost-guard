"""Public command contracts retained from the v1.0.0 baseline."""

import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "ghost_guard.py"


def run(root, *args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=root, capture_output=True)


def git(root, *args):
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def test_empty_and_outside_repo(tmp_path):
    assert run(tmp_path, "scan").returncode == 2
    git(tmp_path, "init", "-q")
    for cmd in ("scan", "review", "commit"):
        assert run(tmp_path, cmd).returncode == 0


def test_index_only_and_inline_suppression(tmp_path):
    git(tmp_path, "init", "-q")
    path = tmp_path / "config.txt"
    synthetic = "ghp_" + "Q" * 36
    path.write_text(synthetic + "\n", encoding="utf-8")
    git(tmp_path, "add", "--", path.name)
    path.write_text("clean\n", encoding="utf-8")
    assert run(tmp_path, "scan").returncode == 1
    path.write_text(synthetic + " # ghost-guard:ignore\n", encoding="utf-8")
    git(tmp_path, "add", "--", path.name)
    assert run(tmp_path, "scan").returncode == 0


def test_hook_roundtrip(tmp_path):
    git(tmp_path, "init", "-q")
    assert run(tmp_path, "install").returncode == 0
    assert (tmp_path / ".git/hooks/pre-commit").is_file()
    assert run(tmp_path, "uninstall").returncode == 0
    assert not (tmp_path / ".git/hooks/pre-commit").exists()
