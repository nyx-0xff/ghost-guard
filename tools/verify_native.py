"""Exercise a standalone build in an isolated synthetic Git repository."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def verify(executable: Path, version: str) -> None:
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("Git is required for the native smoke test.")
    with tempfile.TemporaryDirectory(prefix="ghost guard native ") as temporary:
        base = Path(temporary)
        binary = base / executable.name
        shutil.copy2(executable, binary)
        repository = base / "repository with spaces"
        repository.mkdir()
        env = {
            name: value
            for name, value in os.environ.items()
            if not name.startswith(("GIT_", "PYTHON", "GEMINI_", "_PYI_"))
        }
        paths = [str(Path(git).parent)]
        if os.name == "nt":
            paths.append(str(Path(os.environ["SystemRoot"]) / "System32"))
        else:
            paths.extend(["/usr/bin", "/bin"])
        env.update(
            PATH=os.pathsep.join(paths),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_AUTHOR_NAME="Synthetic Fixture",
            GIT_COMMITTER_NAME="Synthetic Fixture",
            GIT_AUTHOR_EMAIL="fixture@example.invalid",
            GIT_COMMITTER_EMAIL="fixture@example.invalid",
        )

        def run(program: Path | str, *args: str, code: int = 0) -> bytes:
            result = subprocess.run(
                [program, *args], cwd=repository, env=env, capture_output=True, timeout=30
            )
            if result.returncode != code:
                raise RuntimeError(
                    f"Native smoke failed for {args[0]}: expected {code}, got {result.returncode}."
                )
            return result.stdout

        assert run(binary, "--version").strip() == f"Ghost Guard {version}".encode("ascii")
        helps = run(binary, "--help")
        for cmd in (
            "scan",
            "init",
            "config",
            "install",
            "uninstall",
            "status",
            "doctor",
            "review",
            "commit",
        ):
            assert cmd.encode("ascii") in helps
        run(git, "init", "-q")
        run(binary, "init")
        run(binary, "config")
        run(binary, "doctor")
        run(binary, "install")
        assert b"installed" in run(binary, "status")
        path = repository / "file.txt"
        synthetic = "ghp_" + "Y" * 36
        path.write_text(synthetic + "\n", encoding="utf-8")
        run(git, "add", "--", "file.txt")
        result = run(binary, "--format", "json", "scan", code=1)
        assert json.loads(result)["findings"][0]["rule"] == "github_token"
        assert synthetic.encode() not in result
        run(git, "hook", "run", "pre-commit", code=1)
        path.write_text("fixture\n", encoding="utf-8")
        run(git, "add", "--", "file.txt")
        run(binary, "review")
        run(binary, "commit", "--yes")
        assert run(git, "log", "-1", "--format=%s").strip()
        run(binary, "uninstall")
        assert b"absent" in run(binary, "status")
    print(
        f"Native Ghost Guard {version}: commands, real Git hook, offline commit and privacy passed"
    )


if __name__ == "__main__":
    verify(Path(sys.argv[1]).resolve(strict=True), sys.argv[2])
