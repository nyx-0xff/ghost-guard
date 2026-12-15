# Changelog

## 2.1.1 — unreleased

- Skip signature and entropy checks on lines that cannot contain a candidate. Keep the existing rules, thresholds and report contract.
- Restrict VS Code findings to the CLI's public vocabulary, reject reports from other commands and prevent implicit scans of parent repositories.
- Reject incomplete rename metadata and mixed Git object ID lengths.
- Add synthetic detector and Git batch properties, recovery tests and additional targeted mutants.
- Generate WinGet and Scoop candidates for both verified Windows architectures when both release archives are supplied.

## 2.1.0

- Add standalone build tooling, a local VS Code extension and a bilingual static site.
- Overlap independent staged metadata reads and keep the before/after consistency check. Reject invalid patch counters and sanitize Git request failures.
- Add synthetic properties, bounded fuzz tests, selected mutation checks, performance and offline comparison harnesses, and native distribution candidates.

## 2.0.1

- The distribution is named `nyx-ghost-guard` on PyPI. The application remains Ghost Guard. Use `ghost-guard` or `python -m ghost_guard`.
- If you installed the GitHub 2.0.0 wheel, uninstall the old `ghost-guard` distribution before installing `nyx-ghost-guard` into the same environment. Both distributions supply the same import package and command.

## 2.0.0 — local release candidate

### Migration from v1.0.0

- The five original commands and the source entry point remain available. `status`, `doctor`, `config`, `init`, package entry points and structured reports are new.
- `scan` returns 2 on operational failure or incomplete input. Binary and oversized changes can now stop a commit. Inspect the skipped entries before deciding on a narrow exclusion.
- Findings no longer show token fragments or token-specific entropy. Duplicate matches of the same rule on the same file and line collapse to one finding. Private paths use a local index position.
- Stage `.ghostignore` for its exclusions to apply. The threshold flag, lockfile exclusions and inline marker remain available.
- `review` and `commit` default to local summaries. Use `--allow-network` per invocation for aggregate Gemini advice. Set `GEMINI_API_KEY` in the launching environment. The legacy dotenv loader and raw diff transfer have been removed.
- `commit` drafts a message without prompting. Pass `--yes` or `-y` to authorize a real commit. Git runs its configured hooks. `review --force` can request aggregate advice but preserves a local block.
- The native manager recognizes the exact launcher from its installation. Check existing `core.hooksPath` and back up any custom content before migrating a v1 launcher manually. `install` preserves a previous-generation hook and returns 2. Framework users can add the manifest to their existing setup.
- Terminal messages now use consistent English text without ANSI escapes. JSON v1 is the machine interface. Portuguese documentation is available in [README.pt-BR.md](README.pt-BR.md).

## 1.0.0

Original single-script release by nyx-0xff with Git staging, signatures, Shannon entropy, a native pre-commit hook and optional Gemini review and commit generation.
