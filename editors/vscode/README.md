# Ghost Guard for VS Code

Open the Git worktree root as a trusted local workspace and run **Ghost Guard: Scan Git Index**. Results appear under **Source Control → Ghost Guard** and supported paths get diagnostics in the editor. The line number refers to the staged file. It can differ from the working copy when changes are partially staged.

Install the Ghost Guard CLI first. The extension searches absolute entries on your system PATH. You can also set `ghostGuard.executable` to the absolute path of an installed binary outside the workspace. **Ghost Guard: Check Hook Status** shows whether the native pre-commit hook is installed. The display severity setting only filters editor findings.

Opaque positions stay in the results panel. Follow the local lookup instructions to identify those files. The extension runs the offline CLI and does not send source to a service. [Path guide](https://github.com/nyx-0xff/ghost-guard/blob/main/docs/PATHS.md)

Install a local VSIX using `code --install-extension <file.vsix>` or **Extensions: Install from VSIX**. [Ghost Guard](https://github.com/nyx-0xff/ghost-guard)

## Maintainer build

From this directory, run `npm ci --ignore-scripts`, `npm test` and `npm exec -- vsce package --no-dependencies`. Use an absolute path to a verified CLI with `node tests/cli-smoke.cjs <ghost-guard-executable>`. Pin the SHA-256 of the tested VSIX in the release notes. Publishing requires access to the `nyx-0xff` Marketplace publisher and maintainer authorization.
