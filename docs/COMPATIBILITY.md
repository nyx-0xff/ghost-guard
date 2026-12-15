# Compatibility and evidence

| Component | Verified scope | Other build targets |
| --- | --- | --- |
| Published 2.0.1 Python package | CPython 3.10–3.15 on Windows, Linux and macOS Intel in the tag CI | macOS ARM and other runner architectures |
| Published 2.1.0 Python package | 15 successful tag jobs covering CPython 3.10–3.15 on Windows x64, Linux x64 and macOS Intel; clean install from PyPI | macOS ARM Python matrix |
| 2.1.0 standalone CLI | Windows x64 local and hosted; Windows ARM64, Linux x64/ARM64 and macOS Intel hosted with system Git | Apple Silicon hosted runner still queued at the last check |
| Candidate 2.1.1 | CPython 3.10–3.15, Windows and Linux x64. Standalone builds on Windows and Linux x64/ARM64 | macOS jobs queued at the last check |
| VS Code integration | VSIX installation in an isolated Windows profile, strict TypeScript, staged diagnostics and cleanup in the VS Code host, hosted CLI adapter smoke | Marketplace distribution |

Native archives are platform-specific. The Python package is pure Python and requires Git. The verified range is limited to the runtimes and revisions reported by CI. The CLI preserves its 0, 1 and 2 exit codes and JSON schema 1 within the 2.x series. A major release communicates incompatible CLI or policy changes. Only published releases receive support by default.

[2.1.0 tag tests](https://github.com/nyx-0xff/ghost-guard/actions/runs/48406288245) · [Native build and test jobs](https://github.com/nyx-0xff/ghost-guard/actions/runs/48408220544)
