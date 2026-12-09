# Maintaining Ghost Guard

Ghost Guard protects authorized local Git worktrees before commits. Preserve nyx-0xff's authorship and MIT license. Keep runtime dependencies limited to Python 3.10+ and system Git unless a reviewed requirement justifies a change.

## Interfaces and ownership

- `cli.py` parses options and orchestrates actions. `config.py` accepts only bounded, versioned local settings. `ghost_guard.py` preserves source-checkout execution.
- `git.py` returns checked bytes and validated staged object identities. Shell arguments are separate, stderr is private, object fetches and external diff helpers are disabled during reads. Raise a sanitized `OperationalError` when input cannot be trusted.
- `core.scan(root, entropy)` returns a frozen `ScanResult`. `models.py` holds safe findings, skips, decisions and rule descriptions. Use staged content and physical line numbers. Keep raw matches and candidate substrings out of result objects.
- `reporting.py` renders that metadata to the terminal, JSON, Markdown or SARIF. Preserve JSON Schema v1 or version a breaking change. Avoid absolute paths, arbitrary filenames, code excerpts and masked values.
- `hooks.py` owns only its exact native launcher. Verify concurrent installation/removal and preserve foreign bytes and mode. `advice.py` drafts local subjects from fixed categories. `providers.py` owns explicitly authorized aggregate-only HTTPS and validated choices.

## Development and review

In a virtual environment, install `python -m pip install -e ".[dev]"`. Run these checks from the checkout root.

```sh
python -m coverage run -m pytest
python -m coverage combine
python -m coverage report
python -m ruff check .
python -m ruff format --check .
python -m mypy
python -m bandit -r src
python tools/check_docs.py
python -m build
python tools/verify_dist.py --tag v2.1.0
```

For focused work use `python -m pytest tests/test_git.py` or the relevant module. Integration tests use isolated repositories and synthetic fixtures. Do not run the test suite against personal repositories or real keys. No user data or API access is necessary for tests or benchmark execution. Run `python benchmarks/measure.py ghost_guard.py --formats` when assessing a performance change.

Keep internal types explicit, functions cohesive and subprocess failures distinguishable from findings. A clean scan returns 0, findings return 1, and incomplete scans or operational errors return 2. Reviewers should inspect both normal Git entry points and failure paths, ownership races, privacy boundaries, parser budgets, platform behavior and migrations. Never introduce network access during scans or allow provider output to execute commands or clear a block.

When changing native or editor integrations, keep their runtime isolated, run the relevant smoke checks and distinguish the tested host from configured CI targets. [Architecture](docs/ARCHITECTURE.md) · [Compatibility](docs/COMPATIBILITY.md)

A change is complete when the relevant contracts, full suite, coverage gate, static checks, package and clean install have passed, and both guides match observable behavior. Record the exact host, toolchain and unexecuted checks. Maintainers handle release authorization separately. [Threat model](docs/THREAT_MODEL.md) · [Release procedure](docs/RELEASE.md)
