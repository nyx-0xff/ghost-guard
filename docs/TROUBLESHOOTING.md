# Troubleshooting

- **Exit 2.** Run `ghost-guard doctor` or inspect `ghost-guard scan --format json`. Repair an invalid or concurrently modified index, or resolve the listed size, binary or encoding limitation.
- **Existing hook.** Check `ghost-guard status`. Preserve a foreign launcher and integrate through the existing hook manager. For a known older Ghost Guard hook, back it up before installing the current launcher.
- **Missing CLI in VS Code.** Install Ghost Guard outside the workspace and restart the editor if PATH changed. Set an absolute executable path in the computer's user settings if needed.
- **Opaque file location.** Follow the local lookup procedure. [Path guide](PATHS.md)
- **Version mismatch.** Compare `ghost-guard --version` with `python -m ghost_guard --version`. Different Python environments and an older standalone executable can expose commands with the same name.
- **PyPI install failure.** Use the published distribution name `nyx-ghost-guard`. GitHub release files can also be installed offline after hash verification. [Installation](INSTALLATION.md)

In issue reports, include only platform, version, commands and sanitized output. Follow the private channel in the security policy for vulnerability reports. [Security policy](../SECURITY.md)
