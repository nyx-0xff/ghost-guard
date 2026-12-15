"""Native hook integration with real local Git repositories."""

import os
import stat
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

from ghost_guard import hooks
from ghost_guard.exceptions import OperationalError


def git(root, *args, check=True):
    return subprocess.run(["git", *args], cwd=root, check=check, capture_output=True)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    root = tmp_path / "team's repo"
    root.mkdir()
    git(root, "init", "-q")
    return root


def test_install_race_and_roundtrip(repo):
    assert hooks.status(repo) == "absent"
    with ThreadPoolExecutor(max_workers=3) as executor:
        assert list(executor.map(hooks.install, [repo] * 3)) == ["installed"] * 3
    assert hooks.install(repo) == hooks.status(repo) == "installed"
    assert hooks.uninstall(repo) == hooks.uninstall(repo) == "absent"
    assert hooks.status(repo) == "absent"


def test_windows_publish_access_denied_accepts_only_matching_hook(repo, monkeypatch):
    def concurrent_publish(source, target):
        target.write_bytes(source.read_bytes())
        target.chmod(0o755)
        error = PermissionError("synthetic sharing error")
        error.winerror = 5
        raise error

    monkeypatch.setattr(hooks, "_publish", concurrent_publish)
    assert hooks.install(repo) == hooks.status(repo) == "installed"


def test_windows_inspection_retries_sharing_violation(repo, monkeypatch):
    assert hooks.install(repo) == "installed"
    inspect = hooks._inspect
    attempts = 0

    def initially_locked(path, expected):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise PermissionError(13, "synthetic Windows CRT EACCES")
        return inspect(path, expected)

    monkeypatch.setattr(hooks, "_WINDOWS", True)
    monkeypatch.setattr(hooks, "_inspect", initially_locked)
    assert hooks.status(repo) == "installed"
    assert attempts == 2


def test_persistent_sharing_violation_preserves_hook(repo, monkeypatch):
    hooks.install(repo)
    hook = repo / ".git/hooks/pre-commit"
    original = hook.read_bytes()

    def locked(_path, _expected):
        raise PermissionError("synthetic private lock details")

    monkeypatch.setattr(hooks, "_WINDOWS", True)
    monkeypatch.setattr(hooks, "_inspect", locked)
    with pytest.raises(OperationalError, match="Cannot inspect") as exc:
        hooks.status(repo)
    assert "private" not in str(exc.value)
    assert hook.read_bytes() == original


def test_install_cannot_claim_a_concurrent_launcher_that_disappeared(repo, monkeypatch):
    def vanished(_source, _destination):
        raise FileExistsError

    monkeypatch.setattr(hooks, "_publish", vanished)
    with pytest.raises(OperationalError, match="installation failed"):
        hooks.install(repo)
    assert hooks.status(repo) == "absent"
    assert not list((repo / ".git/hooks").glob(".ghost-guard-*"))


def test_uninspectable_quarantined_hook_is_restored(repo, monkeypatch):
    hooks.install(repo)
    path = repo / ".git/hooks/pre-commit"
    original = path.read_bytes()
    inspect_state = hooks._state

    def busy_after_rename(candidate, expected):
        if candidate.parent.name.startswith(".ghost-guard-recovery-"):
            raise PermissionError("synthetic lock")
        return inspect_state(candidate, expected)

    monkeypatch.setattr(hooks, "_state", busy_after_rename)
    with pytest.raises(OperationalError, match="restored"):
        hooks.uninstall(repo)
    assert path.read_bytes() == original
    assert not list(path.parent.glob(".ghost-guard-*"))


def test_foreign_and_modified_hooks_preserved(repo):
    hook = repo / ".git/hooks/pre-commit"
    for original in (b"#!/bin/sh\necho ghost_guard.py\n", hooks._launcher()[:-2] + b"!\n"):
        hook.write_bytes(original)
        assert hooks.status(repo) == "foreign"
        for action in (hooks.install, hooks.uninstall):
            with pytest.raises(OperationalError):
                action(repo)
            assert hook.read_bytes() == original


def test_custom_hooks_directory_and_worktree(repo, tmp_path):
    git(repo, "config", "core.hooksPath", "project hooks")
    assert hooks.install(repo) == "installed"
    assert (repo / "project hooks/pre-commit").is_file()
    assert hooks.uninstall(repo) == "absent"
    git(repo, "config", "--unset", "core.hooksPath")
    git(
        repo,
        "-c",
        "user.name=T",
        "-c",
        "user.email=t@example.invalid",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "--allow-empty",
        "-qm",
        "initial",
    )
    linked = tmp_path / "linked"
    git(repo, "worktree", "add", "--detach", str(linked))
    assert hooks.install(linked) == "installed"
    assert hooks.status(repo) == "installed"
    assert hooks.uninstall(linked) == "absent"


def test_unsafe_hook_locations(repo, tmp_path):
    for folder in [tmp_path / "shared", repo / ".git/objects"]:
        git(repo, "config", "core.hooksPath", folder.as_posix())
        for action in (hooks.install, hooks.uninstall, hooks.status):
            with pytest.raises(OperationalError):
                action(repo)
        assert not (folder / "pre-commit").exists()


def test_atomic_interrupted_install_cleanup(repo, monkeypatch):
    def denied(*args):
        raise PermissionError("synthetic sensitive system message")

    monkeypatch.setattr(hooks, "_publish", denied)
    with pytest.raises(OperationalError, match="installation failed") as error:
        hooks.install(repo)
    assert "synthetic sensitive" not in str(error.value)
    assert hooks.status(repo) == "absent"
    assert not list((repo / ".git/hooks").glob(".ghost-guard-*"))


def test_concurrent_foreign_install_preserved(repo, monkeypatch):
    def install_first(temp, path):
        path.write_bytes(b"another hook")
        raise FileExistsError

    monkeypatch.setattr(hooks, "_publish", install_first)
    with pytest.raises(OperationalError, match="Another hook"):
        hooks.install(repo)
    assert (repo / ".git/hooks/pre-commit").read_bytes() == b"another hook"


def test_hook_run_in_git(repo):
    hooks.install(repo)
    secret = "ghp_" + "Q" * 36
    (repo / "local").write_text(secret, encoding="utf-8")
    git(repo, "add", "local")
    result = git(repo, "hook", "run", "pre-commit", check=False)
    assert result.returncode == 1
    assert secret.encode() not in result.stdout + result.stderr


def test_git_bad_path_and_access_failures(repo, monkeypatch):
    monkeypatch.setattr(hooks, "run_git", lambda *args: b"../relative\n")
    with pytest.raises(OperationalError, match="unsafe"):
        hooks.status(repo)

    def denied(*args):
        raise PermissionError("private path")

    monkeypatch.setattr(hooks, "_directory", denied)
    for action in (hooks.status, hooks.install, hooks.uninstall):
        with pytest.raises(OperationalError) as error:
            action(repo)
        assert "private path" not in str(error.value)


def test_unstable_file_rejected(repo, monkeypatch):
    hooks.install(repo)
    monkeypatch.setattr(os.path, "samestat", lambda *args: False)
    with pytest.raises(OperationalError, match="changed"):
        hooks.uninstall(repo)
    assert (repo / ".git/hooks/pre-commit").exists()


def test_inactive_hook_state(repo, monkeypatch):
    hooks.install(repo)
    path = repo / ".git/hooks/pre-commit"
    access = os.access
    monkeypatch.setattr(os, "access", lambda p, mode: False if p == path else access(p, mode))
    assert hooks.status(repo) == "inactive"
    assert hooks.uninstall(repo) == "absent"


@pytest.mark.parametrize("relative", [".git/hooks", ".git"])
def test_redirected_directory(repo, monkeypatch, relative):
    directory = repo / relative
    lstat = Path.lstat
    monkeypatch.setattr(
        Path,
        "lstat",
        lambda p: SimpleNamespace(st_mode=stat.S_IFLNK) if p == directory else lstat(p),
    )
    with pytest.raises(OperationalError, match="symlink"):
        hooks.install(repo)


@pytest.mark.parametrize("second_writer", [False, True])
def test_uninstall_racing_replacement(repo, monkeypatch, second_writer):
    hooks.install(repo)
    path = repo / ".git/hooks/pre-commit"
    rename = Path.rename

    def race(source, dest):
        source.write_bytes(b"foreign hook")
        renamed = rename(source, dest)
        if second_writer:
            source.write_bytes(b"another foreign hook")
        return renamed

    monkeypatch.setattr(Path, "rename", race)
    with pytest.raises(OperationalError, match="Concurrent hook edit"):
        hooks.uninstall(repo)
    saved = list(path.parent.glob(".ghost-guard-recovery-*/pre-commit"))
    if second_writer:
        assert path.read_bytes() == b"another foreign hook"
        assert len(saved) == 1 and saved[0].read_bytes() == b"foreign hook"
    else:
        assert path.read_bytes() == b"foreign hook"
        assert saved == []


def test_installed_layout_invocation(monkeypatch, tmp_path):
    monkeypatch.setattr(hooks, "__file__", str(tmp_path / "site-packages/ghost_guard/hooks.py"))
    assert hooks._launcher().endswith(b"-I -m ghost_guard scan\n")


def test_uninstall_is_idempotent_when_another_process_removes_hook(repo, monkeypatch):
    hooks.install(repo)
    path = repo / ".git/hooks/pre-commit"
    rename = Path.rename

    def remove_first(source, dest):
        if source == path:
            path.unlink()
        return rename(source, dest)

    monkeypatch.setattr(Path, "rename", remove_first)
    assert hooks.uninstall(repo) == "absent"
    assert not list(path.parent.glob(".ghost-guard-*"))


def test_interrupted_uninstall_keeps_exact_launcher_for_recovery(repo, monkeypatch):
    hooks.install(repo)
    path = repo / ".git/hooks/pre-commit"
    previous = path.read_bytes()
    unlink = Path.unlink

    def deny_recovery_unlink(file, *args, **kwargs):
        if file.parent.name.startswith(".ghost-guard-recovery-"):
            raise PermissionError("sensitive synthetic path")
        return unlink(file, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", deny_recovery_unlink)
    with pytest.raises(OperationalError, match="Removal interrupted") as error:
        hooks.uninstall(repo)
    assert "synthetic" not in str(error.value)
    assert not path.exists()
    (saved,) = path.parent.glob(".ghost-guard-recovery-*/pre-commit")
    assert saved.read_bytes() == previous
