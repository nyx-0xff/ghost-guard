"""Render only public result metadata. Emit SARIF 2.1.0 for scan consumers."""

from __future__ import annotations

import html
import json
import re
from dataclasses import asdict
from typing import TypedDict, cast
from urllib.parse import quote

from . import __version__
from .models import ScanResult


class FindingRecord(TypedDict):
    path: str
    line: int
    rule: str
    severity: str
    explanation: str
    remediation: str


class SkipRecord(TypedDict):
    path: str
    reason: str
    incomplete: bool


class _ScanFields(TypedDict, total=False):
    scan_state: str
    categories: list[str]
    config: dict[str, object]


class Document(_ScanFields):
    schema_version: int
    tool_version: str
    command: str
    state: str
    exit_code: int
    elapsed_ms: float
    findings: list[FindingRecord]
    skipped: list[SkipRecord]
    files_changed: int
    lines_scanned: int
    messages: list[str]


def document(command: str, elapsed_ms: float, result: ScanResult | None = None) -> Document:
    data: Document = {
        "schema_version": 1,
        "tool_version": __version__,
        "command": command,
        "state": "ok",
        "exit_code": 0,
        "elapsed_ms": round(elapsed_ms, 3),
        "findings": [],
        "skipped": [],
        "files_changed": 0,
        "lines_scanned": 0,
        "messages": [],
    }
    if result is not None:
        data["state"] = data["scan_state"] = result.state
        data["categories"] = list(result.categories)
        data["exit_code"] = result.exit_code
        data["findings"] = [cast(FindingRecord, asdict(item)) for item in result.findings]
        data["skipped"] = [cast(SkipRecord, asdict(item)) for item in result.skipped]
        data["files_changed"] = result.files_changed
        data["lines_scanned"] = result.lines_scanned
    return data


def sarif(data: Document) -> dict[str, object]:
    rules = {}
    results = []
    for finding in data["findings"]:
        rule = finding["rule"]
        rules[rule] = {
            "id": rule,
            "shortDescription": {"text": finding["explanation"]},
            "help": {"text": finding["remediation"]},
        }
        results.append(
            {
                "ruleId": rule,
                "level": "error" if finding["severity"] == "high" else "warning",
                "message": {"text": finding["explanation"] + " " + finding["remediation"]},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": quote(finding["path"], safe="/")},
                            "region": {"startLine": finding["line"]},
                        }
                    }
                ],
            }
        )
    notices = [
        {"level": "warning", "message": {"text": item["path"] + " - " + item["reason"]}}
        for item in data["skipped"]
    ] + [
        {"level": "error" if data["exit_code"] == 2 else "note", "message": {"text": text}}
        for text in data["messages"]
    ]
    properties = {
        "state": data["state"],
        "elapsed_ms": data["elapsed_ms"],
        "files_changed": data["files_changed"],
        "lines_scanned": data["lines_scanned"],
    }
    if "scan_state" in data:
        properties["scan_state"] = data["scan_state"]
    return {
        "version": "2.1.0",
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "Ghost Guard",
                        "version": __version__,
                        "rules": list(rules.values()),
                    }
                },
                "invocations": [
                    {
                        "executionSuccessful": data["exit_code"] != 2,
                        "exitCode": data["exit_code"],
                        "toolExecutionNotifications": notices,
                    }
                ],
                "results": results,
                "properties": properties,
            }
        ],
    }


def _markdown(value: str) -> str:
    # Keep paths inert in Markdown, including GitHub mentions and inline HTML.
    return re.sub(r"([\\\x60*_{}\[\]()#+!|~@<>-])", r"\\\1", html.escape(value))


def render(data: Document, fmt: str, verbose: bool = False) -> str:
    if fmt in ("json", "sarif"):
        return json.dumps(sarif(data) if fmt == "sarif" else data, ensure_ascii=True)
    markdown = fmt == "markdown"
    head = "## Ghost Guard" if markdown else "Ghost Guard"
    lines = [
        f"{head} {__version__} | {data['command']} | {data['state']} | {data['elapsed_ms']:g} ms"
    ]
    if markdown:
        lines.append("")
    for finding in data["findings"]:
        path = _markdown(finding["path"]) if markdown else finding["path"]
        lines.append(
            f"- {path}:{finding['line']} [{finding['severity']}] {finding['rule']} | "
            f"{finding['explanation']} {finding['remediation']}"
        )
    for skipped in data["skipped"]:
        path = _markdown(skipped["path"]) if markdown else skipped["path"]
        lines.append(f"- Skipped {path} | {skipped['reason']}")
    lines.extend(data["messages"])
    if "config" in data:
        lines.append(json.dumps(data["config"], sort_keys=True))
    if verbose or markdown:
        lines.append(
            f"Changed files: {data['files_changed']} | Lines scanned: {data['lines_scanned']}"
        )
    return "\n".join(lines)
