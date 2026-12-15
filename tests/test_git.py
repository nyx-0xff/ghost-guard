import os
import subprocess
import sys
from dataclasses import asdict

import pytest

from ghost_guard import core, git
from ghost_guard.exceptions import OperationalError


def run(root, *args, data=None):
    return subprocess.run(
        ["git", *args], cwd=root, input=data, capture_output=True, check=True
    ).stdout


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for name in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    root = tmp_path / "project with spaces"
    root.mkdir()
    run(root, "init", "-q")
    run(root, "config", "user.email", "fixture@example.invalid")
    run(root, "config", "user.name", "Synthetic Fixture")
    run(root, "config", "core.autocrlf", "false")
    return root


def test_initial_partial_unicode_crlf_and_diff_header_lookalike(repo):
    path = repo / "código local.txt"
    token = "ghp_" + "Q" * 36
    path.write_bytes(("prévia\u2028a\r\n++" + token + "\r\nend\n").encode())
    run(repo, "add", ".")
    path.write_bytes(b"working tree only\n")
    nested = repo / "subdir"
    nested.mkdir()
    result = core.scan(git.repo_root(nested))
    assert result.exit_code == 1 and result.lines_scanned == 3
    assert [(f.path, f.line) for f in result.findings] == [("[staged-file-0001]", 2)]
    assert git.staged_changes(repo)[0].path == path.name.encode()
    assert result.categories == ("other",)
    assert token not in repr(asdict(result))
    assert path.read_bytes() == b"working tree only\n"
    run(repo, "commit", "-qm", "fixture")
    path.write_bytes(("prévia\u2028a\r\n++" + token + "\r\nend\n++" + token).encode())
    run(repo, "add", ".")
    result = core.scan(repo)
    assert [item.line for item in result.findings] == [4]
    assert result.lines_scanned == 1


def test_metadata_paths_for_option_like_names_and_controls(repo):
    name = "-[opaque].txt"
    token = b"AKIA" + b"Z" * 16
    (repo / name).write_bytes(token)
    run(repo, "add", "--", name)
    result = core.scan(repo)
    assert result.findings[0].path == "[staged-file-0001]"
    assert token.decode() not in repr(result)


def test_exact_rename_deletion_and_git_worktree(repo, tmp_path):
    (repo / "old").write_bytes(b"ghp_" + b"Q" * 36)
    run(repo, "add", ".")
    run(repo, "commit", "-qm", "fixture")
    other = tmp_path / "other"
    run(repo, "worktree", "add", "--detach", str(other), "HEAD")
    run(other, "mv", "old", "renamed")
    assert git.repo_root(other).samefile(other)
    result = core.scan(other)
    assert (result.exit_code, result.files_changed, result.lines_scanned) == (0, 1, 0)
    run(other, "rm", "-f", "renamed")
    assert core.scan(other).lines_scanned == 0
    assert core.scan(repo).files_changed == 0


def test_exclusions_report_only_staged_configuration(repo):
    token = b"ghp_" + b"S" * 36
    (repo / ".ghostignore").write_bytes(b"# comment\n\nconfig.txt\n")
    for name in ("config.txt", "Cargo.lock"):
        (repo / name).write_bytes(token)
    (repo / "source").write_bytes(token + b" # ghost-guard:ignore\n")
    run(repo, "add", ".")
    (repo / ".ghostignore").write_bytes(b"source\n")
    result = core.scan(repo)
    assert result.state == "clean"
    assert {(s.path, s.reason, s.incomplete) for s in result.skipped} == {
        ("Cargo.lock", "path exclusion", False),
        ("config.txt", "path exclusion", False),
        ("[staged-file-0004]", "inline exclusion", False),
    }


@pytest.mark.parametrize("value", [b"\xff", b"\0", b"a" * 65537])
def test_invalid_ignore_fails_closed(repo, value):
    (repo / ".ghostignore").write_bytes(value)
    run(repo, "add", ".")
    with pytest.raises(OperationalError, match=".ghostignore"):
        core.scan(repo)


def test_symlink_object_ignore_policy_and_untrusted_attributes(repo):
    oid = run(repo, "hash-object", "-w", "--stdin", data=b"never-read").strip().decode()
    run(repo, "update-index", "--add", "--cacheinfo", f"120000,{oid},.ghostignore")
    with pytest.raises(OperationalError, match="regular"):
        core.scan(repo)
    run(repo, "update-index", "--force-remove", ".ghostignore")
    (repo / "x").write_text("old\n", encoding="utf-8")
    (repo / ".gitattributes").write_bytes(b"x -diff\n")
    run(repo, "add", ".")
    run(repo, "commit", "-qm", "fixture")
    (repo / "x").write_bytes(b"ghp_" + b"X" * 36)
    run(repo, "add", "x")
    assert core.scan(repo).exit_code == 1


def test_unsupported_type_and_binary(repo):
    (repo / "bin").write_bytes(b"data\0")
    run(repo, "commit", "--allow-empty", "-qm", "fixture")
    oid = run(repo, "rev-parse", "HEAD").strip().decode()
    run(repo, "update-index", "--add", "--cacheinfo", f"160000,{oid},nested")
    run(repo, "add", "bin")
    result = core.scan(repo)
    assert result.state == "incomplete" and result.exit_code == 2
    assert {s.path for s in result.skipped if s.incomplete} == {
        "[staged-file-0001]",
        "[staged-file-0002]",
    }


def test_unresolved_lockfile_is_incomplete_even_with_policy_exclusion(repo):
    oid = run(repo, "hash-object", "-w", "--stdin", data=b"synthetic").strip()
    stages = b"".join(b"100644 " + oid + stage + b"\tCargo.lock\n" for stage in (b" 2", b" 3"))
    run(repo, "update-index", "--index-info", data=stages)
    result = core.scan(repo)
    assert result.exit_code == 2
    assert any(item.reason == "unresolved index entry" for item in result.skipped)


def test_alternate_and_damaged_index(repo, monkeypatch):
    (repo / "staged").write_bytes(b"ghp_" + b"X" * 36)
    alternate = repo / ".git" / "alternate"
    monkeypatch.setenv("GIT_INDEX_FILE", str(alternate))
    run(repo, "add", "staged")
    assert core.scan(repo).exit_code == 1
    alternate.write_bytes(b"broken test index only")
    with pytest.raises(OperationalError, match="Git operation failed"):
        core.scan(repo)
    monkeypatch.delenv("GIT_INDEX_FILE")
    assert core.scan(repo).exit_code == 0


def test_concurrent_index_change_requires_rescan(repo, monkeypatch):
    (repo / "config.txt").write_bytes(b"clean")
    run(repo, "add", "config.txt")
    read_blob = git.added_blob

    def stage_change(root, oid):
        captured = read_blob(root, oid)
        (root / "config.txt").write_bytes(b"ghp_" + b"S" * 36)
        run(root, "add", "config.txt")
        return captured

    monkeypatch.setattr(git, "added_blob", stage_change)
    with pytest.raises(OperationalError, match="changed during"):
        core.scan(repo)


def test_commit_executes_hooks_and_uses_normal_identity(repo):
    (repo / "x").write_bytes(b"text")
    run(repo, "add", ".")
    hook = repo / ".git" / "hooks" / "pre-commit"
    hook.write_bytes(b"#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    with pytest.raises(OperationalError):
        git.run_git(repo, ["commit", "-m", "fixture"])
    hook.write_bytes(b"#!/bin/sh\nexit 0\n")
    assert git.run_git(repo, ["commit", "-m", "fixture"]) == b""
    assert core.scan(repo).state == "clean"


def test_missing_git_invalid_root_and_output_limit(repo, monkeypatch):
    with pytest.raises(OperationalError, match="limit"):
        git.run_git(repo, ["--version"], limit=1)
    with pytest.raises(OperationalError):
        git.run_git(repo / "does-not-exist", ["--version"])
    monkeypatch.setenv("PATH", "")
    with pytest.raises(OperationalError, match="executable"):
        git.repo_root(repo)


def test_git_request_errors_are_reported_when_child_closes_stdin(repo, monkeypatch):
    monkeypatch.setattr(git, "_executable", lambda: sys.executable)
    monkeypatch.setattr(git, "_READ_FLAGS", [])
    # The child finishes successfully without consuming the request.
    with pytest.raises(OperationalError, match="complete request"):
        git.run_git(repo, ["-I", "-c", "pass"], data=b"x" * (1024 * 1024))


def test_git_timeout_ends_with_operational_error(repo, monkeypatch):
    monkeypatch.setattr(git, "_executable", lambda: sys.executable)
    monkeypatch.setattr(git, "_READ_FLAGS", [])
    with pytest.raises(OperationalError, match="timed out"):
        git.run_git(repo, ["-I", "-c", "import time; time.sleep(60)"], timeout=0.1)


@pytest.mark.parametrize(
    "raw", [b"x\0", b"\0abc", b":000000 100644 " + b"0" * 40 + b" " + b"a" * 40 + b" A\0\0"]
)
def test_malformed_nul_metadata_is_operational(repo, monkeypatch, raw):
    monkeypatch.setattr(git, "run_git", lambda *args, **kwargs: raw)
    with pytest.raises(OperationalError, match="metadata"):
        git.staged_changes(repo)


@pytest.mark.parametrize(
    ("old_length", "paths"),
    [(40, b"\0new\0"), (40, b"old\0"), (64, b"old\0new\0"), (40, b"old\0new")],
)
def test_rename_metadata_requires_both_paths_and_matching_oid_lengths(
    repo, monkeypatch, old_length, paths
):
    raw = b":100644 100644 " + b"a" * old_length + b" " + b"a" * 40 + b" R100\0" + paths
    monkeypatch.setattr(git, "run_git", lambda *args, **kwargs: raw)
    with pytest.raises(OperationalError, match="metadata"):
        git.staged_changes(repo)


def test_git_metadata_contract_errors(repo, monkeypatch):
    with monkeypatch.context() as context:
        context.setattr(git, "run_git", lambda *args, **kwargs: b"relative\n")
        with pytest.raises(OperationalError, match="root"):
            git.repo_root(repo)
        with pytest.raises(OperationalError, match="blob"):
            git.blob_sizes(repo, {"a" * 40})
    (repo / "x").write_bytes(b"")
    run(repo, "add", "x")
    monkeypatch.setattr(git, "MAX_FILES", 0)
    with pytest.raises(OperationalError, match="file count"):
        git.staged_changes(repo)
