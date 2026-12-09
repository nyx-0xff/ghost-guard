"""Only non-content metadata crosses the scanner/reporting boundary."""

from dataclasses import dataclass

_REPLACE = "Remove the value from the staged change. Rotate it if it was exposed."
RULES = {
    "aws_access_key": ("high", "AWS access key identifier.", _REPLACE),
    "github_token": ("high", "GitHub token signature.", _REPLACE),
    "github_pat": ("high", "GitHub fine-grained token signature.", _REPLACE),
    "google_api_key": ("high", "Google API key signature.", _REPLACE),
    "openai_or_stripe_key": ("high", "Service API key signature.", _REPLACE),
    "slack_token": ("high", "Slack token signature.", _REPLACE),
    "private_key": ("high", "Private key header.", _REPLACE),
    "jwt": ("high", "JSON Web Token signature.", _REPLACE),
    "high_risk_assignment": (
        "high",
        "Random-looking literal assigned to a credential field.",
        _REPLACE,
    ),
    "high_entropy_string": (
        "medium",
        "Quoted literal with high Shannon entropy.",
        "Review the literal locally and replace credentials with a secret reference.",
    ),
}


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    rule: str
    severity: str
    explanation: str
    remediation: str


@dataclass(frozen=True)
class Skipped:
    path: str
    reason: str
    incomplete: bool


@dataclass(frozen=True)
class ScanResult:
    findings: tuple[Finding, ...]
    skipped: tuple[Skipped, ...]
    files_changed: int
    lines_scanned: int
    elapsed_ms: float
    categories: tuple[str, ...] = ()

    @property
    def exit_code(self) -> int:
        if any(item.incomplete for item in self.skipped):
            return 2
        return int(bool(self.findings))

    @property
    def state(self) -> str:
        return ("clean", "blocked", "incomplete")[self.exit_code]
