# CLI and configuration reference

## Scan the intended commit

Run from anywhere inside your local worktree. Git must resolve an index and the staged objects it references. Ghost Guard uses object IDs for content and physical added-line numbers for findings. Unstaged edits to a partially staged file stay out of the scan. A symlink entry is inspected as Git's stored link text. The scanner does not follow it. Deletions, mode-only changes and exact renames introduce no new text. A rename with edits can be treated conservatively as a new file. Positions in opaque paths are explained in the [location guide](PATHS.md).

```sh
ghost-guard scan --format json
ghost-guard scan --entropy 4.6 --verbose
ghost-guard doctor
ghost-guard review
ghost-guard commit
```

Local output is plain text by default and compatible with `NO_COLOR`. Options such as `--quiet` and `--format` work before or after the command. Quiet mode suppresses human output for exit 0 and 1. Operational errors remain visible. JSON and SARIF retain a complete document regardless of quiet mode. Use `ghost-guard COMMAND --help` to list command-specific options.

The report includes tool version, elapsed wall time in milliseconds, decision, safe location, severity, rule, explanation, remediation and exclusions. Finding order follows Git's change order, physical line order and the rule registry. Elapsed time varies. A later provider error can set command exit code 2 while the `scan_state` field and findings retain the local decision. JSON uses schema version 1. SARIF 2.1.0 is available for `scan`, `review` and `doctor`. JSON Schema is included for the native report. SARIF uses execution status and tool notifications for failures and skipped paths. [JSON contract](schema/report-v1.json) · [OASIS SARIF schema](https://docs.oasis-open.org/sarif/sarif/v2.1.0/os/schemas/sarif-schema-2.1.0.json)

## Settings

`ghost-guard init` writes a new `.ghostguard.json` at the worktree root. `ghost-guard config --format json` displays the validated values. Edit the JSON as UTF-8. The working-tree configuration controls the current invocation. It must be a regular file of at most 8192 bytes. Duplicate and unknown fields are errors. The version field is required in an existing file. A missing file uses these defaults.

| Field | Default | Accepted values |
| --- | --- | --- |
| `version` | `1` | Integer `1` |
| `entropy` | `4.3` | Finite number 0–8 for generic high-entropy strings |
| `format` | `terminal` | `terminal`, `json`, `markdown`, `sarif` |
| `model` | `gemini-3.5-flash-lite` | Default, `gemini-3.8-flash`, `gemini-4-hydrogen` or the legacy `gemini-2.5-flash` alias |
| `timeout` | `30` | 1–120 seconds per Gemini network I/O operation |

CLI options override repository settings, which override built-in defaults. For an explicitly authorized Gemini command, model selection checks `--model`, then `GHOST_GUARD_MODEL`, repository configuration and the default. `GEMINI_API_KEY` is read only by the adapter. `init`, `status` and `uninstall` can run even with an invalid configuration and default to terminal output unless the CLI specifies another format. A repository SARIF default falls back to terminal for commands without scan results. [Configuration schema](schema/config-v1.json) · [Google model directory](https://aistudio.google.com/docs/models)

## Exclusions and resource limits

A staged `.ghostignore` file contains exact repository-relative paths on separate lines. Blank lines and lines beginning with `#` are ignored. No globs are expanded. The original inline `ghost-guard:ignore` marker suppresses its physical line. The legacy default exclusions are `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`, `poetry.lock` and `Cargo.lock`. Review every new exclusion during code review. The trust model allows an authorized developer to choose these exceptions.

The default budgets are 256 changed entries, 1 MiB per blob, 16 MiB aggregate old/new blob sizes, 64 KiB per added line and 1024 findings. A cooperative 30-second scan budget is checked between files and lines. Git commands also have individual time and output limits. Binary content, unsupported encodings, unresolved entries, malformed input or exhausted limits require inspection before a commit. Skips caused by an explicit policy exclusion are identified separately. An operational failure takes priority over a block when both apply. [Threat model](THREAT_MODEL.md)

## Native hook or pre-commit framework

For a native installation, use `ghost-guard install`, check `ghost-guard status` and later run `ghost-guard uninstall` with the same installation. State is one of `installed`, `absent`, `inactive` or `foreign`. An existing hook leads to a diagnostic and is preserved. Worktrees using the same Git hooks directory share the installation. A custom directory under the worktree is supported. An external shared directory must be managed by its owner.

For a local installation with the pre-commit framework, first put the installed Ghost Guard CLI on PATH. Add this entry to your existing `.pre-commit-config.yaml`. The framework manages its own hook. After this source is released, a remote configuration can use its `ghost-guard` ID and an approved immutable revision containing the manifest.

```yaml
repos:
  - repo: local
    hooks:
      - id: ghost-guard
        name: Ghost Guard
        entry: ghost-guard scan
        language: system
        pass_filenames: false
        always_run: true
        stages: [pre-commit]
```

Execute `pre-commit install` followed by `pre-commit run ghost-guard` in the target repository. See [pre-commit](https://pre-commit.com/).

## Optional Gemini advice

`ghost-guard review --allow-network` sends the number of changed files, fixed categories and rule counts to Gemini. On blocked changes, explicitly add `--force` to request advice while preserving the block. An incomplete scan stops before the provider. The response can select a validated local recommendation or conventional subject. Aggregate metadata supports a summary such as a documentation-only change. An architectural code review requires the developer to inspect the code locally.

`ghost-guard commit` prints a local draft. `ghost-guard commit --allow-network` requests an advisory draft. `ghost-guard commit --yes` explicitly requests a real commit, and Git runs its normal hooks. Authentication, quota and schema failures return 2. The local scanner remains available if the external provider fails.
