export type Severity = "high" | "medium";
export interface Finding {
  path: string;
  line: number;
  rule: string;
  severity: Severity;
}
export interface Report {
  state: "clean" | "blocked" | "incomplete" | "error";
  findings: Finding[];
  skipped: number;
}

const rules = new Set([
  "aws_access_key", "github_token", "github_pat", "google_api_key", "openai_or_stripe_key",
  "slack_token", "private_key", "jwt", "high_risk_assignment", "high_entropy_string",
]);

// The corresponding CLI vocabulary is covered by the offline contract test.
const publicPaths = new Set([
  "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Cargo.lock",
  ".env", ".env.example", ".ghostignore", ".ghostguard.json", ".gitignore",
  ".github/workflows/ci.yml", "AGENTS.md", "CHANGELOG.md", "Dockerfile", "LICENSE",
  "Makefile", "README.md", "README.pt-BR.md", "SECURITY.md", "app.py", "config.py",
  "config.txt", "file.txt", "ghost_guard.py", "main.py", "package.json",
  "pyproject.toml", "requirements.txt", "setup.py", "src/app.py", "src/main.py",
  "src/index.ts",
]);

function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error("Invalid Ghost Guard report.");
  }
  return value as Record<string, unknown>;
}

export function isLocalPath(value: string): boolean {
  return publicPaths.has(value);
}

export function parseReport(text: string): Report {
  const value = object(JSON.parse(text));
  const state = value.state;
  if (value.schema_version !== 1 || value.command !== "scan" || !Array.isArray(value.findings) ||
      !Array.isArray(value.skipped) || value.findings.length > 1024 ||
      (state !== "clean" && state !== "blocked" && state !== "incomplete" && state !== "error")) {
    throw new Error("Unsupported Ghost Guard report.");
  }
  const findings = value.findings.map((item: unknown): Finding => {
    const { path, line, rule, severity } = object(item);
    if (typeof path !== "string" ||
        !(isLocalPath(path) || /^\[staged-file-\d{4}\]$/.test(path)) ||
        typeof line !== "number" || !Number.isSafeInteger(line) || line < 1 ||
        typeof rule !== "string" || !rules.has(rule) ||
        (severity !== "high" && severity !== "medium")) {
      throw new Error("Invalid Ghost Guard finding.");
    }
    return { path, line, rule, severity };
  });
  return { state, findings, skipped: value.skipped.length };
}
