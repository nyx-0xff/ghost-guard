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

For a verified Windows ARM64 bundle, extract the ARM64 ZIP and run the same commands as for x64. On a Linux or macOS validation host, use the archive for your architecture. Run these commands from its download directory after verifying the manifest against the trusted release record.

```sh
bundle=ghost-guard-2.1.0-linux-x64
shasum -a 256 -c "$bundle.sha256"
mkdir -p ghost-guard-local
tar -xzf "$bundle.tar.gz" -C ghost-guard-local
./ghost-guard-local/ghost-guard --version
```

Set `bundle` to the filename without its extension. The example uses Linux x64. The checksum file covers the archive and its companion CycloneDX JSON. Keep them together. See the [compatibility record](COMPATIBILITY.md) for systems actually exercised. A passing hosted build may precede a public release. WinGet, Scoop and Homebrew candidates are generated from public release hashes and require separate registry review.

## VS Code

Install the CLI outside the workspace and install the VSIX from **Extensions: Install from VSIX**. Scan in a trusted workspace using **Ghost Guard: Scan Git Index**. The Source Control view shows staged findings and opaque locations. Editor line numbers describe the staged version and may differ from the working copy. [Path lookup](PATHS.md)
