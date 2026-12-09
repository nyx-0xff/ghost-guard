"""Library search and hook contracts used by standalone Ghost Guard."""

import sys

import pytest

from ghost_guard import git, hooks
from ghost_guard.exceptions import OperationalError


def test_frozen_launcher_quotes_the_native_executable(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", "/safe directory/ghost-guard")
    text = hooks._launcher().decode()
    assert "PYINSTALLER_RESET_ENVIRONMENT=1 exec '/safe directory/ghost-guard' scan\n" in text


def test_frozen_commit_restores_system_library_search(monkeypatch):
    monkeypatch.setenv("LD_LIBRARY_PATH", "/internal")
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "/system")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Synthetic Fixture")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    env = git._commit_environment()
    assert env is not None and env["LD_LIBRARY_PATH"] == "/system"
    assert "LD_LIBRARY_PATH_ORIG" not in env
    assert env["GIT_AUTHOR_NAME"] == "Synthetic Fixture"
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG")
    assert "LD_LIBRARY_PATH" not in git._commit_environment()
    monkeypatch.setattr(sys, "frozen", False)
    assert git._commit_environment() is None


def test_snapshot_worker_failures_propagate_without_a_traceback(tmp_path, monkeypatch):
    monkeypatch.setattr(git, "staged_changes", lambda root: [])

    def broken_policy(root):
        raise RuntimeError("synthetic sensitive detail")

    monkeypatch.setattr(git, "ignore_id", broken_policy)
    with pytest.raises(OperationalError, match="staged ignore policy") as raised:
        git.staged_snapshot(tmp_path)
    assert "synthetic sensitive detail" not in str(raised.value)
