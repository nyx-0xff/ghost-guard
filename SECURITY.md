# Reporting a vulnerability

If a credential has reached a commit or a log, revoke or rotate it with its issuer and review access records. Removing text from the latest commit alone cannot revoke a credential.

Use the repository’s **Security → Report a vulnerability** option when it is available. If the private reporting button is unavailable, open an issue asking the maintainer for a private contact channel. Include only version information in that public request. Submit a minimal synthetic reproduction, affected versions and observed impact through the private channel. Keep real credentials, project paths, private source and raw diffs out of reports.

The maintainer triages reports against the current development branch. Fixes target the current release line. Older releases receive fixes at the maintainer’s discretion. Coordination of disclosure and release timing takes place in the private report.

[GitHub security reporting](https://github.com/nyx-0xff/ghost-guard/security) · [Threat model](docs/THREAT_MODEL.md)
