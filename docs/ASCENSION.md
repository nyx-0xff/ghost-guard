# Ascension engineering record

This maintainer self-assessment records the original 2.1.0 candidate against the 2.0.1 baseline. See the [current validation record](ASCENSION_VALIDATION.md) for public releases, the 2.1.1 candidate and hosted evidence.

## Reproduce

```sh
python -m pip install -e '.[dev,native]'
python -m coverage run -m pytest
python -m coverage combine
python -m coverage report
python tools/mutation_check.py
python tools/build_native.py --work build/native --output dist/native
python -m pip install psutil==7.2.2
python benchmarks/scenarios.py performance --repeat 5
```

The native builder exercises real Git operations in a temporary worktree, including hook installation, blocking, an approved commit, and uninstallation. Only the build host architecture is tested. The archive includes project and interpreter licenses, a top-level component inventory and checksums. The hosted workflow is prepared to attest artifacts from an authorized run. A checksum establishes integrity against a trusted digest. An attestation additionally binds the artifact to the build identity.

## Comparison method

Use the same synthetic per-file fixtures for Ghost Guard, Gitleaks, TruffleHog and detect-secrets. Label each file before measuring. Count a file once when any rule flags it and compute precision, recall and F1 from those decisions. Competitors that require an external API are recorded without a numeric result. The comparison only describes this fixture suite.

TruffleHog runs with `--no-verification --no-update`. detect-secrets runs with `--no-verify`. Gitleaks masks report values. The GitGuardian CLI relies on its API and is outside the offline run. [TruffleHog](https://github.com/trufflesecurity/trufflehog) · [GitGuardian CLI](https://github.com/GitGuardian/ggshield)

Sampled RSS adds the runner process and live descendants at each observation. Short-lived peaks can be missed. Throughput is omitted when scanning cannot finish under its limits.

## Defensive review

The work concentrates on this tool's own code and synthetic fixtures. Key controls exercised include malformed patch bounds, sanitized Git reads, staged ignore snapshots, exact hook ownership, frozen library search paths, a bounded editor subprocess and local-only scanning. [Threat model](THREAT_MODEL.md)

## Supply chain

The published Python package uses Trusted Publishing with OIDC. Workflows use pinned Actions, scoped permissions and a protected PyPI environment. The native and editor workflows build and test without Marketplace or registry publication. Scorecard can generate a review artifact. Native provenance and verification must be observed on a hosted build before making claims about it. No SLSA level is certified here.

## Windows x64 results

Windows 11 build 26300, Intel family 6 model 165 with 20 logical CPUs, CPython 3.14.10 and Git 2.56.0.windows.4. The five-repetition Python harness measured a 120 KB median of **510.26 ms on 2.0.1** and **473.00 ms on 2.1.0**, a 7.3% reduction. The 2.1.0 p95 was 474.86 ms. The earlier v1 median of 429 ms came from a separate run and remains below the current result. Startup medians were 176.58 and 185.17 ms. Median peak traced Python allocation was approximately 6.82 and 6.83 MB. The measurements did not show a startup or memory improvement.

| Scenario | Median (ms) | p95 (ms) | Sampled peak RSS (MiB) | MiB/s | Exit |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10 KB | 475.25 | 513.84 | 59.37 | 0.020 | 0 |
| 100 KB | 543.80 | 611.74 | 51.94 | 0.175 | 0 |
| 1 MB | 767.10 | 783.95 | 60.14 | 1.243 | 0 |
| 10 MB | 4,501.99 | 4,935.93 | 59.62 | 2.118 | 0 |
| 100 MB | 5,670.17 | 5,766.63 | 60.51 | — | 2 |
| Many files | 628.96 | 706.11 | 59.51 | 0.182 | 0 |
| Large blob | 418.04 | 469.25 | 59.33 | — | 2 |
| Partial staging | 526.51 | 538.70 | 60.31 | 0.217 | 0 |
| Unicode | 482.49 | 483.90 | 58.03 | 0.198 | 0 |
| Binary | 444.95 | 468.13 | 57.90 | — | 2 |

The 100 MB and 2 MB blob fixtures exercise the aggregate and per-blob limits. Binary input yields the same incomplete state. No throughput is attributed to incomplete scans.

### Offline scanner comparison

Each trial used the same 16 files, with nine known-positive fixtures and seven negatives. The fixture suite includes formats outside the Ghost Guard rule set and plausible high-entropy identifiers. Each tool used its default detectors and the repository or file entry point closest to the scenario. Results are per file, not per match. This small corpus is not a general ranking.

| Tool | TP / FP / FN / TN | Precision | Recall | F1 | Median (ms) | Sampled peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Ghost Guard 2.1.0 | 6 / 1 / 3 / 6 | 85.7% | 66.7% | 0.750 | 440.26 | 59.54 |
| Gitleaks 8.30.1 | 4 / 0 / 5 / 7 | 100% | 44.4% | 0.615 | 661.87 | 70.89 |
| TruffleHog 3.100.1 | 4 / 0 / 5 / 7 | 100% | 44.4% | 0.615 | 3,234.81 | 245.89 |
| detect-secrets 1.5.0 | 8 / 2 / 1 / 5 | 80.0% | 88.9% | 0.842 | 1,480.07 | 766.83 |
| GitGuardian CLI | API needed | — | — | — | — | — |

Ghost Guard and Gitleaks have executable-based integration paths. The release digests for the Gitleaks and TruffleHog test executables were checked before execution. detect-secrets was installed into the isolated QA environment. TruffleHog supports distinct repository and filesystem modes. detect-secrets offers a baseline workflow. The commands used in this comparison are recorded in `benchmarks/scenarios.py`. [Gitleaks documentation](https://github.com/gitleaks/gitleaks) · [TruffleHog documentation](https://github.com/trufflesecurity/trufflehog) · [detect-secrets documentation](https://github.com/Yelp/detect-secrets)

### Tests and tools

- The Windows CPython 3.14 coverage run passed **164 tests**, with **97.73% combined statement and branch coverage**. This includes frozen-launcher contracts, Unicode properties, 400 seeded malformed inputs and existing hook tests. The three selected defensive mutants were killed. This is targeted mutation evidence.
- The native Windows x64 smoke passed for version, help, init, config, doctor, install, status, staged scan, real hook blocking, local review, approved commit and uninstall. Paths contained spaces and Python was absent from the child PATH.
- The final Windows test count was 164 for each of CPython 3.10.22, 3.11.18, 3.12.16, 3.13.18, 3.14.10 and 3.15.2. The Windows one-file executable's `--version` cold-process sample had a median of 1,051.35 ms and p95 of 1,065.79 ms over five launches. It extracts its bundled runtime per launch.
- Ruff, strict mypy, Bandit, Actionlint and the documentation link check passed. pip-audit found no known vulnerabilities in the audited development environment. An advisory in the extension's packaging toolchain was addressed by pinning a corrected minimatch version. The rerun of npm audit reported zero vulnerabilities.
- Two extension unit tests and the native CLI adapter smoke passed. VS Code installed and listed the VSIX as `nyx-0xff.ghost-guard@2.1.0` in an isolated profile. The site rendered in Portuguese and English at desktop and mobile widths, and passed eight automated axe checks across light and dark themes. Automated checks do not certify WCAG conformance.
- Wheel and sdist passed Twine and the offline install verifier. pipx and uv tool installed and launched the local wheel without reaching a package index. WinGet validated the manifest and reported that its Git dependency was outside this validation. The Scoop manifest matched its published JSON schema. The Homebrew formula is a candidate; no brew test ran on this host. The package in the public PyPI and GitHub channels remains 2.0.1.

See [follow-up validation](ASCENSION_VALIDATION.md) for the published 2.1.0 and the 2.1.1 candidate.

## Acceptance at the initial local review

**80/100 for the locally evidenced candidate.** Unrun platforms, pending publication and limits of the evaluation reduce the score.

| Criterion | Score | Basis and gap |
| --- | ---: | --- |
| Architecture and maintenance | 9/10 | Thin integrations reuse the scanner and contract. Hosted cross-platform validation remains. |
| Security and privacy | 13/15 | Defensive checks, bounded parser and workspace trust were exercised. The review is internal and native hosted provenance remains pending. |
| Precision and reliability | 12/15 | Integration regressions and fail-closed limits pass. The observed offline comparison has false positives and false negatives. |
| Tests and code quality | 13/15 | Coverage gate, strict typing, 164 tests and three mutants pass. Branch and fault coverage remain below 100%. |
| Performance | 7/10 | Same-host 120 KB improvement and measured budgets. The original v1 median still leads, and startup and memory did not improve. |
| Multiplatform compatibility | 6/10 | Current native smoke is Windows x64. Other native targets are prepared for CI. |
| Distribution and supply chain | 8/10 | Wheel, sdist, ZIP, hashes and SBOM were validated. Marketplace, registry approval and native build attestations remain external. |
| CI/CD and automation | 4/5 | Workflow syntax and local checks passed. CI for this exact candidate has not run on GitHub. |
| Documentation and experience | 4/5 | Bilingual site, CLI and operator guides were checked locally. Hosting and broader accessibility testing remain. |
| Open-source governance | 4/5 | MIT, attribution, compatibility, disclosure and dependency policies are present. Hosted Scorecard evidence is pending. |
