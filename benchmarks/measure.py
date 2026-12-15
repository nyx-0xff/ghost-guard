"""Measure process wall time on identical synthetic Git indexes (Python stdlib)."""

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
from pathlib import Path


def execute(args, root, expected=0):
    start = time.perf_counter_ns()
    result = subprocess.run(args, cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if result.returncode != expected:
        raise RuntimeError(f"Benchmark expected exit {expected}, received {result.returncode}")
    return (time.perf_counter_ns() - start) / 1e6


def summarize(samples):
    times = sorted(samples)
    return {
        "median_ms": round(statistics.median(times), 2),
        "p95_ms": round(times[math.ceil(0.95 * len(times)) - 1], 2),
        "min_ms": round(min(times), 2),
        "max_ms": round(max(times), 2),
        "stdev_ms": round(statistics.pstdev(times), 2),
    }


def series(args, root, repeat, expected=0):
    return summarize(execute(args, root, expected) for _ in range(repeat))


def compare_120kb(scripts, root, repeat):
    path = root / "source.txt"
    path.write_bytes(b"widget = 17\n" * 10_000)
    execute(["git", "add", "--", path.name], root)
    commands = [[sys.executable, str(script.resolve()), "scan"] for script in scripts]
    samples = [[] for _ in commands]
    for command in commands:
        execute(command, root)
    for trial in range(repeat):
        # Reverse execution order on alternate trials to limit startup and host-load bias.
        order = range(len(commands)) if trial % 2 == 0 else reversed(range(len(commands)))
        for index in order:
            samples[index].append(execute(commands[index], root))
    return [
        {"script": script.as_posix(), "samples_ms": values, **summarize(values)}
        for script, values in zip(scripts, samples)
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script", type=Path)
    parser.add_argument("--repeat", type=int, default=7)
    parser.add_argument("--formats", action="store_true")
    parser.add_argument("--many-files", action="store_true", help="measure 24 added files only")
    parser.add_argument(
        "--compare",
        metavar="SCRIPT",
        type=Path,
        nargs="+",
        help="compare identical 120 KB staged data",
    )
    args = parser.parse_args()
    if args.repeat < 2:
        parser.error("specify at least two repetitions")
    for name in tuple(os.environ):
        if name.startswith("GIT_"):
            del os.environ[name]
    os.environ.update(
        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0"
    )
    cli = [sys.executable, str(args.script.resolve())]
    report = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu": platform.processor() or platform.machine(),
        "logical_cpus": os.cpu_count(),
        "repeat": args.repeat,
        "git": subprocess.check_output(["git", "--version"], text=True).strip(),
    }
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        execute(["git", "init", "-q"], root)
        if args.compare:
            report["bytes"] = 120_000
            report["comparison"] = compare_120kb([args.script, *args.compare], root, args.repeat)
            print(json.dumps(report, indent=2))
            return
        if args.many_files:
            for number in range(24):
                (root / f"fixture-{number}.txt").write_bytes(f"widget = {number}\n".encode() * 400)
            execute(["git", "add", "--", "."], root)
            report["files"] = 24
            report["bytes"] = sum(path.stat().st_size for path in root.glob("*.txt"))
            report["scan_many_files"] = series([*cli, "scan"], root, args.repeat)
            print(json.dumps(report, indent=2))
            return
        report["startup"] = series([*cli, "--help"], root, args.repeat)
        report["install"] = series([*cli, "install"], root, args.repeat)
        report["empty_hook"] = series(["git", "hook", "run", "pre-commit"], root, args.repeat)
        execute([*cli, "uninstall"], root)
        for count in (0, 100, 10000):
            data = b"widget = 17\n" * count
            path = root / "source.txt"
            path.write_bytes(data)
            execute(["git", "add", "--", path.name], root)
            report[f"scan_{len(data)}_bytes"] = series([*cli, "scan"], root, args.repeat)
        # Measure traced Python allocations separately from wall time. Excludes Git RSS.
        probe = (
            "import runpy,sys,tracemalloc;tracemalloc.start();p=sys.argv[1];"
            "sys.argv=[p,'scan'];\ntry:runpy.run_path(p,run_name='__main__')"
            "\nexcept SystemExit as e:\n if e.code:raise\n"
            "print(tracemalloc.get_traced_memory()[1])"
        )
        peaks = [
            int(
                subprocess.check_output(
                    [sys.executable, "-c", probe, cli[1]], cwd=root
                ).splitlines()[-1]
            )
            for _ in range(args.repeat)
        ]
        report["python_peak_bytes"] = {"median": statistics.median(peaks), "max": max(peaks)}
        if args.formats:
            # Exercise report generation with 100 findings, one per physical line.
            path.write_bytes((b"ghp_" + b"Z" * 36 + b"\n") * 100)
            execute(["git", "add", "--", path.name], root)
            for fmt in ("terminal", "json", "markdown", "sarif"):
                report[fmt] = series([*cli, "scan", "--format", fmt], root, args.repeat, expected=1)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
