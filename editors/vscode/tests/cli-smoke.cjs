const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { mkdirSync, mkdtempSync, realpathSync, rmSync, writeFileSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { join, resolve } = require("node:path");
const { isWithin, runScanner } = require("../dist/scanner");
const { parseReport } = require("../dist/report");

async function main() {
  const executable = resolve(process.argv[2]);
  const parent = realpathSync(tmpdir());
  const root = mkdtempSync(join(parent, "ghost guard editor "));
  try {
    execFileSync("git", ["init", "-q"], { cwd: root });
    assert.equal(parseReport(await runScanner(root, executable, "scan")).state, "clean");
    const token = "ghp_" + "Z".repeat(36);
    writeFileSync(join(root, "file.txt"), token + "\n");
    execFileSync("git", ["add", "--", "file.txt"], { cwd: root });
    const result = await runScanner(root, executable, "scan");
    assert.ok(!result.includes(token));
    assert.deepEqual(parseReport(result).findings, [
      { path: "file.txt", line: 1, rule: "github_token", severity: "high" }
    ]);
    await assert.rejects(runScanner(root, join(root, "ghost-guard"), "scan"));
    const nested = join(root, "nested");
    mkdirSync(nested);
    await assert.rejects(runScanner(nested, executable, "scan"), /worktree root/);
    console.log("Editor scanner adapter verified against the native CLI.");
  } finally {
    if (realpathSync(root) === root && root !== parent && isWithin(parent, root)) {
      rmSync(root, { recursive: true, force: true });
    }
  }
}

main().catch((error) => { console.error(error.message); process.exitCode = 1; });
