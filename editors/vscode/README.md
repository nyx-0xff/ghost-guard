# Ghost Guard for VS Code

Run **Ghost Guard: Scan Git Index** in a trusted local workspace. Results appear under **Source Control → Ghost Guard** and supported paths get diagnostics in the editor. The line number refers to the staged file. It can differ from the working copy when changes are partially staged.

Install the Ghost Guard CLI first. The extension searches absolute entries on your system PATH. You can also set `ghostGuard.executable` to the absolute path of an installed binary outside the workspace. **Ghost Guard: Check Hook Status** shows whether the native pre-commit hook is installed. The display severity setting only filters editor findings.

Opaque positions stay in the results panel. Follow the local lookup instructions to identify those files. The extension runs the offline CLI and does not send source to a service. [Path guide](https://github.com/nyx-0xff/ghost-guard/blob/main/docs/PATHS.md)

Install a local VSIX using `code --install-extension <file.vsix>` or **Extensions: Install from VSIX**. [Ghost Guard](https://github.com/nyx-0xff/ghost-guard)
