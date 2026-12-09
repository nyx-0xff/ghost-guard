"""Isolate synthetic repository fixtures from the developer's Git state and API key."""

import os

import pytest


@pytest.fixture(autouse=True)
def isolate_git(monkeypatch):
    for name in tuple(os.environ):
        if name.startswith("GIT_") or name in ("GEMINI_API_KEY", "GHOST_GUARD_MODEL"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Synthetic Fixture")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Synthetic Fixture")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "fixture@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "fixture@example.invalid")
