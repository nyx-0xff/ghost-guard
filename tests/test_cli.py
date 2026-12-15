"""Exercise public CLI contracts against real, isolated indexes."""

import io
import json
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

from ghost_guard import cli, config, providers
from ghost_guard.exceptions import OperationalError

SCHEMA = json.loads(
    (Path(__file__).resolve().parents[1] / "docs/schema/report-v1.json").read_text()
)


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, check=True).stdout


@pytest.fixture
def repo(tmp_path, monkeypatch):
    git(tmp_path, "init", "-q")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def stage(repo, content):
    (repo / "file.txt").write_bytes(content)
    git(repo, "add", "--", "file.txt")


def test_report_sink_failure_is_operational(repo, monkeypatch):
    class ClosedReader(io.StringIO):
        def write(self, text):
            raise BrokenPipeError("synthetic private reader")

    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", ClosedReader())
        assert cli.main(["scan", "--format", "json"]) == 2


def test_ascii_terminal_can_show_unicode_diagnostic(repo, monkeypatch):
    def unavailable(_root):
        raise OperationalError("Análise indisponível.")

    terminal = io.TextIOWrapper(io.BytesIO(), encoding="ascii", write_through=True)
    monkeypatch.setattr(config, "load", unavailable)
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", terminal)
        assert cli.main(["scan"]) == 2
    text = terminal.buffer.getvalue().decode("ascii")
    assert "An\\xe1lise indispon\\xedvel." in text


def command(capsys, *args, code=0):
    assert cli.main(["--format", "json", *args]) == code
    captured = capsys.readouterr()
    assert captured.err == ""
    result = json.loads(captured.out)
    jsonschema.validate(result, SCHEMA)
    assert result["exit_code"] == code
    return result


def test_cli_config_doctor_init(repo, capsys):
    assert command(capsys, "doctor")["state"] == "clean"
    command(capsys, "init")
    command(capsys, "init", code=2)
    assert command(capsys, "config")["config"]["entropy"] == 4.3
    stage(repo, b"binary\0data")
    report = command(capsys, "doctor", code=2)
    assert report["state"] == "incomplete" and report["skipped"][0]["incomplete"]


def test_private_values_and_fragments_absent_all_formats(repo, capsys):
    body = "ghp_" + "Qrm7" * 9
    stage(repo, ("safe\n" + body + "\n").encode())
    for fmt in config.FORMATS:
        assert cli.main(["scan", "--format", fmt, "--verbose"]) == 1
        output = capsys.readouterr().out
        assert body not in output and "Qrm7" not in output
        assert "github_token" in output and "file.txt" in output
        if fmt == "sarif":
            doc = json.loads(output)
            run = doc["runs"][0]
            assert run["invocations"][0]["executionSuccessful"]
            assert run["results"][0]["locations"][0]["physicalLocation"]["region"]["startLine"] == 2
    assert command(capsys, "review", "--allow-network", code=1)["state"] == "blocked"
    assert command(capsys, "commit", "--yes", code=1)["state"] == "blocked"


def test_offline_assistance_never_invokes_provider_and_requires_yes(repo, capsys, monkeypatch):
    def forbidden(*args):
        pytest.fail("default command attempted to contact an external provider")

    monkeypatch.setattr(providers, "advise", forbidden)
    stage(repo, b"clean\n")
    assert command(capsys, "review")["messages"]
    assert command(capsys, "commit")["messages"] == ["chore: update 1 staged file"]
    assert git(repo, "for-each-ref") == b""
    assert command(capsys, "commit", "--yes")["messages"][-1] == "Commit created."
    assert git(repo, "log", "-1", "--format=%s").strip() == b"chore: update 1 staged file"
    assert command(capsys, "commit")["messages"] == ["Nothing staged."]


def test_provider_selection_and_decision(repo, capsys, monkeypatch):
    calls = []

    def advisory(*args):
        calls.append(args)
        return "Review all staged files manually."

    monkeypatch.setattr(providers, "advise", advisory)
    stage(repo, b"ghp_" + b"Z" * 36)
    result = command(capsys, "review", "--allow-network", "--force", "--timeout", "4", code=1)
    assert result["state"] == "blocked"
    assert calls == [("review", {"github_token": 1}, 1, config.DEFAULT_MODEL, 4, ("other",))]
    stage(repo, b"binary\0incomplete")
    assert command(capsys, "review", "--allow-network", "--force", code=2)["state"] == "incomplete"
    assert len(calls) == 1


def test_concurrent_index_mutation_aborts_requested_commit(repo, capsys, monkeypatch):
    stage(repo, b"clean\n")

    def change_index(*args):
        stage(repo, b"changed during approval\n")
        return "chore: update staged files"

    monkeypatch.setattr(providers, "advise", change_index)
    assert command(capsys, "commit", "-y", "--allow-network", code=2)["state"] == "error"
    assert git(repo, "for-each-ref") == b""


def test_native_hook_and_refusal(repo, capsys):
    command(capsys, "install")
    assert command(capsys, "status")["messages"] == ["Native hook: installed"]
    command(capsys, "uninstall")
    hook = repo / ".git/hooks/pre-commit"
    hook.write_bytes(b"#!/bin/sh\nexit 9\n")
    hook.chmod(0o755)
    stage(repo, b"clean\n")
    command(capsys, "commit", "-y", code=2)
    assert git(repo, "for-each-ref") == b""


def test_quiet_verbose_and_config_precedence(repo, capsys):
    stage(repo, b"ghp_" + b"W" * 36)
    assert cli.main(["--quiet", "scan"]) == 1
    assert capsys.readouterr().out == ""
    path = repo / config.NAME
    path.write_text('{"version":1,"format":"json"}')
    assert cli.main(["scan"]) == 1
    assert json.loads(capsys.readouterr().out)["exit_code"] == 1
    assert cli.main(["scan", "--format", "markdown"]) == 1
    assert capsys.readouterr().out.startswith("## Ghost Guard")
    path.write_text('{"version":1,"format":"sarif"}')
    assert cli.main(["config"]) == 0
    assert "Ghost Guard" in capsys.readouterr().out
    assert cli.main(["config", "--format", "sarif"]) == 2
    assert not json.loads(capsys.readouterr().out)["runs"][0]["invocations"][0][
        "executionSuccessful"
    ]


def test_operational_failure_and_invalid_arguments(repo, capsys, monkeypatch):
    def fail(*args):
        raise OSError("synthetic-private-data")

    monkeypatch.setattr(cli.git, "repo_root", fail)
    assert command(capsys, "scan", code=2)["messages"] == [
        "Local input or output operation failed."
    ]
    assert cli.main(["scan", "--bad-synthetic-private-data"]) == 2
    assert "synthetic-private-data" not in capsys.readouterr().out


def test_bad_index_cannot_be_clean(repo, capsys):
    (repo / ".git/index").write_bytes(b"synthetic invalid index")
    assert command(capsys, "scan", code=2)["state"] == "error"


@pytest.mark.parametrize("args", [("review", "--allow"), ("commit", "--y")])
def test_sensitive_flags_require_exact_spelling(repo, capsys, args):
    stage(repo, b"clean\n")
    assert command(capsys, *args, code=2)["command"] == "cli"
    assert git(repo, "for-each-ref") == b""


def test_unavailable_provider_keeps_local_findings(repo, capsys, monkeypatch):
    def unavailable(*args):
        raise OperationalError("Gemini connection unavailable.")

    monkeypatch.setattr(providers, "advise", unavailable)
    stage(repo, b"ghp_" + b"K" * 36)
    report = command(capsys, "review", "--force", "--allow-network", code=2)
    assert report["findings"][0]["rule"] == "github_token"
    assert report["scan_state"] == "blocked"
    assert cli.main(["review", "--force", "--allow-network", "--format", "sarif"]) == 2
    run = json.loads(capsys.readouterr().out)["runs"][0]
    assert run["properties"]["scan_state"] == "blocked"
    assert run["invocations"][0]["executionSuccessful"] is False
    assert command(capsys, "scan", code=1)["state"] == "blocked"


def test_module_entry_point(repo, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(Path(cli.__file__).resolve().parents[1]))
    result = subprocess.run(
        [sys.executable, "-m", "ghost_guard", "--version"], cwd=repo, capture_output=True
    )
    assert result.returncode == 0
    assert result.stdout.strip() == f"Ghost Guard {cli.__version__}".encode("ascii")


def test_terminal_reports_config_and_incomplete_path(repo, capsys):
    assert cli.main(["config"]) == 0
    assert '"entropy": 4.3' in capsys.readouterr().out
    stage(repo, b"binary\0fixture")
    assert cli.main(["scan", "--quiet"]) == 2
    assert "Skipped file.txt" in capsys.readouterr().out


def test_provider_cli_flags_override_local_settings(repo, capsys, monkeypatch):
    stage(repo, b"clean\n")
    monkeypatch.setenv("GHOST_GUARD_MODEL", "gemini-4-hydrogen")

    def advise(task, counts, files, model, timeout, categories):
        assert model == "gemini-3.8-flash"
        assert timeout == 5
        return "chore: update 1 staged file"

    monkeypatch.setattr(providers, "advise", advise)
    result = command(
        capsys, "commit", "--allow-network", "--model", "gemini-3.8-flash", "--timeout", "5"
    )
    assert result["messages"] == ["chore: update 1 staged file"]
