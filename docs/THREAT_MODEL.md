# Ghost Guard threat model

## Native and editor entry points

Native launchers pass the scanner command directly to the frozen executable. The Windows entry resets the bundle-specific DLL search directory before launching system Git. The explicit POSIX commit path restores the pre-bundle library search value. Installation keeps exact hook ownership and creates a wrapper that starts an independent frozen process. The executable must remain at a trusted, stable path.

The editor extension requires VS Code Workspace Trust. It resolves the configured executable outside the workspace, uses an argument vector and a limited environment, and constrains how long and how much output the subprocess may produce. Reports are screened for supported rule IDs, safe locations and positive line numbers. Diagnostics are not attached to paths that resolve through a symlink outside the workspace. Editor locations represent the staged index, so unstaged edits can shift the matching working-file line. The extension does not install hooks or use Gemini.

Independent index reads can be interleaved with another Git process. The scanner compares both snapshots at the end and fails closed on a detected change. A writer that changes and restores a snapshot between the sampled reads remains outside that detection guarantee.

Ghost Guard helps a developer inspect the index of a local Git worktree before a commit. The protected assets are staged source, credentials, the Gemini key, repository metadata, the Git index and existing hooks. A developer or CI operator controls the decision to run the scanner and the destination of any report.

## Trust boundaries

| Boundary | Assumption and exposure |
| --- | --- |
| Operating system and tool installation | The Python interpreter, installed Ghost Guard code, Git executable, CA store, executable search path and Git administrative directory belong to a trusted operator. A source-installed hook depends on the integrity of its checkout. Install a wheel in a dedicated environment when checking contributed code. |
| Repository input | Staged lines, filenames, symlink targets and configuration can contain secrets, control characters, misleading instructions or malformed data. Reading staged objects avoids executing contributed source and keeps unstaged edits out of scan results. |
| Git hooks and local processes | Other programs may install or edit a hook. A real, explicitly requested Git commit runs the user's configured hooks, signing tools and normal Git behavior. The operator controls those programs and any network activity they initiate. |
| Reports | Report consumers receive local rule IDs, severity, locations, skipped-entry reasons, counts, execution time and static remediation. Sensitive source lines and token fragments stay out of the finding model. Treat reports as project metadata when deciding where to store them. |
| VS Code and native packages | A trusted local worktree and verified installed executable are prerequisites. The editor refuses implicit parent-repository discovery and accepts only fixed report fields. The native archive SHA-256 identifies the bytes for a platform. A signed build attestation additionally binds an artifact to a workflow and source revision when available. |
| Remote advice | Only a network-enabled review or commit draft contacts Gemini. An allowed request reveals change volume, coarse change categories and rule counts, along with the account and network metadata necessary to make the request. Review whether these aggregates may leave the organization before opting in. |

## Risks and controls

| Risk | Implemented control and verification |
| --- | --- |
| Exfiltration from a routine scan | The scanner reads local Git objects. Read commands use an argument vector, bound output and runtime, suppress Git diagnostic text, disable external diffs and text conversions, and prohibit protocol use and lazy object fetches. Provider import and key access occur on the opt-in path. Integration tests exercise real staged changes and unavailable objects. |
| Wrong source or location | NUL-delimited Git metadata identifies paths and object IDs. The scanner inspects added text from the staged version, handles exact renames and tracks new-file line numbers. Missing objects, invalid encodings and resource limits produce an explicit failure or incomplete state. |
| Exposure in diagnostics or reports | Static error messages and bounded metadata replace raw process output, response bodies and secret-bearing excerpts. Public locations use a fixed vocabulary and opaque staged-file ordinals for other paths. CI should use the exit code alongside the structured report. |
| Workload exhaustion | Bounds apply to changed files, object size, aggregate bytes, individual lines, findings, time and configuration size. Individually skipped entries carry reasons. Git and the host still need sufficient resources to enumerate the index and access their own object database. |
| Weakening local policy | Configuration accepts only documented fields and bounded values. Signature rules stay active when the entropy threshold changes. Exact paths in the staged `.ghostignore`, inline ignores and legacy lockfile exclusions affect coverage. Review those policy changes alongside source changes. |
| Hook loss or redirection | The native installer resolves Git's configured hooks directory, including linked worktrees. Shared external destinations, symlinks and Windows reparse points along the managed subpath are refused. Atomic publication fails if another hook owns the destination. The manager compares the entire expected executable launcher on uninstall. Native hook and framework integration are alternatives for repositories with existing tools. |
| Concurrent hook replacement | Uninstall first moves the entry into a newly created private directory, checks the moved bytes and restores an unexpected replacement without overwriting a later writer. Concurrent install and both restore paths have regression tests. |
| Prompt injection and API key exposure | Only allowlisted enums and validated integers enter the provider payload. Model IDs are fixed choices. The key comes from `GEMINI_API_KEY` and travels in a request header to a fixed HTTPS endpoint. The adapter ignores repository dotenv files, skips proxy discovery and never follows redirects. |
| Malicious or malformed provider response | The adapter caps response bytes, requires a completed structured choice and maps it to local text. The provider cannot return an executable command, raw commit subject or scanner decision. Authentication, quota, timeout and schema failures yield sanitized operational errors. Offline HTTP doubles cover these paths. |

## Recovery and residual risks

- A local hook can be bypassed. Signatures and entropy are heuristics. Previously committed history, unstaged content and secrets outside the detector formats require separate review. Rotate an exposed credential through the issuing service and remove it from the repository's history according to project policy.
- Reports reveal which rules fired, approximate locations and change volume. The application holds unredacted input in process memory during analysis. An OS debugger, dump, swap file, malicious Git executable or another process with the same permissions can access that memory. Ghost Guard does not control those mechanisms.
- Multiple linked worktrees can share one native hooks directory. Installing or removing the native hook affects all worktrees using that directory. An edited launcher, a previous-generation hook or one pointing to a different installation is classified as foreign and preserved. Inspect it manually or adopt the framework integration.
- After an interrupted uninstall, inspect `.ghost-guard-recovery-*/pre-commit` under the active hooks directory. Before restoring anything, compare its bytes, permissions and ownership with the active hook. Preserve both if another tool has already installed a replacement. An interrupted installation can leave a private `.ghost-guard-*` temporary launcher. Coordinate hook maintenance with other administrators.
- Git directories and their trusted parents must be under the operator's control. A process that can replace directories or alter the interpreter during an operation already has equivalent local permissions. Keep the index stable while scanning and committing. Use a hook or a protected CI check to scan the actual commit workflow.
- The Gemini timeout limits network I/O waits. DNS, host TLS configuration and slow replies can affect total elapsed time. Availability, account entitlements, provider retention and billing are external to the scanner. A generic draft based on categories and counts needs an author's review for semantic accuracy.

The hook and provider safeguards can be exercised offline with `python -m pytest tests/test_hooks.py tests/test_providers.py`. The model list and structured-response contract are documented by [Google AI Studio](https://aistudio.google.com/docs/models) and the [Gemini REST API](https://aistudio.google.com/api-reference/generate-content). Git describes the shared hook execution environment in [githooks](https://git-scm.com/docs/githooks).
