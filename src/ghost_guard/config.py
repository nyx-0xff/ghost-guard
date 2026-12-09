"""Validated, bounded local settings. Only a CLI invocation can authorize network use."""

from __future__ import annotations

import json
import math
import os
import stat
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile

from .exceptions import OperationalError

NAME = ".ghostguard.json"
FORMATS = ("terminal", "json", "markdown", "sarif")
DEFAULT_MODEL = "gemini-3.5-flash-lite"
SUPPORTED_MODELS = (DEFAULT_MODEL, "gemini-3.8-flash", "gemini-4-hydrogen", "gemini-2.5-flash")
LIMIT = 8192
_publish = os.rename if os.name == "nt" else os.link


@dataclass(frozen=True)
class Settings:
    version: int = 1
    entropy: float = 4.3
    format: str = "terminal"
    model: str = DEFAULT_MODEL
    timeout: float = 30.0


def number(value: object, field: str, low: float, high: float) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not low <= value <= high
        or not math.isfinite(value)
    ):
        raise OperationalError(f"{field} must be a number between {low:g} and {high:g}.")
    return float(value)


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise OperationalError("Duplicate configuration field.")
    return result


def _read(path: Path) -> bytes | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise OperationalError("Configuration must be a local regular file.")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags | getattr(os, "O_BINARY", 0)), "rb") as handle:
        if not os.path.samestat(info, os.fstat(handle.fileno())):
            raise OperationalError("Configuration changed during open.")
        return handle.read(LIMIT + 1)


def load(root: Path) -> Settings:
    try:
        raw = _read(root / NAME)
        if raw is None:
            return Settings()
        if len(raw) > LIMIT:
            raise OperationalError("Configuration exceeds 8192 bytes.")
        values = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    except (UnicodeError, ValueError, RecursionError, OSError):
        raise OperationalError("Cannot read a valid UTF-8 JSON configuration.") from None
    defaults = Settings()
    if not isinstance(values, dict) or values.keys() - asdict(defaults).keys():
        raise OperationalError("Configuration must be an object with documented fields.")
    if type(values.get("version")) is not int or values["version"] != 1:
        raise OperationalError("Expected configuration version 1.")
    fmt = values.get("format", defaults.format)
    model = values.get("model", defaults.model)
    if fmt not in FORMATS:
        raise OperationalError("Unknown reporting format.")
    if model not in SUPPORTED_MODELS:
        raise OperationalError("Unsupported Gemini model.")
    return Settings(
        entropy=number(values.get("entropy", defaults.entropy), "entropy", 0, 8),
        format=fmt,
        model=model,
        timeout=number(values.get("timeout", defaults.timeout), "timeout", 1, 120),
    )


def init(root: Path) -> None:
    """Publish a complete default configuration without replacing an existing file."""
    temp: Path | None = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=root, delete=False) as handle:
            temp = Path(handle.name)
            json.dump(asdict(Settings()), handle, indent=2)
            handle.write("\n")
        _publish(temp, root / NAME)
    except FileExistsError:
        raise OperationalError("Configuration already exists.") from None
    except OSError:
        raise OperationalError(
            "Cannot create configuration atomically in this repository."
        ) from None
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
