# Ascension follow-up

The public release is **2.1.0**. The **2.1.1** candidate preserves CLI commands, configuration and JSON Schema v1. It improves performance, rejects malformed Git metadata and confines editor findings to the report's documented scope. The candidate revision under validation is [42d66c2](https://github.com/nyx-0xff/ghost-guard/commit/42d66c2385f2faa9683984cc45a2fad8f7f216be).

## Published and hosted evidence

| Component | Result |
| --- | --- |
| Python 2.1.0 | Clean PyPI install verified using the release wheel hash. All 15 tag jobs passed. GitHub and PyPI wheel and sdist digests match. |
| Native 2.1.0 | Windows x64/ARM64, Linux x64/ARM64 and macOS Intel passed the hosted build, command, hook and privacy smoke tests on `585b0d1`. Each downloaded artifact, inner archive and CycloneDX 1.6 SBOM passed digest checks. The executable headers identify the five expected architectures and all archives include license notices. The first Apple Silicon job was cancelled before execution and retried on the same source revision. |
| Native provenance | The hosted attestation job waits for the six native targets. The current evidence for five targets includes workflow results, bundle hashes and SBOMs. |
| Website | GitHub Pages deployment succeeded. Both language pages, JavaScript and CSS returned HTTP 200. Earlier local checks covered desktop and mobile, both color schemes and automated accessibility. |
| VS Code | The VSIX passed strict TypeScript, two report tests and an end-to-end adapter test with the published native CLI. A clean profile installed the 2.1.1 VSIX. An isolated VS Code host verified the diagnostic severity, staged line, privacy and cleanup after a clean scan. The VSIX SHA-256 is `e1a7248d6bf2ae29d7f91aa9fdc7db69c571fb126e827dd89a5bb3e6a81d770a`. Marketplace publisher registration and submission are separate. |
| Channels | WinGet accepted the x64/ARM64 multifile manifest with Git.Git listed for dependency validation. The Scoop app schema accepted the dual-architecture manifest. Both need the stable public ARM64 asset before submission. The Homebrew formula uses the published sdist hash and still needs a real macOS installation and test. |

[GitHub release](https://github.com/nyx-0xff/ghost-guard/releases/tag/v2.1.0) · [PyPI](https://pypi.org/project/nyx-ghost-guard/2.1.0/) · [Tag CI](https://github.com/nyx-0xff/ghost-guard/actions/runs/48406288245) · [Native build](https://github.com/nyx-0xff/ghost-guard/actions/runs/48408220544) · [Site deploy](https://github.com/nyx-0xff/ghost-guard/actions/runs/48408228008)

## Candidate quality

The [hosted matrix](https://github.com/nyx-0xff/ghost-guard/actions/runs/49653458066) passed 184 tests on every CPython 3.10–3.15 job on Windows and Linux. The Linux [quality job](https://github.com/nyx-0xff/ghost-guard/actions/runs/49653458066/job/152932281902) reported 99.68% combined coverage and nine killed mutants. Distribution checks passed. Windows and Linux x64 and ARM64 [standalone jobs](https://github.com/nyx-0xff/ghost-guard/actions/runs/49653770680) passed and their archive headers, SHA-256 and CycloneDX inventories were checked locally. The [editor job](https://github.com/nyx-0xff/ghost-guard/actions/runs/49653458104) passed. Its packaged JavaScript and metadata match the smoke-tested local VSIX after normalizing line endings. The [Homebrew test](https://github.com/nyx-0xff/ghost-guard/actions/runs/49653458152) and macOS jobs were queued at this checkpoint.

WinGet and Scoop also passed manifest validation for an x64-only 2.1.0 candidate. From the URLs in both manifests, the public archive matched the release digest and passed a command and Git-hook smoke. WinGet reported Git.Git as an unchecked dependency. The Git.Git package was found separately in the official catalog. Direct local WinGet installation is disabled by host policy.

- The first Windows x64 matrix passed 177 tests per interpreter on CPython 3.10.22, 3.11.18, 3.12.16, 3.13.18, 3.14.10 and 3.15.2. After adding recovery and output regressions, **184 tests passed** on 3.14.10 with **921/922 lines (99.89%)**, **316/320 branches (98.75%)** and **99.60% combined coverage**. The Windows run misses the POSIX hard-link publication and retry branches and two cleanup exits. The coverage configuration counts all of them.
- **Nine of nine targeted mutants killed**. New properties check signature prefilter equivalence for generated matches and Git batch framing for arbitrary synthetic payloads. Subprocess tests cover a closed request pipe and timeout. Hook tests exercise concurrent removal, recovery bytes and lock failures.
- Ruff, strict mypy, Bandit, Actionlint and documentation link checks passed. pip-audit reported no known vulnerabilities for the QA environment and npm audit reported zero for the locked extension dependencies at evaluation time.
- Wheel and sdist passed Twine and the offline installation verifier. The candidate Windows x64 build passed CLI, privacy and real-hook smoke tests. The editor adapter passed against both the published 2.1.0 CLI and the 2.1.1 native candidate.
- Self-audit reviewed data boundaries and packaging. The editor requires a trusted worktree root and refuses unresolved paths outside it. It displays only the public path vocabulary and opaque staged-file identifiers. Local Git administrative metadata, binary integrity and host permissions remain trust boundaries. [Threat model](THREAT_MODEL.md)
- Hosted Scorecard analysis produced SARIF. Findings include branch protection, review history, dependency hash pinning, fuzzer and SAST integration discoverability and project maturity. The SARIF remains supplemental evidence alongside the local Bandit and fuzz tests. No SLSA level is asserted. [Scorecard run](https://github.com/nyx-0xff/ghost-guard/actions/runs/48408356940)

## Performance

The 120 KB benchmark stages 10,000 identical synthetic lines in one temporary repository. Each revision scans the same index. Baselines use the published source and the original single-file implementation. A warm-up per CLI precedes alternating execution order. The first comparison measured medians of 394.05 ms (candidate), 444.95 ms (2.1.0) and 406.64 ms (original) over 15 runs per revision. The original historical median was 428.71 ms on the same fixture. The comparison measures wall time, including process startup.

The final 21-repetition comparison used Windows 11 build 26300, CPython 3.14.10, Git 2.56.0.windows.4 and 20 logical processors. The candidate beat 2.1.0 and the historical 428.71 ms reference. The original implementation was 0.93 ms faster in this concurrent-host comparison, within the observed run-to-run variation.

| Revision | Median | p95 | Standard deviation |
| --- | ---: | ---: | ---: |
| 2.1.1 candidate | 394.11 ms | 459.53 ms | 32.03 ms |
| Published 2.1.0 | 437.51 ms | 490.50 ms | 28.05 ms |
| Original 1.0.0 | 393.18 ms | 446.31 ms | 24.32 ms |

```sh
python benchmarks/measure.py ghost_guard.py --repeat 21 --compare /path/to/v2.1.0/ghost_guard.py /path/to/v1/ghost_guard.py
```

## Acceptance

| Criterion | Points | Evidence and remaining gap |
| --- | ---: | --- |
| Architecture and maintenance | 9/10 | CLI/editor contract checked in tests; candidate hosted matrix pending. |
| Security and privacy | 13/15 | Scanner, provider and editor boundaries exercised; Scorecard recorded governance and dependency gaps. |
| Precision and reliability | 12/15 | Parser and Git regressions checked; [offline comparison](ASCENSION.md) still shows false positives and negatives. |
| Tests and code quality | 14/15 | 184 passing tests, 99.60% combined coverage, nine killed mutants and passing static checks. |
| Performance | 9/10 | 120 KB median below the historical target; broader performance scenarios still use the earlier 2.1.0 measurements. |
| Multiplatform compatibility | 8/10 | Five native targets verified; Apple Silicon runner pending. |
| Distribution and supply chain | 8/10 | Python OIDC distribution, validated native SBOMs and VSIX; native attestations and registry approvals pending. |
| CI/CD and automation | 4/5 | Successful 2.1.0 tag CI, Pages and Scorecard; candidate workflow changes await hosted evidence. |
| Documentation and experience | 4/5 | Bilingual Pages deployment and VS Code diagnostics verified; broader accessibility evaluation remains open. |
| Open-source governance | 4/5 | MIT, authorship and disclosure procedures preserved; branch protection and independent review remain open. |
| **Total** | **85/100** | Evidence available through this checkpoint. |
