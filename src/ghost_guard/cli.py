"""Ghost Guard's offline-first command line."""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from typing import NoReturn

from . import __version__, config, core, git, hooks, reporting
from .exceptions import OperationalError


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse's default includes user-controlled argument values.
        raise OperationalError("Invalid arguments. Run ghost-guard --help or COMMAND --help.")


def _output_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--format",
        choices=config.FORMATS,
        default=argparse.SUPPRESS,
        help="report format (default terminal)",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        default=argparse.SUPPRESS,
        help="suppress human-readable output except operational errors",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        default=argparse.SUPPRESS,
        help="include scan totals",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        default=argparse.SUPPRESS,
        help="plain text (the default, also compatible with NO_COLOR)",
    )


def parser() -> Parser:
    p = Parser(
        prog="ghost-guard",
        description="Inspect staged additions in your local Git repository.",
        allow_abbrev=False,
    )
    _output_options(p)
    p.add_argument("--version", action="version", version=f"Ghost Guard {__version__}")
    sub = p.add_subparsers(dest="command", required=True)
    for cmd, desc in {
        "scan": "Inspect the Git index and apply local protection rules.",
        "install": "Install the native pre-commit hook in this repository.",
        "uninstall": "Remove an intact native Ghost Guard hook.",
        "status": "Show the state of the native pre-commit hook.",
        "review": "Explain local findings or request an aggregate Gemini advisory.",
        "commit": "Draft a Conventional Commit. Use --yes to execute git commit.",
        "doctor": "Check configuration, hook state and staged scan.",
        "init": "Create a versioned .ghostguard.json in the repository root.",
        "config": "Show validated effective repository settings.",
    }.items():
        child = sub.add_parser(cmd, help=desc, description=desc, allow_abbrev=False)
        _output_options(child)
        if cmd in ("scan", "review", "commit", "doctor"):
            child.add_argument("--entropy", type=float, help="generic Shannon threshold (0–8)")
        if cmd in ("review", "commit"):
            child.add_argument(
                "--allow-network",
                action="store_true",
                help="send aggregate counts and fixed change categories to Gemini for this invocation",
            )
            child.add_argument("--model", choices=config.SUPPORTED_MODELS, help="Gemini model")
            child.add_argument("--timeout", type=float, help="Gemini timeout in seconds (1–120)")
        if cmd == "review":
            child.add_argument(
                "--force",
                action="store_true",
                help="allow aggregate advice about blocked changes; preserves exit 1",
            )
        if cmd == "commit":
            child.add_argument(
                "-y",
                "--yes",
                action="store_true",
                help="explicitly approve creating a commit using the generated message",
            )
    return p


def _assistance(
    args: argparse.Namespace,
    settings: config.Settings,
    root: Path,
    report: reporting.Document,
    snapshot: bytes | None,
) -> None:
    if report["state"] == "incomplete":
        return
    if not report["files_changed"]:
        report["messages"].append("Nothing staged.")
        return
    rules = Counter(item["rule"] for item in report["findings"])
    if report["exit_code"] and (args.command == "commit" or not args.force):
        return
    from .advice import draft

    categories = tuple(report["categories"])
    suggestion = draft(report["files_changed"], categories)
    if args.allow_network:
        from . import providers

        model = args.model or os.environ.get("GHOST_GUARD_MODEL", "") or settings.model
        timeout = settings.timeout if args.timeout is None else args.timeout
        suggestion = providers.advise(
            args.command,
            dict(rules),
            report["files_changed"],
            model,
            config.number(timeout, "timeout", 1, 120),
            categories,
        )
    elif args.command == "review":
        suggestion = (
            "Review the flagged locations." if rules else "No local rule matched staged additions."
        )
    report["messages"].append(suggestion)
    if args.command == "commit" and args.yes:
        if git.run_git(root, ["write-tree"]) != snapshot:
            raise OperationalError("The index changed during review. Run the command again.")
        git.run_git(root, ["commit", "-m", suggestion])
        report["messages"].append("Commit created.")


def _execute(
    args: argparse.Namespace, root: Path, settings: config.Settings, report: reporting.Document
) -> None:
    cmd = args.command
    if cmd == "init":
        config.init(root)
        report["messages"].append("Created .ghostguard.json.")
    elif cmd == "config":
        report["config"] = asdict(settings)
    elif cmd in ("install", "uninstall", "status"):
        operation = {
            "install": hooks.install,
            "uninstall": hooks.uninstall,
            "status": hooks.status,
        }[cmd]
        report["messages"].append("Native hook: " + operation(root))
    else:
        threshold = settings.entropy if args.entropy is None else args.entropy
        snapshot = git.run_git(root, ["write-tree"]) if cmd == "commit" and args.yes else None
        result = core.scan(root, config.number(threshold, "entropy", 0, 8))
        report.update(reporting.document(cmd, 0, result))
        if cmd == "doctor":
            report["messages"].extend(
                ["Git index accessible.", "Native hook: " + hooks.status(root)]
            )
        elif cmd in ("commit", "review"):
            _assistance(args, settings, root, report, snapshot)


def main(argv: Sequence[str] | None = None) -> int:
    started = perf_counter()
    supplied = list(sys.argv[1:] if argv is None else argv)
    # Even a parser error must retain an explicitly requested machine-readable envelope.
    fmt = "terminal"
    for index, item in enumerate(supplied):
        value = item.partition("=")[2] if item.startswith("--format=") else ""
        if item == "--format" and index + 1 < len(supplied):
            value = supplied[index + 1]
        if value in config.FORMATS:
            fmt = value
    report = reporting.document("cli", 0)
    quiet = verbose = False
    try:
        args = parser().parse_args(supplied)
        report["command"] = args.command
        fmt = getattr(args, "format", fmt)
        quiet = getattr(args, "quiet", False)
        verbose = getattr(args, "verbose", False)
        root = git.repo_root(Path.cwd())
        # An invalid local config must never prevent safe hook removal or diagnosis of ownership.
        settings = (
            config.Settings()
            if args.command in ("init", "uninstall", "status")
            else config.load(root)
        )
        fmt = getattr(args, "format", settings.format)
        if fmt == "sarif" and args.command not in ("scan", "review", "doctor"):
            if hasattr(args, "format"):
                raise OperationalError("SARIF supports scan, doctor and review.")
            fmt = "terminal"
        _execute(args, root, settings, report)
    except OperationalError as exc:
        report["state"] = "error"
        report["exit_code"] = 2
        report["messages"].append(str(exc))
    except (OSError, UnicodeError):
        report["state"] = "error"
        report["exit_code"] = 2
        report["messages"].append("Local input or output operation failed.")
    report["elapsed_ms"] = round((perf_counter() - started) * 1000, 3)
    if not quiet or report["exit_code"] == 2 or fmt in ("json", "sarif"):
        output = reporting.render(report, fmt, verbose)
        try:
            print(output)
        except UnicodeEncodeError:
            print(output.encode("ascii", "backslashreplace").decode("ascii"))
        except BrokenPipeError:
            return 2
    return report["exit_code"]
