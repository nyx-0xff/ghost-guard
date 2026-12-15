"""Deterministic, local detection on staged additions."""

import io
import math
import re
import time
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

from . import git
from .exceptions import OperationalError
from .models import RULES, Finding, ScanResult, Skipped

MAX_TOTAL = 16 * 1024 * 1024
MAX_PREFETCH = 4 * 1024 * 1024
MAX_LINE = 64 * 1024
MAX_FINDINGS = 1024
MAX_SECONDS = 30
LOCKFILES = {b"package-lock.json", b"yarn.lock", b"pnpm-lock.yaml", b"poetry.lock", b"Cargo.lock"}
_PUBLIC_PATHS = LOCKFILES | {
    b".env",
    b".env.example",
    b".ghostignore",
    b".ghostguard.json",
    b".gitignore",
    b".github/workflows/ci.yml",
    b"AGENTS.md",
    b"CHANGELOG.md",
    b"Dockerfile",
    b"LICENSE",
    b"Makefile",
    b"README.md",
    b"README.pt-BR.md",
    b"SECURITY.md",
    b"app.py",
    b"config.py",
    b"config.txt",
    b"file.txt",
    b"ghost_guard.py",
    b"main.py",
    b"package.json",
    b"pyproject.toml",
    b"requirements.txt",
    b"setup.py",
    b"src/app.py",
    b"src/main.py",
    b"src/index.ts",
}
PATTERNS = {
    "aws_access_key": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "github_token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36}\b"),
    "github_pat": re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b"),
    "google_api_key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}(?![0-9A-Za-z_-])"),
    "openai_or_stripe_key": re.compile(
        r"\b(?:(?:sk|pk)_(?:live|test|proj)_|sk-(?:proj-|svcacct-)?)[0-9A-Za-z_-]{20,}"
    ),
    "slack_token": re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}"),
    "private_key": re.compile(
        r"-----BEGIN (?:(?:RSA|EC|DSA|OPENSSH|ENCRYPTED) PRIVATE KEY|PGP PRIVATE KEY(?: BLOCK)?|PRIVATE KEY)-----"
    ),
    "jwt": re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
}
_ASSIGN = re.compile(
    r"""(?i)(?:api[_-]?key|secret|token|passwd|password|auth|credential|private[_-]?key)["']?\s*[:=]\s*(["'])([^"'\s]{16,})\1"""
)
_CANDIDATE = re.compile(r"""(["'])([A-Za-z0-9+/=_-]{20,})\1""")
# A signature must contain one of these literals, and both generic rules require a quote.
_DETECTION_MARKER = re.compile(
    r"""AKIA|ASIA|gh[pousr]_|github_pat_|AIza|[sp]k[_-]|xox|-----BEGIN|eyJ|["']"""
)
_PLACEHOLDER = re.compile(
    r"(?:example|placeholder|changeme|your_|seu_|sua_|dummy|sample|test_key)", re.I
)
_HUNK = re.compile(rb"^@@ -\d{1,7}(?:,\d{1,7})? \+(\d{1,7})(?:,(\d{1,7}))? @@")


def shannon_entropy(text: str) -> float:
    """Empirical Shannon entropy of code points in bits per character."""
    counts = Counter(text)
    return math.fsum(-(n / len(text)) * math.log2(n / len(text)) for n in counts.values())


def detect(line: str, threshold: float) -> Iterator[str]:
    """Yield each applicable rule once per line, preferring signatures at overlapping spans."""
    if not _DETECTION_MARKER.search(line):
        return
    occupied: set[tuple[int, int]] = set()
    for rule, pattern in PATTERNS.items():
        matches = [match.span() for match in pattern.finditer(line)]
        if matches:
            occupied.update(matches)
            yield rule
    for rule, regex in (("high_risk_assignment", _ASSIGN), ("high_entropy_string", _CANDIDATE)):
        found = False
        for match in regex.finditer(line):
            value = match[2]
            span = match.span(2)
            if span in occupied or _PLACEHOLDER.match(value):
                continue
            if rule == "high_entropy_string" and (
                not any(c.isdigit() for c in value)
                or not any(c.isalpha() for c in value)
                or re.fullmatch(r"[a-fA-F0-9]{32,64}", value)
            ):
                continue
            if shannon_entropy(value) >= (3.5 if rule == "high_risk_assignment" else threshold):
                occupied.add(span)
                found = True
        if found:
            yield rule


def public_path(raw: bytes, position: int) -> str:
    """Emit an exact public path from a fixed vocabulary or a 1-based local lookup index."""
    return raw.decode("ascii") if raw in _PUBLIC_PATHS else f"[staged-file-{position:04d}]"


def change_category(path: bytes) -> str:
    """Convert untrusted path bytes to one of five public labels."""
    lower = path.lower()
    parts = lower.split(b"/")
    if b"tests" in parts[:-1] or parts[-1].startswith(b"test_"):
        return "tests"
    if parts[0] == b"docs" or lower.endswith((b".md", b".rst")):
        return "docs"
    if parts[0] == b".github" or parts[-1] in {
        b"dockerfile",
        b"makefile",
        b"pyproject.toml",
        b"setup.py",
        b"package.json",
        b"requirements.txt",
        b"cargo.toml",
    }:
        return "build"
    if lower.endswith((b".py", b".js", b".ts", b".go", b".rs", b".c", b".cpp", b".java", b".rb")):
        return "source"
    return "other"


class _CannotScan(Exception):
    """A static, safe reason why a specific path needs manual inspection."""


def _lines(content: bytes, is_patch: bool) -> Iterator[tuple[int, str]]:
    if b"\0" in content:
        raise _CannotScan("binary content")
    line_number = 0
    remaining = 0
    saw_hunk = False
    for raw in io.BytesIO(content):
        if is_patch:
            if match := _HUNK.match(raw):
                if remaining:
                    raise _CannotScan("incomplete diff hunk")
                line_number = int(match[1]) - 1
                remaining = int(match[2] or b"1")
                if remaining and line_number < 0:
                    raise _CannotScan("invalid diff line number")
                saw_hunk = True
                continue
            if raw.startswith(b"@@"):
                raise _CannotScan("invalid diff hunk")
            if not saw_hunk:
                if raw.startswith(b"Binary files "):
                    raise _CannotScan("binary change")
                continue
            if raw[:1] in {b" ", b"+"} and not remaining:
                raise _CannotScan("diff hunk exceeds its line count")
            if raw.startswith(b" "):
                line_number += 1
                remaining -= 1
                continue
            if not raw.startswith(b"+"):
                if raw.startswith(b"-") or raw == b"\\ No newline at end of file\n":
                    continue
                raise _CannotScan("invalid diff hunk content")
            remaining -= 1
            raw = raw[1:]
        line_number += 1
        raw = raw.removesuffix(b"\n").removesuffix(b"\r")
        if len(raw) > MAX_LINE:
            raise _CannotScan("line exceeds size limit")
        try:
            yield line_number, raw.decode("utf-8")
        except UnicodeError:
            raise _CannotScan("unsupported text encoding") from None
    if is_patch and (remaining or not saw_hunk):
        raise _CannotScan("missing or incomplete diff hunk")


def _eligible(change: git.Change) -> bool:
    return (
        change.status != "U"
        and change.mode in {"100644", "100755", "120000"}
        and change.new != change.old
    )


def _oids(change: git.Change) -> tuple[str, ...]:
    if change.old_mode in {"100644", "100755", "120000"}:
        return change.old, change.new
    return (change.new,)


def _excluded(path: bytes, ignored: set[bytes]) -> bool:
    return path in ignored or path.rsplit(b"/", 1)[-1] in LOCKFILES


def scan(root: Path, entropy: float = 4.3) -> ScanResult:
    """Inspect added lines in a captured index snapshot. Partial scans take precedence over findings."""
    if isinstance(entropy, bool) or not isinstance(entropy, (float, int)) or not 0 <= entropy <= 8:
        raise OperationalError("Entropy must be a finite number between 0 and 8.")
    start = time.monotonic()
    changes, policy_id = git.staged_snapshot(root)
    ignored = git.ignore_paths(root, policy_id)
    sizes = git.blob_sizes(root, {oid for c in changes if _eligible(c) for oid in _oids(c)})
    additions = {
        c.new: sizes[c.new]
        for c in changes
        if _eligible(c)
        and len(_oids(c)) == 1
        and not _excluded(c.path, ignored)
        and sizes[c.new] <= git.MAX_BLOB
    }
    prefetched = (
        git.added_blobs(root, additions)
        if len(additions) > 1 and sum(additions.values()) <= min(MAX_PREFETCH, MAX_TOTAL)
        else {}
    )
    findings: list[Finding] = []
    skipped: list[Skipped] = []
    scanned = used = 0
    for position, change in enumerate(changes, 1):
        path = public_path(change.path, position)
        if change.status == "D" or (change.status != "U" and change.new == change.old):
            continue
        if change.status == "U":
            skipped.append(Skipped(path, "unresolved index entry", True))
            continue
        if _excluded(change.path, ignored):
            skipped.append(Skipped(path, "path exclusion", False))
            continue
        if not _eligible(change):
            skipped.append(Skipped(path, "unsupported entry type", True))
            continue
        ids = _oids(change)
        cost = sum(sizes[oid] for oid in ids)
        if any(sizes[oid] > git.MAX_BLOB for oid in ids) or used + cost > MAX_TOTAL:
            skipped.append(Skipped(path, "blob or aggregate size limit", True))
            continue
        if time.monotonic() - start > MAX_SECONDS or len(findings) >= MAX_FINDINGS:
            skipped.append(Skipped(path, "scan time or finding limit", True))
            continue
        used += cost
        patch = len(ids) == 2
        if patch:
            content = git.modified_patch(root, ids[0], ids[1])
        elif ids[0] in prefetched:
            content = prefetched[ids[0]]
        else:
            content = git.added_blob(root, ids[0])
        suppressed = False
        try:
            for number, line in _lines(content, patch):
                if time.monotonic() - start > MAX_SECONDS:
                    raise _CannotScan("scan time limit")
                if "ghost-guard:ignore" in line:
                    suppressed = True
                    continue
                scanned += 1
                for rule in detect(line, entropy):
                    if len(findings) >= MAX_FINDINGS:
                        raise _CannotScan("finding limit")
                    findings.append(Finding(path, number, rule, *RULES[rule]))
        except _CannotScan as exc:
            skipped.append(Skipped(path, str(exc), True))
        if suppressed:
            skipped.append(Skipped(path, "inline exclusion", False))
    if git.staged_snapshot(root) != (changes, policy_id):
        raise OperationalError("The staged index changed during the scan. Run the scan again.")
    elapsed_ms = round((time.monotonic() - start) * 1000, 3)
    categories = tuple(sorted({change_category(change.path) for change in changes}))
    return ScanResult(
        tuple(findings), tuple(skipped), len(changes), scanned, elapsed_ms, categories
    )
