"""Measure comparable offline scans against temporary synthetic fixtures."""

import argparse
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]


def run(command: list[str], root: Path) -> tuple[int, bytes, float, int]:
    start = time.perf_counter()
    with subprocess.Popen(
        command, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    ) as child:
        proc = psutil.Process(child.pid)
        peak = 0
        with ThreadPoolExecutor(max_workers=1) as reader:
            finished = reader.submit(child.communicate, timeout=30)
            try:
                while not finished.done():
                    try:
                        processes = [proc, *proc.children(recursive=True)]
                        rss = sum(item.memory_info().rss for item in processes if item.is_running())
                        peak = max(peak, rss)
                    except psutil.Error:
                        pass
                    time.sleep(0.004)
                stdout, _ = finished.result()
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                raise
    return child.returncode, stdout, (time.perf_counter() - start) * 1000, peak


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def repository(base: Path, name: str) -> Path:
    root = base / name
    root.mkdir()
    git(root, "init", "-q")
    return root


def repeated_bytes(size: int, line: bytes) -> bytes:
    return (line * (size // len(line) + 1))[:size]


def report(timings: list[float], memory: list[int], size: int, complete: bool) -> dict:
    median = statistics.median(timings)
    return {
        "input_bytes": size,
        "median_ms": round(median, 2),
        "p95_ms": round(sorted(timings)[math.ceil(0.95 * len(timings)) - 1], 2),
        "peak_rss_mib_sampled": round(max(memory) / (1024**2), 2),
        "mib_per_second": round(size * 1000 / (1024**2 * median), 3) if complete else None,
    }


def performance(base: Path, command: list[str], repeat: int) -> dict:
    scenarios = {
        "10 KB": (10_000, 1, 0),
        "100 KB": (100_000, 1, 0),
        "1 MB": (1_000_000, 1, 0),
        "10 MB": (10_000_000, 32, 0),
        "100 MB": (100_000_000, 128, 2),
        "many files": (120_000, 120, 0),
        "large blob": (2_000_000, 1, 2),
        "partially staged": (120_000, 1, 0),
        "Unicode": (100_000, 1, 0),
        "binary": (100_000, 1, 2),
    }
    results = {}
    for ordinal, (name, (size, count, expected)) in enumerate(scenarios.items()):
        root = repository(base, str(ordinal))
        if name == "partially staged":
            (root / "data.txt").write_bytes(repeated_bytes(size, b"before fixture\n"))
            git(root, "add", "--", ".")
            git(
                root,
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "-c",
                "core.hooksPath=" + os.devnull,
                "commit",
                "-qm",
                "Fixture base",
            )
        for i in range(count):
            filename = (
                "ação.txt"
                if name == "Unicode"
                else "data.txt"
                if count == 1
                else f"data-{i:03}.txt"
            )
            line = {
                "Unicode": "ação do usuário\n".encode(),
                "binary": b"\x00fixture\n",
            }.get(name, f"synthetic fixture line {i}\n".encode())
            data = repeated_bytes(size // count + (i < size % count), line)
            if name == "Unicode":
                data = data.decode("utf-8", errors="ignore").encode("utf-8")
            (root / filename).write_bytes(data)
        git(root, "add", "--", ".")
        actual_input = sum(path.stat().st_size for path in root.iterdir() if path.is_file())
        if name == "partially staged":
            (root / "data.txt").write_text("ghp_" + "Z" * 36, encoding="ascii")
        timings, memory = [], []
        for _ in range(repeat):
            code, output, ms, rss = run(command + ["scan", "--format", "json"], root)
            result = json.loads(output)
            if code != expected or result["exit_code"] != expected:
                raise RuntimeError(f"Unexpected scan state for {name}.")
            timings.append(ms)
            memory.append(rss)
        results[name] = report(timings, memory, actual_input, expected == 0) | {"exit": expected}
    return results


def competition(base: Path, command: list[str], paths: dict[str, str], repeat: int) -> dict:
    root = repository(base, "competition")
    corpus = [
        ("aws.txt", "aws_access_key_id=" + "AKIA" + "Z" * 16, True),
        ("github.txt", "token = '" + "ghp_" + "Aa9J" * 9 + "'", True),
        ("slack.txt", "token = '" + "xoxb-" + "8765432101-AbCdEfGhIjK12" + "'", True),
        ("google.txt", "api_key = '" + "AIza" + "abC5D" * 7 + "'", True),
        ("generic.txt", 'password = "Bq7m1wX9tU3vL6cNz5"', True),
        ("key.txt", "-----BEGIN PRIVATE KEY-----\nfixture only\n-----END PRIVATE KEY-----", True),
        ("gitlab.txt", "apiToken=glpat-" + "Ab7Qk9wNT5Hr2cV0mYxZ", True),
        ("npm.txt", "npm_token=npm_" + "9YxA" * 9, True),
        ("basic.txt", "https://fixture-user:Bq7m1wX9tU3vL6cN@example.invalid/test", True),
        ("placeholder.txt", 'password = "changeme_for_local_development"', False),
        ("hash.txt", 'checksum = "2def46eb22a4c9c930660afed2296de1"', False),
        ("prose.txt", "This is generic fixture prose and contains no credentials.", False),
        ("unicode.txt", "Documentação interna de exemplo.", False),
        ("version.txt", 'version = "2.1.0"', False),
        ("identifier.txt", 'identifier = "aaaaaaaaaaaaaa0123456789"', False),
        ("fixture-id.txt", 'test_run_id = "Ab7Yz2Qc9Lm6Pvx8Nd0JHr3S"', False),
    ]
    names = sorted(name for name, _, _ in corpus)
    positives = {name for name, _, expected in corpus if expected}
    for name, text, _ in corpus:
        (root / name).write_text(text + "\n", encoding="utf-8")
    size = sum(path.stat().st_size for path in root.iterdir() if path.is_file())
    git(root, "add", "--", ".")

    def ghost_paths(data: bytes) -> set[str]:
        return {names[int(item["path"][13:-1]) - 1] for item in json.loads(data)["findings"]}

    def truffle_paths(data: bytes) -> set[str]:
        return {
            Path(json.loads(line)["SourceMetadata"]["Data"]["Filesystem"]["file"]).name
            for line in data.splitlines()
            if line.strip()
        }

    def detect_paths(data: bytes) -> set[str]:
        return {Path(name).name for name in json.loads(data)["results"]}

    report_path = base / "gitleaks.json"
    engines: dict[str, tuple[list[str], Callable[[bytes], set[str]], set[int]]] = {
        "Ghost Guard": (command + ["scan", "--format", "json"], ghost_paths, {1}),
    }
    if paths.get("gitleaks"):
        engines["Gitleaks"] = (
            [
                paths["gitleaks"],
                "dir",
                "--no-banner",
                "--redact=100",
                "--report-format",
                "json",
                "--report-path",
                str(report_path),
                ".",
            ],
            lambda _: {Path(row["File"]).name for row in json.loads(report_path.read_bytes())},
            {0, 1},
        )
    if paths.get("trufflehog"):
        engines["TruffleHog"] = (
            [
                paths["trufflehog"],
                "filesystem",
                "--no-verification",
                "--no-update",
                "--json",
                "--include-paths",
                str(base / "include.txt"),
                ".",
            ],
            truffle_paths,
            {0},
        )
        (base / "include.txt").write_text(r"\.txt$" + "\n", encoding="ascii")
    if paths.get("detect_secrets"):
        engines["detect-secrets"] = (
            [paths["detect_secrets"], "scan", "--no-verify", "."],
            detect_paths,
            {0},
        )
    results = {}
    for name, (argv, parse, exits) in engines.items():
        timings, memory, observed = [], [], []
        for _ in range(repeat):
            code, output, ms, rss = run(argv, root)
            if code not in exits:
                raise RuntimeError(f"Unexpected exit from {name}: {code}.")
            observed.append(parse(output) & set(names))
            timings.append(ms)
            memory.append(rss)
        found = observed[0]
        if any(fixture != found for fixture in observed):
            raise RuntimeError(f"{name} produced non-deterministic fixture results.")
        tp, fp, fn = len(found & positives), len(found - positives), len(positives - found)
        results[name] = report(timings, memory, size, True) | {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": len(names) - tp - fp - fn,
            "precision": tp / (tp + fp) if tp + fp else 0,
            "recall": tp / (tp + fn),
            "f1": 2 * tp / (2 * tp + fp + fn),
        }
    results["GitGuardian CLI"] = {"status": "not run; scanning requires its external API"}
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["performance", "competition"])
    parser.add_argument("--script", type=Path, default=ROOT / "ghost_guard.py")
    parser.add_argument("--repeat", type=int, default=5)
    parser.add_argument("--gitleaks", type=Path)
    parser.add_argument("--trufflehog", type=Path)
    parser.add_argument("--detect-secrets", dest="detect_secrets", type=Path)
    args = parser.parse_args()
    if args.repeat < 2:
        parser.error("use at least two repetitions")
    for name in tuple(os.environ):
        if name.startswith("GIT_") or name in {"GEMINI_API_KEY", "GITGUARDIAN_API_KEY"}:
            del os.environ[name]
    os.environ.update(
        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0"
    )
    commands = {
        name: str(path.resolve(strict=True))
        for name, path in vars(args).items()
        if name in {"gitleaks", "trufflehog", "detect_secrets"} and path
    }
    cli = [sys.executable, str(args.script.resolve(strict=True))]
    with tempfile.TemporaryDirectory(prefix="ghost-guard-benchmark-") as temp:
        base = Path(temp)
        results = (
            performance(base, cli, args.repeat)
            if args.mode == "performance"
            else competition(base, cli, commands, args.repeat)
        )
    print(
        json.dumps(
            {
                "mode": args.mode,
                "repeat": args.repeat,
                "platform": platform.platform(),
                "python": platform.python_version(),
                "cpu": platform.processor() or platform.machine(),
                "logical_cpus": os.cpu_count(),
                "rss_sample_interval_ms": 4,
                "results": results,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
