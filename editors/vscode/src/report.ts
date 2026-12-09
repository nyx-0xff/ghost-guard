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

function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error("Invalid Ghost Guard report.");
  }
  return value as Record<string, unknown>;
}

export function isLocalPath(value: string): boolean {
  return value.length <= 160 && value.split("/").every(
    (part) => /^[A-Za-z0-9._-]+$/.test(part) && part !== "." && part !== "..",
  );
}

export function parseReport(text: string): Report {
  const value = object(JSON.parse(text));
  const state = value.state;
  if (value.schema_version !== 1 || !Array.isArray(value.findings) ||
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
