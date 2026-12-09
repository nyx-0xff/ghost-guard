"""Batch reads preserve ordering, line locations and private errors."""

import subprocess

import pytest

from ghost_guard import core, git
from ghost_guard.exceptions import OperationalError


def test_git_raw_scan_arguments_are_supported(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True)
    process = subprocess.run(
        [
            git._executable(),
            *git._READ_FLAGS,
            "diff",
            "--cached",
            "--raw",
            "-z",
            "--no-abbrev",
            "--find-renames=100%",
            *git._DIFF_FLAGS,
            "--",
        ],
        cwd=tmp_path,
        env=git._read_environment(),
        capture_output=True,
    )
    # The repository and the argument vector are synthetic and carry no credentials.
    assert process.returncode == 0, process.stderr.decode("utf-8", errors="replace")


def test_scan_multiple_added_blobs(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "file.txt").write_bytes(b"ordinary content\nghp_" + b"Q" * 36)
    (tmp_path / "config.txt").write_bytes(b"AKIA" + b"Z" * 16 + b"\n")
    subprocess.run(["git", "add", "--", "."], cwd=tmp_path, check=True)
    scan = core.scan(tmp_path)
    assert scan.exit_code == 1
    assert [(item.path, item.line, item.rule) for item in scan.findings] == [
        ("config.txt", 1, "aws_access_key"),
        ("file.txt", 2, "github_token"),
    ]


@pytest.mark.parametrize("suffix", [b"missing\n", b" blob 1\na", b" blob 1\na\nextra"])
def test_batch_rejects_malformed_git_output(tmp_path, monkeypatch, suffix):
    oid = "b" * 40
    output = oid.encode("ascii") + suffix
    monkeypatch.setattr(git, "run_git", lambda *args, **kwargs: output)
    with pytest.raises(OperationalError, match="staged blob"):
        git.added_blobs(tmp_path, {oid: 1})
