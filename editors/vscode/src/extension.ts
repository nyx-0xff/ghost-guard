import { realpath } from "node:fs/promises";
import { resolve } from "node:path";
import * as vscode from "vscode";

import { Finding, isLocalPath, parseReport } from "./report";
import { isWithin, runScanner } from "./scanner";

class Results implements vscode.TreeDataProvider<Finding> {
  private readonly change = new vscode.EventEmitter<void>();
  readonly onDidChangeTreeData = this.change.event;
  private findings: Finding[] = [];

  replace(findings: Finding[]): void {
    this.findings = findings;
    this.change.fire();
  }

  getChildren(): Finding[] { return this.findings; }
  getTreeItem(finding: Finding): vscode.TreeItem {
    const item = new vscode.TreeItem(finding.rule);
    item.description = `${finding.path} · staged line ${finding.line}`;
    item.tooltip = "Review the staged value locally and remove or rotate exposed credentials.";
    item.iconPath = new vscode.ThemeIcon(finding.severity === "high" ? "error" : "warning");
    return item;
  }
  dispose(): void { this.change.dispose(); }
}

async function folder(): Promise<vscode.WorkspaceFolder | undefined> {
  if (!vscode.workspace.isTrusted) {
    void vscode.window.showInformationMessage("Ghost Guard requires a trusted workspace.");
    return undefined;
  }
  const folders = vscode.workspace.workspaceFolders?.filter((entry) => entry.uri.scheme === "file") ?? [];
  const active = vscode.window.activeTextEditor?.document.uri;
  const current = active && vscode.workspace.getWorkspaceFolder(active);
  if (current && current.uri.scheme === "file") return current;
  if (folders.length === 1) return folders[0];
  return vscode.window.showWorkspaceFolderPick();
}

async function addDiagnostics(
  rootUri: vscode.Uri, findings: Finding[], collection: vscode.DiagnosticCollection,
): Promise<void> {
  const root = await realpath(rootUri.fsPath);
  const byFile = new Map<string, vscode.Diagnostic[]>();
  for (const item of findings) {
    if (!isLocalPath(item.path) || item.line > 1_000_000) continue;
    const local = resolve(root, item.path);
    try {
      if (!isWithin(root, await realpath(local))) continue;
    } catch {
      continue;
    }
    const uri = vscode.Uri.file(local);
    const editor = vscode.workspace.textDocuments.find((doc) => doc.uri.toString() === uri.toString());
    if (editor?.isDirty) continue;
    const line = item.line - 1;
    const diagnostic = new vscode.Diagnostic(
      new vscode.Range(line, 0, line, 1),
      "Inspect the staged line and replace exposed credentials with a secret reference.",
      item.severity === "high" ? vscode.DiagnosticSeverity.Error : vscode.DiagnosticSeverity.Warning,
    );
    diagnostic.source = "Ghost Guard (Git index)";
    diagnostic.code = item.rule;
    const entries = byFile.get(local) ?? [];
    entries.push(diagnostic);
    byFile.set(local, entries);
  }
  for (const [path, entries] of byFile) collection.set(vscode.Uri.file(path), entries);
}

export function activate(context: vscode.ExtensionContext): void {
  const results = new Results();
  const diagnostics = vscode.languages.createDiagnosticCollection("ghost-guard");
  const view = vscode.window.createTreeView("ghostGuard.results", { treeDataProvider: results });
  const status = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left);
  status.text = "$(shield) Ghost Guard";
  status.command = "ghostGuard.scan";
  status.tooltip = "Scan the staged Git index";
  status.show();
  let scanning = false;
  const executable = () => vscode.workspace.getConfiguration("ghostGuard").get("executable", "");

  const scan = vscode.commands.registerCommand("ghostGuard.scan", async () => {
    if (scanning) return;
    const target = await folder();
    if (!target || scanning || target.uri.scheme !== "file") return;
    scanning = true;
    diagnostics.clear();
    results.replace([]);
    view.message = "Scanning the Git index…";
    try {
      const report = parseReport(await runScanner(target.uri.fsPath, executable(), "scan"));
      const highOnly = vscode.workspace.getConfiguration("ghostGuard").get<string>("minimumSeverity", "medium") === "high";
      const visible = report.findings.filter((finding) => !highOnly || finding.severity === "high");
      const summary = `${report.state} · ${report.findings.length} findings · ${report.skipped} skipped`;
      view.message = summary;
      status.text = `$(shield) Ghost Guard · ${report.state}`;
      results.replace(visible);
      await addDiagnostics(target.uri, visible, diagnostics);
    } catch {
      view.message = "Scan unavailable. Check the Ghost Guard CLI installation and Git repository.";
      status.text = "$(warning) Ghost Guard";
    } finally {
      scanning = false;
    }
  });

  const hookStatus = vscode.commands.registerCommand("ghostGuard.hookStatus", async () => {
    const target = await folder();
    if (!target || target.uri.scheme !== "file") return;
    try {
      const data = JSON.parse(await runScanner(target.uri.fsPath, executable(), "status")) as { messages?: unknown[] };
      const message = data.messages?.find((item) => typeof item === "string" &&
        /^Native hook: (?:installed|absent|inactive|foreign)$/.test(item));
      void vscode.window.showInformationMessage(typeof message === "string" ? message : "Hook status unavailable.");
    } catch {
      void vscode.window.showWarningMessage("Hook status unavailable. Check the Ghost Guard CLI and Git repository.");
    }
  });
  context.subscriptions.push(results, diagnostics, view, scan, hookStatus, status);
}
