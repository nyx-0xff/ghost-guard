# Distribution and maintenance

The distribution is `nyx-ghost-guard`, the import package is `ghost_guard`, and the command is `ghost-guard`. The release version comes from the literal `__version__` in `src/ghost_guard/__init__.py`. A tag must match `v<VERSION>`. A major version indicates an incompatible CLI, policy or output change. Maintain the versioned report and configuration contracts independently.

## Local release verification

1. Review the source revision, changes since the previous tag, changelog, threat model, bilingual guides and regression tests. Inspect unresolved release blockers in the engineering report. Confirm that all matrix jobs pass on the exact release commit.
2. In a fresh checkout and a new virtual environment, run the commands in [CONTRIBUTING.md](../CONTRIBUTING.md). For build isolation with predownloaded wheels, set `PIP_NO_INDEX=1` and `PIP_FIND_LINKS` to a trusted wheelhouse that contains the pinned backend.
3. Build from a directory with a fresh `dist/`. The default builder creates the sdist, then builds the wheel from that sdist. Check the files before distributing them.

```sh
python -m build
python -m twine check --strict dist/nyx_ghost_guard-2.1.1.tar.gz dist/nyx_ghost_guard-2.1.1-py3-none-any.whl
python tools/verify_dist.py --tag v2.1.1
```

The verifier reads the wheel RECORD, recomputes every SHA-256 digest and size, validates project metadata and the license, checks the sdist inventory and installs the wheel offline in an empty environment. It exercises both entry points and runs clean and blocked scans in a disposable repository. It writes `dist/SHA256SUMS`. Each digest identifies the specific build just checked. To compare against the trusted release record, use `sha256sum -c SHA256SUMS` from the distribution directory or `Get-FileHash -Algorithm SHA256 <file>` in PowerShell.

To check wheel reproducibility for a reviewed revision, build twice from that revision with the same pinned backend and commit timestamp. On PowerShell:

```powershell
$env:SOURCE_DATE_EPOCH = (git log -1 --format=%ct).Trim()
python -m build --wheel --outdir dist/check-a
python -m build --wheel --outdir dist/check-b
Get-FileHash -Algorithm SHA256 dist/check-a/*.whl, dist/check-b/*.whl
```

The wheel digests should match. This procedure verifies reproducibility on the host used for both builds. The main release verifier checks the sdist inventory and integrity separately.

## Trusted Publishing

For native deliverables, run the [native workflow](../.github/workflows/native.yml) from the reviewed main revision after authorization. Publish only archives whose runtime verification passed. Match the archived binary and SBOM against their SHA-256 manifest, then verify each subject using the expected source commit and workflow.

When macOS capacity interrupts validation, the `macos_only` dispatch input runs just Intel and Apple Silicon on the selected branch. This diagnostic mode skips signing. The release workflow requires a successful full six-target build on main for attestation.

```sh
gh attestation verify <archive-or-sbom> --repo nyx-0xff/ghost-guard \
  --signer-workflow nyx-0xff/ghost-guard/.github/workflows/native.yml \
  --source-ref refs/heads/main --source-digest <full-commit-sha> --deny-self-hosted-runners
```

Generate registry candidates with `tools/render_channels.py --version <release> --windows-zip <x64-zip> --windows-arm64-zip <arm64-zip> --sdist <sdist> --output <output>`. Include ARM64 when its archive has a stable public release URL. Validate the version directory with `winget validate --manifest <version-directory>`. Scoop uses the same Windows archive digests. Validate the generated JSON against the Scoop app schema before submitting. Test the Homebrew formula in a tap on macOS with `brew install --build-from-source <tap>/ghost-guard` and `brew test <tap>/ghost-guard`. Registry reviews are separate from GitHub Release publication.

The [VS Code extension](../editors/vscode/README.md) requires a verified VSIX, ownership of the `nyx-0xff` Marketplace publisher, and a separate publication authorization. Test the VSIX against the installed CLI in a trusted local workspace before submitting it.

For a version with only an x64 ZIP publicly available, omit `--windows-arm64-zip` from the generator. Re-check the manifest against the published URL and SHA-256. Use the version directory under `winget/manifests` for the [WinGet submission](https://learn.microsoft.com/en-us/windows/package-manager/package/repository). For [Scoop Main](https://github.com/ScoopInstaller/.github/blob/main/.github/CONTRIBUTING.md), search for an existing package request and obtain maintainer approval of the issue before proposing the manifest. For Homebrew alone, provide only `--version`, `--sdist` and `--output`. The [Homebrew check](../.github/workflows/channels.yml) installs from a local tap on the hosted runner.

PyPI declined the name `ghost-guard` under its name-similarity policy. A maintainer registered a pending publisher for `nyx-ghost-guard`. The GitHub v2.0.0 release retains its original package metadata. Install 2.0.1 or newer for the PyPI distribution.

Configure the PyPI trusted publisher with project `nyx-ghost-guard`, owner `nyx-0xff`, repository `ghost-guard`, workflow filename `publish.yml`, and environment `pypi`. Restrict that GitHub environment to `main` and require a reviewer. Restrict tag creation and updates to maintainers. After the tag passes CI and its verified wheel and source archive are available in its GitHub Release, dispatch the workflow from `main` with the tag, full commit SHA, and successful CI run ID. Approve the deployment for that run. [Publishing workflow](../.github/workflows/publish.yml)

The verification job receives read-only repository and Actions access. It checks the tag and CI run, downloads the two GitHub Release assets, verifies their hashes and installs the wheel in an isolated environment. Only the deployment job can request an OIDC token. It consumes the verified files from the same run and uses PyPA's publishing action with attestations. After publication, compare the PyPI hashes and provenance with the reviewed build. Record the artifact digests in the release notes. [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) · [Attestations](https://docs.pypi.org/attestations/producing-attestations/)

## Software inventory

| Use | Components | Distribution |
| --- | --- | --- |
| Runtime | Python standard library, system Git | Zero third-party Python runtime requirements. Git is a separately installed executable. |
| Build | Setuptools (MIT), build frontend (MIT), wheel (MIT) | Build requirements are isolated from runtime. The backend is pinned in `pyproject.toml`. |
| Tests and quality | pytest, jsonschema, Coverage.py, Ruff, mypy, Bandit, pre-commit | Optional tools. The maintained direct versions appear in the `test` and `dev` extras. |
| Distribution checks | Twine, pip-audit | Maintainer-only. No network dependency for scanner tests. |

The verifier writes a CycloneDX 1.6 application inventory to `dist/sbom.cdx.json` with the wheel digest and MIT license after checking the wheel declares zero default Python dependencies. The interpreter and Git are prerequisites supplied by the host. For an inventory of that environment, run `python -m pip inspect --local` inside the clean release environment. This lists the application, Python environment, installer and any installed environment tooling. Internal infrastructure details from an installation trace should stay local.

Dependabot checks pip requirements and GitHub Actions weekly. For a proposed dependency change, review its license, upstream owner, release notes, supported Python versions and advisory status. Re-run the complete CI matrix and clean-install checks. Direct QA pins make tool selection explicit. Transitive development versions depend on the resolver. Record their resolved versions for a release build. Update runtime inventory for changes to default dependency metadata.

GitHub Actions references are full commit SHAs verified against their upstream version tags. For an annotated tag, use its peeled commit. The CI workflow never deploys. Pull request jobs have read access to repository contents with checkout credentials persistence disabled. Review the separate deployment template when upgrading actions. [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use)

To audit an activated development environment, run `python -m pip_audit --local --skip-editable`. This maintainer operation queries a public advisory service using package identities and versions. On 2026-12-09 the [OpenSSF Scorecard endpoint](https://api.scorecard.dev/projects/github.com/nyx-0xff/ghost-guard) returned HTTP 404. Maintainers can request or run a separate evaluation of a public release revision. [OpenSSF Scorecard](https://scorecard.dev/)
