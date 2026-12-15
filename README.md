# Ghost Guard

Ghost Guard checks additions staged in a local Git repository for credential signatures and high-entropy literals. Its pre-commit hook returns a nonzero exit code when a rule matches or the scanner cannot finish. The scanner runs offline with Python's standard library and Git.

[Português brasileiro](README.pt-BR.md) · [Configuration and commands](docs/USAGE.md) · [Official site](https://nyx-0xff.github.io/ghost-guard/) · [Engineering results](docs/ENGINEERING_REPORT.md)

## Quick start

Install the current public Python package.

```sh
python -m pip install --upgrade nyx-ghost-guard
ghost-guard --version
```

The release also supplies an offline wheel, a standalone Windows x64 ZIP and a VSIX. [GitHub Releases](https://github.com/nyx-0xff/ghost-guard/releases/latest)

From the root of your own project, stage a change and run the scanner. Run `install` once if you want Git to run it before future commits.

```sh
git add -- README.md
ghost-guard scan
ghost-guard install
ghost-guard status
```

You can also use `python -m ghost_guard scan` after installation, `python ghost_guard.py scan` in this checkout, or `python -m pip install .` to build from a reviewed source tree. The last command obtains the pinned build backend if needed. An offline checkout requires a local wheelhouse for build dependencies or the prebuilt wheel. See the [release guide](docs/RELEASE.md).

## What is checked

- AWS, GitHub, Google API, Stripe/OpenAI and Slack signatures, JWT shapes and private-key headers.
- Quoted credential assignments with Shannon entropy of at least 3.5 bits per character. The generic detector uses a configurable 4.3-bit default.
- Physical lines added to the index, including an initial commit and a partial stage. Pure deletions and identical renames introduce no new content.

Each finding identifies a rule, severity and staged line, with a local remediation. Unrecognized filenames use a numbered location that can be resolved in the developer's repository. A report contains neither a snippet nor a masked credential. [Resolving locations](docs/PATHS.md)

## Commands

| Command | Effect |
| --- | --- |
| `scan` | Check staged additions. Use `--format json`, `markdown` or `sarif` for integrations. |
| `install` / `uninstall` | Manage the native pre-commit hook and preserve other launchers. |
| `status` | Inspect ownership and executability of the active native hook. |
| `review` | Explain findings locally. `--allow-network` permits an aggregate Gemini advisory for this invocation. |
| `commit` | Draft a Conventional Commit. `--yes` explicitly requests a real Git commit and runs existing hooks. |
| `doctor` | Check configuration, Git access, native hook state and staged scan. |
| `init` / `config` | Create the repository configuration or display its validated settings. |

Exit `0` means the command completed and policy allows it. Exit `1` means protection blocked the changes. Exit `2` means an operational failure or an incomplete scan. For both `1` and `2`, correct the reported condition before committing. [Command and configuration reference](docs/USAGE.md)

## Scope and privacy

Exclusions, binary input, unsupported encodings and resource limits appear in reports. Entropy is a heuristic. Credential reuse outside the index, history and untracked files require a separate investigation. Gitleaks includes a history-oriented `git` mode and directory scanning. Ghost Guard focuses on the staged local commit, reversible hooks and optional aggregate advice. [Gitleaks](https://github.com/gitleaks/gitleaks)

A config file cannot authorize a network request. The optional provider sees counts and predefined categories only. Authentication uses `GEMINI_API_KEY` from the calling environment. Generated advice cannot change the scanner's decision. The threat model describes the trust placed in Git, the OS and existing hooks. [Threat model](docs/THREAT_MODEL.md)

## Development and support

Python 3.10 or later and Git are required. The validation report records the exact interpreter, OS and benchmark runs. The implementation separates Git plumbing, detection, hook ownership, reporting and the optional provider. [Engineering report and benchmarks](docs/ENGINEERING_REPORT.md) · [Architecture and maintenance](AGENTS.md)

Release work prioritizes running the hosted OS matrix, reviewing external provider compatibility and repeating the benchmark on additional hosts. Contributors can reproduce tests and package checks locally. [Contribution guide](CONTRIBUTING.md) · [Migration notes](CHANGELOG.md) · [Security reporting](SECURITY.md)

Ghost Guard is maintained under the original authorship of **nyx-0xff**. [MIT license](LICENSE)

[Installation and standalone builds](docs/INSTALLATION.md) · [Ascension validation](docs/ASCENSION.md) · [Troubleshooting](docs/TROUBLESHOOTING.md)
