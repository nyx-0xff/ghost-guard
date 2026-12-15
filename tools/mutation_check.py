"""Exercise a small, explicit set of defensive invariants with isolated mutants."""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MUTATIONS = (
    ("core", "accept zero line number", "if remaining and line_number < 0:", "if False:"),
    (
        "core",
        "accept incomplete hunk",
        "if is_patch and (remaining or not saw_hunk):",
        "if is_patch and not saw_hunk:",
    ),
    (
        "core",
        "disclose unknown path",
        'else f"[staged-file-{position:04d}]"',
        'else raw.decode("ascii", errors="replace")',
    ),
    ("core", "drop AWS access key prefix", "AKIA|ASIA|gh[pousr]_", "ASIA|gh[pousr]_"),
    ("git", "accept extra batch data", "if response.read(1):", "if False:"),
    (
        "git",
        "accept mixed Git object ID lengths",
        "if not path or len(old) != len(new):",
        "if not path:",
    ),
    (
        "hooks",
        "remove launcher after failed reinspection",
        "except (OSError, OperationalError):\n            owned = False",
        "except (OSError, OperationalError):\n            owned = True",
    ),
    (
        "hooks",
        "claim a vanished concurrent launcher",
        'if state == "absent":\n                    raise',
        'if state == "absent":\n                    return "installed"',
    ),
    (
        "config",
        "trust a replaced configuration file",
        "if not os.path.samestat(info, os.fstat(handle.fileno())):",
        "if False:",
    ),
)
TARGETS = [
    "tests/test_core.py",
    "tests/test_properties.py",
    "tests/test_git.py::test_rename_metadata_requires_both_paths_and_matching_oid_lengths",
    "tests/test_hooks.py::test_uninspectable_quarantined_hook_is_restored",
    "tests/test_hooks.py::test_install_cannot_claim_a_concurrent_launcher_that_disappeared",
    "tests/test_config.py::test_config_replacement_is_rejected_before_read",
]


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
        survived = []
        for module, label, old, new in MUTATIONS:
            target = sandbox / "src/ghost_guard" / f"{module}.py"
            original = target.read_text(encoding="utf-8")
            if original.count(old) != 1:
                raise SystemExit(f"Mutation target changed: {label}")
            target.write_text(original.replace(old, new), encoding="utf-8")
            result = test(sandbox)
            target.write_text(original, encoding="utf-8")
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
