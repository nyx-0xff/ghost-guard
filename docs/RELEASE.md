# Distribution and maintenance

The distribution is `ghost-guard`, the import package is `ghost_guard`, and the command is `ghost-guard`. The release version comes from the literal `__version__` in `src/ghost_guard/__init__.py`. A tag must match `v<VERSION>`. A major version indicates an incompatible CLI, policy or output change. Maintain the versioned report and configuration contracts independently.

## Local release verification

1. Review the source revision, changes since the previous tag, changelog, threat model, bilingual guides and regression tests. Inspect unresolved release blockers in the engineering report. Confirm that all matrix jobs pass on the exact release commit.
2. In a fresh checkout and a new virtual environment, run the commands in [CONTRIBUTING.md](../CONTRIBUTING.md). For build isolation with predownloaded wheels, set `PIP_NO_INDEX=1` and `PIP_FIND_LINKS` to a trusted wheelhouse that contains the pinned backend.
3. Build from a directory with a fresh `dist/`. The default builder creates the sdist, then builds the wheel from that sdist. Check the files before distributing them.

```sh
python -m build
python -m twine check --strict dist/ghost_guard-2.0.0.tar.gz dist/ghost_guard-2.0.0-py3-none-any.whl
python tools/verify_dist.py --tag v2.0.0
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

On 2026-12-09 the [public PyPI project endpoint](https://pypi.org/pypi/ghost-guard/json) returned HTTP 404. This establishes the absence of a visible project at that time. PyPI can still reserve or prohibit a name. Recheck availability at release time. Package installation for development uses a reviewed checkout or a verified local wheel.

The [prepared workflow](publish.yml.example) is outside the Actions workflow directory. When the owner authorizes publication, configure a pending PyPI trusted publisher with owner `nyx-0xff`, repository `ghost-guard`, workflow filename `publish.yml` and environment `pypi`. Configure the matching GitHub environment with required reviewers and protection for release tags. Restrict tag creation and updates to maintainers. Review and activate the template at `.github/workflows/publish.yml` before tagging. After validating the release commit and matrix, dispatch the workflow against the approved immutable release tag and approve the deployment for that run.

The build job receives read-only repository access. Only the deployment job can request an OIDC token. It downloads the two distribution files from the same run and uses PyPA's publishing action with attestations. A private key, personal API token and checked-out project code are unnecessary in that job. After publication, compare the PyPI hashes and provenance with the reviewed build. Record the artifact digests in the release notes. [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) · [Attestations](https://docs.pypi.org/attestations/producing-attestations/)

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
