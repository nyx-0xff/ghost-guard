# Compatibility and evidence

| Component | Verified scope | Other build targets |
| --- | --- | --- |
| Published 2.0.1 Python package | CPython 3.10–3.15 on Windows, Linux and macOS Intel in the tag CI | macOS ARM and other runner architectures |
| Ascension Python package | 164 tests on each CPython 3.10–3.15 on Windows x64; clean wheel install | Current-revision Linux and macOS CI |
| Ascension native CLI | Windows x64, built and exercised locally with system Git | Windows ARM64, Linux x64/ARM64, macOS Intel and Apple Silicon in the prepared workflow |
| VS Code integration | VSIX installation in an isolated Windows profile and CLI adapter smoke | Full VS Code UI integration and Marketplace distribution |

Native archives are platform-specific. The Python package is pure Python and requires Git. The verified range is limited to the runtimes and revisions reported by CI. The CLI preserves its 0, 1 and 2 exit codes and JSON schema 1 within the 2.x series. A major release communicates incompatible CLI or policy changes. Only published releases receive support by default.
