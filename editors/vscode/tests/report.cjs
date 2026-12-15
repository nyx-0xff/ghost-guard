const assert = require("node:assert/strict");
const { test } = require("node:test");
const { isLocalPath, parseReport } = require("../dist/report");
const { isWithin } = require("../dist/scanner");

const envelope = (finding) => JSON.stringify({
  schema_version: 1, command: "scan", state: "blocked", skipped: [], findings: [finding]
});
const finding = { path: "src/app.py", line: 1, rule: "github_token", severity: "high" };

test("reports retain only validated metadata", () => {
  assert.deepEqual(parseReport(envelope({ ...finding, secret: "synthetic-private" })).findings, [finding]);
  assert.equal(parseReport(envelope({ ...finding, path: "[staged-file-0002]" })).findings[0].path, "[staged-file-0002]");
});

test("path traversal, URLs, arbitrary rules and invalid line numbers are rejected", () => {
  for (const path of ["../file", "/secret", "C:/secret", "https://example.invalid/x", "folder//file", "project/private-fixture.txt"]) {
    assert.equal(isLocalPath(path), false);
    assert.throws(() => parseReport(envelope({ ...finding, path })));
  }
  assert.throws(() => parseReport(envelope({ ...finding, rule: "unexpected" })));
  assert.throws(() => parseReport(envelope({ ...finding, line: 0 })));
  assert.throws(() => parseReport(envelope(finding).replace('"scan"', '"status"')));
  assert.equal(isWithin("/workspace", "/workspace/sub/file"), true);
  assert.equal(isWithin("/workspace", "/workspace2/file"), false);
});
