"""Exercise a small, explicit set of defensive invariants with isolated mutants."""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MUTATIONS = (
    ("accept zero line number", "if remaining and line_number < 0:", "if False:"),
    (
        "accept incomplete hunk",
        "if is_patch and (remaining or not saw_hunk):",
        "if is_patch and not saw_hunk:",
    ),
    (
        "disclose unknown path",
        'else f"[staged-file-{position:04d}]"',
        'else raw.decode("ascii", errors="replace")',
    ),
)
TARGETS = ["tests/test_core.py", "tests/test_properties.py"]


def test(root: Path) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-B", "-m", "pytest", "-q", *TARGETS],
        cwd=root,
        capture_output=True,
        timeout=60,
    )


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ghost-guard-mutation-") as temporary:
        sandbox = Path(temporary)
        shutil.copytree(
            ROOT / "src",
            sandbox / "src",
            ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"),
        )
        shutil.copytree(
            ROOT / "tests", sandbox / "tests", ignore=shutil.ignore_patterns("__pycache__")
        )
        shutil.copyfile(ROOT / "pyproject.toml", sandbox / "pyproject.toml")
        if test(sandbox).returncode != 0:
            raise SystemExit("The unmodified test selection failed.")
        target = sandbox / "src/ghost_guard/core.py"
        original = target.read_text(encoding="utf-8")
        survived = []
        for label, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit(f"Mutation target changed: {label}")
            target.write_text(original.replace(old, new), encoding="utf-8")
            result = test(sandbox)
            if result.returncode not in (0, 1):
                raise SystemExit(f"Mutation run failed operationally: {label}")
            if result.returncode == 0:
                survived.append(label)
            print(f"{label}: {'survived' if result.returncode == 0 else 'killed'}")
        print(f"{len(MUTATIONS) - len(survived)}/{len(MUTATIONS)} selected mutants killed.")
        if survived:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
