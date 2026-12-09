# Architecture

The entry point parses CLI options and loads a bounded, versioned repository configuration. The Git layer reads index metadata and blobs without exposing Git stderr. The detector consumes added lines and emits only rule IDs, safe locations, severity and guidance. Report serializers consume that public schema.

The scanner reads staged changes and the staged ignore policy concurrently. After processing, it rechecks both snapshots and reports an operational error when either changes. Candidate values are inspected in memory. Unrecognized file paths are replaced with an ordinal. Batch reads are bounded independently of the scanner's overall budget.

Hooks use exact ownership checks and point to the installing CLI or binary. Operations preserve foreign launchers. Native builds bundle the same Python modules through PyInstaller. The VS Code extension runs the installed scanner on demand and validates its public JSON without reading files for detection. The static site and install manifests contain documentation and release metadata only.

Gemini runs under a separate, explicitly authorized advice command. It receives aggregate change categories and rule counts. Local scan results determine the exit code.
