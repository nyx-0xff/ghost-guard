import { execFile } from "node:child_process";
import { access, lstat, realpath } from "node:fs/promises";
import { constants } from "node:fs";
import { delimiter, isAbsolute, join, relative, sep } from "node:path";

export function isWithin(root: string, entry: string): boolean {
  const path = relative(root, entry);
  return path === "" || (!isAbsolute(path) && path !== ".." && !path.startsWith(".." + sep));
}

async function resolveExecutable(root: string, explicit: string): Promise<string> {
  if (explicit && !isAbsolute(explicit)) {
    throw new Error("Set an absolute path to the installed Ghost Guard executable.");
  }
  const executable = process.platform === "win32" ? "ghost-guard.exe" : "ghost-guard";
  const candidates = explicit ? [explicit] : (process.env.PATH ?? "").split(delimiter)
    .filter(isAbsolute).map((directory) => join(directory, executable));
  const workspace = await realpath(root);
  for (const candidate of candidates) {
    try {
      const resolved = await realpath(candidate);
      if (isWithin(workspace, resolved) || (process.platform === "win32" && !/\.exe$/i.test(resolved))) {
        continue;
      }
      await access(resolved, constants.X_OK);
      return resolved;
    } catch {
      // Try the next installed candidate. Raw filesystem errors stay private.
    }
  }
  throw new Error("Ghost Guard was not found outside this workspace. Install the CLI first.");
}

export async function runScanner(root: string, explicit: string, command: "scan" | "status"): Promise<string> {
  // Do not let the CLI discover and inspect a parent repository outside the workspace.
  const marker = await lstat(join(root, ".git")).catch(() => undefined);
  if (!marker || (!marker.isDirectory() && !marker.isFile())) {
    throw new Error("Open a Git worktree root to use Ghost Guard.");
  }
  const executable = await resolveExecutable(root, explicit);
  const vars = new Set([
    "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE",
    "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "XDG_CONFIG_HOME",
  ]);
  const env = Object.fromEntries(Object.entries(process.env).filter(([key]) => vars.has(key.toUpperCase())));
  return new Promise((resolve, reject) => {
    execFile(executable, [command, "--format", "json"], {
      cwd: root, env, shell: false, windowsHide: true, encoding: "utf8",
      maxBuffer: 2 * 1024 * 1024, timeout: 65_000,
    }, (error, stdout) => {
      if (error && error.code !== 1 && error.code !== 2) {
        reject(new Error("Ghost Guard could not complete the local scan."));
      } else {
        resolve(stdout);
      }
    });
  });
}
