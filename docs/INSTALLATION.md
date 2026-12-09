# Installation

Git must be available on PATH. Install the published Python distribution with any of these commands.

```sh
python -m pip install nyx-ghost-guard
pipx install nyx-ghost-guard
uv tool install nyx-ghost-guard
ghost-guard --version
```

If this environment previously used the 2.0.0 GitHub wheel, remove the old distribution with `python -m pip uninstall ghost-guard` before installing `nyx-ghost-guard`. Both supply the same CLI and import package.

For an offline installation, download a verified wheel and run `python -m pip install --no-index --no-deps <wheel>`. Compare the wheel's SHA-256 with the release manifest. Project packages are published on [PyPI](https://pypi.org/project/nyx-ghost-guard/) and [GitHub Releases](https://github.com/nyx-0xff/ghost-guard/releases).

## Standalone builds

The native bundle includes Python. It uses the installed system Git. On Windows x64, extract the checked ZIP and place `ghost-guard.exe` in a stable directory. Run `./ghost-guard.exe --version` before installing a hook. The hook records the absolute executable path. Moving the binary after installing it requires migrating that hook.

The pipeline also defines Windows ARM64, Linux x64 and ARM64, macOS Intel and macOS Apple Silicon builds. See the [compatibility record](COMPATIBILITY.md) for systems actually exercised. WinGet, Scoop and Homebrew candidates are generated from release asset hashes. Publication to their registries requires separate maintainer action.

## VS Code

Install the CLI outside the workspace and install the VSIX from **Extensions: Install from VSIX**. Scan in a trusted workspace using **Ghost Guard: Scan Git Index**. The Source Control view shows staged findings and opaque locations. Editor line numbers describe the staged version and may differ from the working copy. [Path lookup](PATHS.md)
