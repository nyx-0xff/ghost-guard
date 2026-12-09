# Contributing

Use a disposable local Git repository with synthetic data to reproduce a problem. Include the expected exit code and the exact staged state. For a private report follow [SECURITY.md](SECURITY.md).

Use CPython 3.14 for the full development toolchain. From the checkout, activate a virtual environment and run:

```sh
python -m pip install -e ".[dev]"
python -m pytest
python -m coverage erase
python -m coverage run -m pytest
python -m coverage combine
python -m coverage report
python -m ruff check .
python -m ruff format --check .
python -m mypy
python -m bandit -r src
python -m pre_commit validate-manifest
python tools/check_docs.py
python -m build
python tools/verify_dist.py
```

Each pull request should isolate one behavior change, add tests for its failure cases and update the affected documentation. Describe what was run locally, including operating system and Python version. Keep machine-specific results distinct from CI targets. The current runtime target is Python 3.10 and later. Python 3.10 is retained for compatibility after upstream end of life. The CI matrix includes Python 3.10–3.15 on Windows, Linux and macOS.

Keep the scanner offline and require explicit authorization for external operations. Keep dependency additions out of the default install unless essential to the runtime. Review Git failures, privacy boundaries and partially staged changes when changing the scanner. Review cross-platform behavior and recovery paths when changing hooks. See [maintainer instructions](AGENTS.md) and the [release procedure](docs/RELEASE.md).

Run `python tools/mutation_check.py` for the selected defensive invariants. For native or editor changes, use the build and runtime checks in the [Ascension record](docs/ASCENSION.md).
