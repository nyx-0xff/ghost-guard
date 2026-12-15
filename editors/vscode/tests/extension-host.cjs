const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { writeFileSync } = require("node:fs");
const { isAbsolute, join } = require("node:path");
const vscode = require("vscode");

exports.run = async () => {
  const root = vscode.workspace.workspaceFolders?.[0]?.uri;
  const cli = process.env.GHOST_GUARD_TEST_CLI;
  const evidence = process.env.GHOST_GUARD_TEST_RESULT;
  assert.ok(root?.scheme === "file" && cli && isAbsolute(cli) && evidence && isAbsolute(evidence));
  assert.equal(vscode.workspace.isTrusted, true);
  const settings = vscode.workspace.getConfiguration("ghostGuard");
  await settings.update("executable", cli, vscode.ConfigurationTarget.Global);
  const file = vscode.Uri.file(join(root.fsPath, "file.txt"));
  const diagnostic = () => vscode.languages.getDiagnostics(file)
    .filter((item) => item.source === "Ghost Guard (Git index)");
  const env = Object.fromEntries(Object.entries(process.env).filter(([name]) => !/^GIT_/i.test(name)));
  const stage = (synthetic) => {
    writeFileSync(file.fsPath, synthetic, "utf8");
    execFileSync("git", ["add", "--", "file.txt"], { cwd: root.fsPath, env });
  };

  const token = "ghp_" + "V".repeat(36);
  stage("synthetic fixture\n" + token + "\n");
  await vscode.commands.executeCommand("ghostGuard.scan");
  const alerts = diagnostic();
  assert.equal(alerts.length, 1);
  assert.equal(alerts[0].code, "github_token");
  assert.equal(alerts[0].range.start.line, 1);
  assert.equal(alerts[0].severity, vscode.DiagnosticSeverity.Error);
  assert.ok(!alerts[0].message.includes(token));

  stage("synthetic clean fixture\n");
  await vscode.commands.executeCommand("ghostGuard.scan");
  assert.equal(diagnostic().length, 0);
  writeFileSync(evidence, "VS Code host verified findings, staged line, privacy and diagnostic cleanup.\n", { flag: "wx" });
};
