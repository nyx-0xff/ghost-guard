"""Manage one local pre-commit launcher without replacing existing hooks."""

from __future__ import annotations

import os
import shlex
import stat
import sys
import tempfile
from pathlib import Path
from time import sleep

from .exceptions import OperationalError
from .git import run_git

_WINDOWS = os.name == "nt"


def _publish(source: Path, target: Path) -> None:
    """Publish on the same filesystem, failing if any target already exists."""
    if os.name == "nt":
        os.rename(source, target)
    else:
        os.link(source, target, follow_symlinks=False)


def _git_path(root: Path, *args: str) -> Path:
    data = run_git(root, ["rev-parse", "--path-format=absolute", *args])
    path = Path(os.fsdecode(data.removesuffix(b"\n")))
    if not path.is_absolute() or ".." in path.parts:
        raise OperationalError("Git returned an unsafe hook location.")
    return path


def _directory(root: Path) -> Path:
    _check_directory_entry(root / ".git")
    directory = _git_path(root, "--git-path", "hooks")
    common = _git_path(root, "--git-common-dir")
    if directory == common / "hooks":
        base = common
    elif directory.is_relative_to(root) and not directory.is_relative_to(common):
        base = root
    else:
        raise OperationalError("Use pre-commit for a shared or external hooksPath.")
    current = base
    _check_directory_entry(base)
    for component in directory.relative_to(base).parts:
        current = current / component
        if not _check_directory_entry(current):
            break
    return directory


def _check_directory_entry(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise OperationalError("Hook directory contains a symlink or reparse point.")
    return True


def _launcher() -> bytes:
    interpreter = Path(sys.executable).as_posix()
    if getattr(sys, "frozen", False):
        native = "PYINSTALLER_RESET_ENVIRONMENT=1 exec " + shlex.join([interpreter, "scan"])
        return os.fsencode("#!/bin/sh\n# Ghost Guard managed hook v2\n" + native + "\n")
    package_dir = Path(__file__).resolve().parent
    shim = package_dir.parent.parent / "ghost_guard.py"
    command = [interpreter, "-I"]
    if package_dir.parent.name == "src" and shim.is_file():
        command.append(shim.as_posix())
    else:
        command.extend(["-m", "ghost_guard"])
    command.append("scan")
    return os.fsencode(
        "#!/bin/sh\n# Ghost Guard managed hook v2\nexec " + shlex.join(command) + "\n"
    )


def _inspect(path: Path, expected: bytes) -> str:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return "absent"
    if (
        not stat.S_ISREG(info.st_mode)
        or getattr(info, "st_file_attributes", 0) & 0x400
        or info.st_size != len(expected)
    ):
        return "foreign"
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags | getattr(os, "O_BINARY", 0)), "rb") as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise OperationalError("Hook changed during inspection. Retry after edits finish.")
        if stream.read(len(expected) + 1) != expected:
            return "foreign"
    return "installed" if os.access(path, os.X_OK) else "inactive"


def _state(path: Path, expected: bytes) -> str:
    # The Windows CRT can report EACCES without a winerror during a rename.
    # Revalidate type, identity and contents on every attempt.
    if _WINDOWS:
        for delay in (0.01, 0.02, 0.04):
            try:
                return _inspect(path, expected)
            except PermissionError:
                sleep(delay)
    return _inspect(path, expected)


def status(root: Path) -> str:
    """Describe ownership and executability of the active pre-commit hook."""
    try:
        return _state(_directory(root) / "pre-commit", _launcher())
    except OSError:
        raise OperationalError("Cannot inspect the hook directory.") from None


def install(root: Path) -> str:
    """Publish a complete executable hook atomically without replacing another hook."""
    try:
        directory = _directory(root)
        path = directory / "pre-commit"
        expected = _launcher()
        state = _state(path, expected)
        if state == "installed":
            return state
        if state != "absent":
            raise OperationalError("Existing hook preserved. Use the pre-commit integration.")
        directory.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(dir=directory, prefix=".ghost-guard-")
        temp = Path(name)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(expected)
                stream.flush()
                os.fsync(stream.fileno())
            temp.chmod(0o755)
            try:
                _publish(temp, path)
            except OSError as exc:
                # Windows can return access denied or a sharing violation while
                # another process publishes or inspects the active launcher.
                windows_busy = getattr(exc, "winerror", None) in (5, 32, 33)
                if not isinstance(exc, FileExistsError) and not windows_busy:
                    raise
                state = _state(path, expected)
                if state == "absent":
                    raise
                if state != "installed":
                    raise OperationalError("Another hook appeared during installation.") from None
        finally:
            temp.unlink(missing_ok=True)
    except OSError:
        raise OperationalError(
            "Hook installation failed. Check write permissions and filesystem support."
        ) from None
    return "installed"


def uninstall(root: Path) -> str:
    """Remove only an exact launcher installed by this copy of Ghost Guard."""
    try:
        path = _directory(root) / "pre-commit"
        expected = _launcher()
        state = _state(path, expected)
        if state == "foreign":
            raise OperationalError("Unrecognized or modified hook preserved.")
        if state != "absent":
            _remove_owned(path, expected)
    except OSError:
        raise OperationalError("Cannot remove the managed hook.") from None
    return "absent"


def _remove_owned(path: Path, expected: bytes) -> None:
    # Move into an exclusive directory before validating the actual removal target.
    # A non-cooperating writer may have replaced the entry since the first check.
    recovery = Path(tempfile.mkdtemp(prefix=".ghost-guard-recovery-", dir=path.parent))
    saved = recovery / "pre-commit"
    retained = False
    try:
        try:
            path.rename(saved)
        except FileNotFoundError:
            return
        retained = True
        try:
            owned = _state(saved, expected) in ("installed", "inactive")
        except (OSError, OperationalError):
            owned = False
        if not owned:
            try:
                _publish(saved, path)
            except OSError:
                raise OperationalError(
                    "Concurrent hook edit preserved under .ghost-guard-recovery-*/pre-commit. "
                    "Reconcile the files manually."
                ) from None
            saved.unlink(missing_ok=True)
            retained = False
            raise OperationalError("Concurrent hook edit restored. Uninstallation stopped.")
        try:
            saved.unlink()
        except OSError:
            raise OperationalError(
                "Removal interrupted. Inspect .ghost-guard-recovery-*/pre-commit."
            ) from None
        retained = False
    finally:
        if not retained:
            recovery.rmdir()
