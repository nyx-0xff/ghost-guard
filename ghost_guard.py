import argparse
import json
import math
import os
import re
import stat
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
DIM = "\033[90m"
BOLD = "\033[1m"
RESET = "\033[0m"

PATTERNS = [
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b")),
    ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b")),
    ("openai_or_stripe_key", re.compile(r"\b(?:sk|pk)_(?:live|test|proj)_[0-9A-Za-z\-_]{20,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[0-9A-Za-z\-]{10,48}\b")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\b")),
]

ASSIGN_RE = re.compile(
    r"""(?i)(?:api[_-]?key|secret|token|passwd|password|auth|credential|private[_-]?key)\s*[:=]\s*["']([^"'\s]{16,})["']"""
)
CANDIDATE_RE = re.compile(r"""["']([A-Za-z0-9+/=_\-]{20,})["']""")

IGNORE_FILES = {
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "Cargo.lock",
}

PLACEHOLDERS = (
    "example",
    "placeholder",
    "changeme",
    "your_",
    "seu_",
    "sua_",
    "dummy",
    "sample",
    "test_key",
    "xxxxxx",
    "000000",
    "123456",
)


@dataclass
class Finding:
    file: str
    line: int
    kind: str
    value: str
    entropy: float


def enable_ansi():
    if os.name == "nt":
        os.system("")


def load_dotenv():
    env_file = Path(".env")
    if not env_file.is_file():
        return
    for raw in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    counts = Counter(text)
    length = len(text)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def is_placeholder(val: str) -> bool:
    low = val.lower()
    if any(p in low for p in PLACEHOLDERS):
        return True
    if low.startswith(("http://", "https://", "git@", "/")):
        return True
    if re.fullmatch(r"[0-9a-f]{32,64}", low):
        return True
    return False


def mask_value(val: str) -> str:
    if len(val) <= 10:
        return "*" * len(val)
    return f"{val[:4]}...{val[-4:]}"


def run_git(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def get_repo_root() -> Path:
    res = run_git(["rev-parse", "--show-toplevel"])
    if res.returncode != 0:
        print(f"{RED}erro:{RESET} rode dentro de um repositorio git.")
        sys.exit(2)
    return Path(res.stdout.strip())


def load_ghostignore(root: Path) -> set[str]:
    ignore_path = root / ".ghostignore"
    if not ignore_path.is_file():
        return set()
    items = set()
    for line in ignore_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        clean = line.strip()
        if clean and not clean.startswith("#"):
            items.add(clean)
    return items


def parse_staged_additions() -> list[tuple[str, int, str]]:
    res = run_git(["diff", "--cached", "-U0", "--no-color"])
    if res.returncode != 0:
        return []
    additions: list[tuple[str, int, str]] = []
    current_file = ""
    current_line = 0
    for raw in res.stdout.splitlines():
        if raw.startswith("+++ b/"):
            current_file = raw[6:]
        elif raw.startswith("@@ "):
            match = re.search(r"\+(\d+)", raw)
            if match:
                current_line = int(match.group(1))
        elif raw.startswith("+") and not raw.startswith("+++"):
            additions.append((current_file, current_line, raw[1:]))
            current_line += 1
    return additions


def scan_staged(entropy_threshold: float = 4.3) -> list[Finding]:
    root = get_repo_root()
    ignored = load_ghostignore(root)
    findings: list[Finding] = []
    seen: set[tuple[str, int, str]] = set()

    for filepath, lineno, content in parse_staged_additions():
        if not filepath or Path(filepath).name in IGNORE_FILES or filepath in ignored:
            continue
        if "ghost-guard:ignore" in content:
            continue

        matched_here = False
        for kind, pattern in PATTERNS:
            for m in pattern.finditer(content):
                val = m.group(0)
                key = (filepath, lineno, val)
                if key not in seen:
                    seen.add(key)
                    findings.append(Finding(filepath, lineno, kind, val, shannon_entropy(val)))
                    matched_here = True

        if matched_here:
            continue

        for m in ASSIGN_RE.finditer(content):
            val = m.group(1)
            ent = shannon_entropy(val)
            if not is_placeholder(val) and ent >= 3.5:
                key = (filepath, lineno, val)
                if key not in seen:
                    seen.add(key)
                    findings.append(Finding(filepath, lineno, "high_risk_assignment", val, ent))

        for m in CANDIDATE_RE.finditer(content):
            val = m.group(1)
            ent = shannon_entropy(val)
            has_mix = any(c.isdigit() for c in val) and any(c.isalpha() for c in val)
            if has_mix and ent >= entropy_threshold and not is_placeholder(val):
                key = (filepath, lineno, val)
                if key not in seen:
                    seen.add(key)
                    findings.append(Finding(filepath, lineno, "high_entropy_string", val, ent))

    return findings


def call_gemini(prompt: str) -> str:
    load_dotenv()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print(f"{RED}erro:{RESET} defina GEMINI_API_KEY no ambiente ou no arquivo .env.")
        sys.exit(2)

    model = os.environ.get("GHOST_GUARD_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        print(f"{RED}erro na API ({exc.code}):{RESET} {detail[:240]}")
        sys.exit(2)
    except Exception as exc:
        print(f"{RED}erro de rede:{RESET} {exc}")
        sys.exit(2)


def get_staged_diff(max_chars: int = 12000) -> str:
    res = run_git(["diff", "--cached", "--no-color"])
    diff = res.stdout.strip()
    if not diff:
        print(f"{YELLOW}nada no stage.{RESET} rode 'git add' antes.")
        sys.exit(0)
    return diff[:max_chars]


def cmd_scan(args) -> int:
    findings = scan_staged(args.entropy)
    if not findings:
        print(f"{GREEN}[ghost-guard]{RESET} limpo - nenhum segredo detectado no stage.")
        return 0

    print(f"\n{RED}{BOLD}[ghost-guard] commit bloqueado - {len(findings)} possivel(is) vazamento(s):{RESET}\n")
    for f in findings:
        print(
            f"  {RED}x{RESET} {BOLD}{f.file}:{f.line}{RESET} "
            f"{DIM}({f.kind} | entropia {f.entropy:.2f}){RESET} -> {YELLOW}{mask_value(f.value)}{RESET}"
        )
    print(f"\n{DIM}remova o segredo ou adicione 'ghost-guard:ignore' na linha se for falso positivo.{RESET}\n")
    return 1


def cmd_review(args) -> int:
    if cmd_scan(args) != 0 and not args.force:
        return 1
    diff = get_staged_diff()
    prompt = (
        "Revise este git diff focando apenas em riscos reais de seguranca, bugs criticos "
        "ou vazamento de dados. Responda em portugues, direto ao ponto, em bullets curtos. "
        "Se estiver seguro, diga apenas 'Sem riscos criticos encontrados.'\n\n"
        f"{diff}"
    )
    print(f"{DIM}[ghost-guard] auditando diff...{RESET}\n")
    print(call_gemini(prompt))
    return 0


def cmd_commit(args) -> int:
    if cmd_scan(args) != 0:
        return 1
    diff = get_staged_diff()
    prompt = (
        "Gere exatamente uma linha de mensagem de commit no padrao Conventional Commits "
        "(feat, fix, refactor, chore, docs, sec) em portugues, minuscula, maximo 72 caracteres, "
        "sem aspas e sem crases.\n\n"
        f"{diff}"
    )
    msg = call_gemini(prompt).splitlines()[0].strip().strip("`").strip('"').strip("'")
    print(f"\n{BOLD}mensagem sugerida:{RESET} {GREEN}{msg}{RESET}")
    if args.yes:
        confirm = "s"
    else:
        confirm = input("confirmar commit? [S/n] ").strip().lower()
    if confirm in ("", "s", "sim", "y", "yes"):
        res = run_git(["commit", "--no-verify", "-m", msg])
        print(res.stdout or res.stderr)
        return res.returncode
    print(f"{DIM}commit cancelado.{RESET}")
    return 0


def cmd_install(_args) -> int:
    root = get_repo_root()
    hook_path = root / ".git" / "hooks" / "pre-commit"
    py_bin = Path(sys.executable).as_posix()
    script = Path(__file__).resolve().as_posix()
    hook_path.write_text(f'#!/bin/sh\n"{py_bin}" "{script}" scan\n', encoding="utf-8", newline="\n")
    hook_path.chmod(hook_path.stat().st_mode | stat.S_IEXEC)
    print(f"{GREEN}[ghost-guard]{RESET} hook pre-commit instalado em {hook_path}")
    return 0


def cmd_uninstall(_args) -> int:
    root = get_repo_root()
    hook_path = root / ".git" / "hooks" / "pre-commit"
    if hook_path.exists() and "ghost_guard.py" in hook_path.read_text(encoding="utf-8", errors="ignore"):
        hook_path.unlink()
        print(f"{GREEN}[ghost-guard]{RESET} hook removido.")
        return 0
    print(f"{YELLOW}[ghost-guard]{RESET} nenhum hook do ghost-guard encontrado.")
    return 0


def main() -> int:
    enable_ansi()
    parser = argparse.ArgumentParser(prog="ghost-guard")
    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan")
    p_scan.add_argument("--entropy", type=float, default=4.3)
    p_scan.set_defaults(func=cmd_scan)

    p_rev = sub.add_parser("review")
    p_rev.add_argument("--entropy", type=float, default=4.3)
    p_rev.add_argument("--force", action="store_true")
    p_rev.set_defaults(func=cmd_review)

    p_com = sub.add_parser("commit")
    p_com.add_argument("--entropy", type=float, default=4.3)
    p_com.add_argument("-y", "--yes", action="store_true")
    p_com.set_defaults(func=cmd_commit)

    p_inst = sub.add_parser("install")
    p_inst.set_defaults(func=cmd_install)

    p_uninst = sub.add_parser("uninstall")
    p_uninst.set_defaults(func=cmd_uninstall)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())