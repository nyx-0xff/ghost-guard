"""Verify release metadata, archive integrity, and offline installation in a clean venv."""

import argparse
import base64
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import tarfile
import tempfile
import venv
import zipfile
from email.parser import BytesParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DISTRIBUTION = "nyx-ghost-guard"


def require(condition: bool, detail: str) -> None:
    if not condition:
        raise ValueError(detail)


def wheel_version(wheel: Path) -> str:
    with zipfile.ZipFile(wheel) as archive:
        records = [name for name in archive.namelist() if name.endswith(".dist-info/RECORD")]
        require(len(records) == 1, "Expected one wheel RECORD")
        prefix = records[0].rsplit("/", 1)[0]
        names = archive.namelist()
        require(len(names) == len(set(names)), "Duplicate wheel member")
        listed = set()
        rows = csv.reader(io.StringIO(archive.read(records[0]).decode("utf-8")))
        for name, digest, size in rows:
            require(name not in listed, "Duplicate wheel RECORD row")
            listed.add(name)
            if name == records[0]:
                require(digest == size == "", "Unexpected RECORD self hash")
                continue
            data = archive.read(name)
            hashed = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
            require(digest == "sha256=" + hashed and size == str(len(data)), "Wheel hash mismatch")
        require(listed == set(names), "Incomplete wheel RECORD")
        require(
            archive.read(prefix + "/licenses/LICENSE").splitlines()
            == (ROOT / "LICENSE").read_bytes().splitlines(),
            "MIT license mismatch",
        )
        meta = BytesParser().parsebytes(archive.read(prefix + "/METADATA"))
        require(meta["Name"] == DISTRIBUTION, "Distribution name mismatch")
        require(meta["Author"] == "nyx-0xff", "Author mismatch")
        require(meta["License-Expression"] == "MIT", "License metadata mismatch")
        require(meta["Requires-Python"] == ">=3.10", "Runtime Python mismatch")
        for item in meta.get_all("Requires-Dist", []):
            marker = item.partition(";")[2].strip()
            require(
                bool(re.search(r'(?:^| and )extra == "(?:test|dev|native)"$', marker))
                and " or " not in marker,
                "Unexpected runtime dependency or unrecognized extras marker",
            )
        return str(meta["Version"])


def smoke(wheel: Path, version: str) -> None:
    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_") and key not in {"GEMINI_API_KEY", "PYTHONPATH"}
        }
        environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        prefix = base / "isolated"
        venv.EnvBuilder(with_pip=True).create(prefix)
        scripts = prefix / ("Scripts" if os.name == "nt" else "bin")
        python = scripts / ("python.exe" if os.name == "nt" else "python")
        cli = scripts / ("ghost-guard.exe" if os.name == "nt" else "ghost-guard")
        subprocess.run(
            [python, "-I", "-m", "pip", "--isolated", "install", "--no-index", "--no-deps", wheel],
            cwd=base,
            check=True,
        )
        for command in ([cli], [python, "-I", "-m", "ghost_guard"]):
            version_text = subprocess.check_output(
                [*command, "--version"], cwd=base, env=environment, text=True
            )
            require(version in version_text.split(), "CLI version mismatch")
        repository = base / "repository with spaces"
        subprocess.run(["git", "init", "-q", repository], env=environment, check=True)
        subprocess.run([cli, "scan"], cwd=repository, env=environment, check=True)
        (repository / "demo.txt").write_text("AKIA" + "Z" * 16 + "\n", encoding="utf-8")
        subprocess.run(["git", "add", "demo.txt"], cwd=repository, env=environment, check=True)
        scan = subprocess.run([cli, "scan"], cwd=repository, env=environment, capture_output=True)
        require(scan.returncode == 1, "Installed CLI did not block synthetic finding")
        require(b"Z" * 16 not in scan.stdout + scan.stderr, "Synthetic value leaked")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    parser.add_argument("--tag", help="Require v<VERSION> to match the built distribution")
    args = parser.parse_args()
    dist = args.dist.resolve()
    wheels, sources = list(dist.glob("*.whl")), list(dist.glob("*.tar.gz"))
    require(len(wheels) == len(sources) == 1, "Expected exactly one wheel and one sdist")
    wheel, source = wheels[0], sources[0]
    version = wheel_version(wheel)
    if args.tag is not None:
        require(args.tag == "v" + version, "Tag and distribution version differ")
    prefix = DISTRIBUTION.replace("-", "_") + "-" + version
    require(wheel.name == prefix + "-py3-none-any.whl", "Unexpected wheel filename")
    require(source.name == prefix + ".tar.gz", "Unexpected sdist filename")
    with tarfile.open(source) as archive:
        names = set(archive.getnames())
        for required in ("pyproject.toml", "src/ghost_guard/cli.py", "ghost_guard.py", "LICENSE"):
            require(prefix + "/" + required in names, "Incomplete sdist")
        require(
            all(
                not re.search(r"(?:^|/)(?:\.env|\.git|__pycache__)(?:/|$)", name) for name in names
            ),
            "Unwanted sdist member",
        )
    smoke(wheel, version)
    hashes = {item.name: hashlib.sha256(item.read_bytes()).hexdigest() for item in (source, wheel)}
    lines = [hashes[name] + "  " + name for name in sorted(hashes)]
    (dist / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
    reference = f"pkg:pypi/{DISTRIBUTION}@{version}"
    bom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "name": DISTRIBUTION,
                "version": version,
                "bom-ref": reference,
                "purl": reference,
                "hashes": [{"alg": "SHA-256", "content": hashes[wheel.name]}],
                "licenses": [{"license": {"id": "MIT"}}],
            }
        },
        "dependencies": [{"ref": reference, "dependsOn": []}],
    }
    (dist / "sbom.cdx.json").write_text(json.dumps(bom, indent=2) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
