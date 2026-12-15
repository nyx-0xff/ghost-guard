"""Bounded reads from the Git index and immutable objects. No working-file reads."""

import io
import os
import re

# Git plumbing requires a subprocess. Resolve the executable and use an argument vector.
import subprocess  # nosec B404
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

from .exceptions import OperationalError

MAX_FILES = 256
MAX_BLOB = 1024 * 1024
_HEADER = re.compile(
    rb":([0-7]{6}) ([0-7]{6}) ([0-9a-f]{40}|[0-9a-f]{64}) "
    rb"([0-9a-f]{40}|[0-9a-f]{64}) (A|M|D|T|U|R100)"
)
_READ_ENV = (
    "PATH",
    "SystemRoot",
    "WINDIR",
    "TEMP",
    "TMP",
    "TMPDIR",
    "HOME",
    "USERPROFILE",
    "APPDATA",
    "LOCALAPPDATA",
    "PROGRAMDATA",
    "XDG_CONFIG_HOME",
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_COMMON_DIR",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_CONFIG_GLOBAL",
    "GIT_CONFIG_SYSTEM",
    "GIT_CONFIG_NOSYSTEM",
    "GIT_CEILING_DIRECTORIES",
    "GIT_DISCOVERY_ACROSS_FILESYSTEM",
)
_READ_FLAGS = [
    "--no-pager",
    "--no-replace-objects",
    "--literal-pathspecs",
    "-c",
    "core.fsmonitor=false",
    "-c",
    "protocol.allow=never",
    "-c",
    "core.bigFileThreshold=1m",
]
_DIFF_FLAGS = [
    "--no-ext-diff",
    "--no-textconv",
    "--no-color",
    "--no-relative",
    "--ignore-submodules=none",
    f"-O{os.devnull}",
]


def _executable() -> str:
    # Avoid the current-directory executable search used by Windows CreateProcess.
    name = "git.exe" if os.name == "nt" else "git"
    for directory in os.get_exec_path():
        path = Path(directory) / name
        if path.is_absolute() and path.is_file() and os.access(path, os.X_OK):
            return str(path)
    raise OperationalError("Git executable unavailable on PATH.")


def _read_environment() -> dict[str, str]:
    env = {key: os.environ[key] for key in _READ_ENV if key in os.environ}
    env.update(
        GIT_TERMINAL_PROMPT="0",
        GIT_NO_LAZY_FETCH="1",
        GIT_ALLOW_PROTOCOL="",
        GIT_OPTIONAL_LOCKS="0",
        LC_ALL="C",
    )
    return env


def _commit_environment() -> dict[str, str] | None:
    if not getattr(sys, "frozen", False):
        return None
    env = os.environ.copy()
    original = env.pop("LD_LIBRARY_PATH_ORIG", None)
    if original is None:
        env.pop("LD_LIBRARY_PATH", None)
    else:
        env["LD_LIBRARY_PATH"] = original
    return env


def run_git(
    root: Path,
    args: list[str],
    *,
    limit: int = 65536,
    timeout: float = 15.0,
    data: bytes | None = None,
) -> bytes:
    """Run argv directly. Only explicit commits execute user hooks in their normal environment."""
    commit = args[:1] == ["commit"]
    executable = _executable()
    argv = [executable, *([] if commit else _READ_FLAGS), *args]
    try:
        with subprocess.Popen(  # nosec B603
            argv,
            cwd=root,
            env=_commit_environment() if commit else _read_environment(),
            stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
            stdout=subprocess.DEVNULL if commit else subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as process:
            timer = threading.Timer(timeout, process.kill)
            timer.start()
            writer = None
            write_failed = threading.Event() if data is not None else None
            try:
                if data is not None and process.stdin is not None and write_failed is not None:
                    pipe = process.stdin
                    payload = data
                    failed = write_failed

                    def send_ids() -> None:
                        try:
                            with pipe:
                                pipe.write(payload)
                        except OSError:
                            failed.set()

                    writer = threading.Thread(target=send_ids)
                    writer.start()
                result = process.stdout.read(limit + 1) if process.stdout else b""
                if len(result) > limit:
                    raise OperationalError("Git output exceeds the scan limit.")
                if process.wait() != 0:
                    raise OperationalError(
                        "Git operation failed or timed out. Check the repository and index."
                    )
            finally:
                timer.cancel()
                if process.poll() is None:
                    process.kill()
                process.wait()
                if writer is not None:
                    writer.join()
            if write_failed is not None and write_failed.is_set():
                raise OperationalError("Unable to send the complete request to Git.")
            return result
    except OSError:
        raise OperationalError("Unable to execute or read Git.") from None


def repo_root(cwd: Path) -> Path:
    """Resolve a worktree root, retaining legal trailing whitespace in its name."""
    raw = run_git(cwd, ["rev-parse", "--show-toplevel"]).removesuffix(b"\n")
    path = Path(os.fsdecode(raw))
    if not path.is_absolute():
        raise OperationalError("Git returned an invalid worktree root.")
    return path


@dataclass(frozen=True)
class Change:
    path: bytes
    old_mode: str
    mode: str
    old: str
    new: str
    status: str


def staged_changes(root: Path) -> list[Change]:
    """Capture paths and object IDs together, before reading any content."""
    raw = run_git(
        root,
        [
            "diff",
            "--cached",
            "--raw",
            "-z",
            "--no-abbrev",
            "--find-renames=100%",
            *_DIFF_FLAGS,
            "--",
        ],
        limit=512 * 1024,
    )
    fields = iter(raw.split(b"\0"))
    changes: list[Change] = []
    for header in fields:
        if not header:
            if next(fields, None) is None:
                return changes
            break
        match = _HEADER.fullmatch(header)
        if not match:
            break
        old_mode, mode, old, new, status = (field.decode("ascii") for field in match.groups())
        path = next(fields, b"")
        if not path or len(old) != len(new):
            break
        if status == "R100":
            path = next(fields, b"")
            if not path:
                break
        changes.append(Change(path, old_mode, mode, old, new, status))
        if len(changes) > MAX_FILES:
            raise OperationalError("Staged file count exceeds the scan limit.")
    raise OperationalError("Git returned incomplete staged metadata.")


def blob_sizes(root: Path, ids: set[str]) -> dict[str, int]:
    """Preflight object types and sizes with one bounded query."""
    if not ids:
        return {}
    ordered = sorted(ids)
    response = run_git(
        root,
        ["cat-file", "--batch-check=%(objecttype) %(objectsize)"],
        data=("\n".join(ordered) + "\n").encode("ascii"),
    )
    rows = response.splitlines()
    if len(rows) != len(ordered) or any(not re.fullmatch(rb"blob [0-9]{1,20}", r) for r in rows):
        raise OperationalError("Staged blob is missing or invalid.")
    return {oid: int(row[5:]) for oid, row in zip(ordered, rows)}


def ignore_id(root: Path) -> str | None:
    """Identify the policy object before capturing the change set."""
    record = run_git(root, ["ls-files", "--stage", "-z", "--", ".ghostignore"])
    if not record:
        return None
    match = re.fullmatch(rb"100(?:644|755) ([0-9a-f]{40}|[0-9a-f]{64}) 0\t\.ghostignore\0", record)
    if not match:
        raise OperationalError(".ghostignore must be a regular, resolved staged file.")
    return match[1].decode("ascii")


def ignore_paths(root: Path, oid: str | None) -> set[bytes]:
    """Load exact-path exclusions exclusively from the captured policy object."""
    if oid is None:
        return set()
    if blob_sizes(root, {oid})[oid] > 65536:
        raise OperationalError(".ghostignore exceeds the configuration limit.")
    content = run_git(root, ["cat-file", "blob", oid])
    try:
        lines = content.decode("utf-8").split("\n")
    except UnicodeError:
        raise OperationalError(".ghostignore must be UTF-8 text.") from None
    if b"\0" in content:
        raise OperationalError(".ghostignore must be UTF-8 text.")
    return {s.strip().encode() for s in lines if s.strip() and not s.strip().startswith("#")}


def staged_snapshot(root: Path) -> tuple[list[Change], str | None]:
    """Read independent index metadata in parallel. The caller verifies both again."""
    policy: str | None = None
    failure: OperationalError | None = None

    def read_policy() -> None:
        nonlocal policy, failure
        try:
            policy = ignore_id(root)
        except OperationalError as exc:
            failure = exc
        except Exception:
            failure = OperationalError("Unable to read the staged ignore policy.")

    worker = threading.Thread(target=read_policy)
    worker.start()
    try:
        changes = staged_changes(root)
    finally:
        worker.join()
    if failure is not None:
        raise failure
    return changes, policy


def added_blob(root: Path, oid: str) -> bytes:
    return run_git(root, ["cat-file", "blob", oid], limit=MAX_BLOB)


def added_blobs(root: Path, sizes: dict[str, int]) -> dict[str, bytes]:
    """Read a bounded batch of preflighted blobs without exposing Git output."""
    headers = [f"{oid} blob {length}\n".encode("ascii") for oid, length in sizes.items()]
    limit = sum(sizes.values()) + sum(map(len, headers)) + len(headers)
    request = ("\n".join(sizes) + "\n").encode("ascii")
    response = io.BytesIO(run_git(root, ["cat-file", "--batch"], limit=limit, data=request))
    result = {}
    for (oid, length), header in zip(sizes.items(), headers):
        if response.read(len(header)) != header:
            raise OperationalError("Git returned an invalid staged blob header.")
        result[oid] = response.read(length)
        if len(result[oid]) != length or response.read(1) != b"\n":
            raise OperationalError("Git returned an incomplete staged blob.")
    if response.read(1):
        raise OperationalError("Git returned unexpected staged blob data.")
    return result


def modified_patch(root: Path, old: str, new: str) -> bytes:
    # OIDs come from the validated raw metadata. No filename is a revision or pathspec.
    return run_git(
        root,
        [
            "diff",
            *_DIFF_FLAGS,
            "--no-renames",
            "--unified=0",
            "--inter-hunk-context=0",
            "--diff-algorithm=myers",
            "--output-indicator-new=+",
            "--output-indicator-old=-",
            "--output-indicator-context= ",
            old,
            new,
            "--",
        ],
        limit=6 * MAX_BLOB,
    )
