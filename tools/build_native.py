"""Build and verify a native Ghost Guard bundle on the current host."""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import zipfile
from importlib.metadata import distribution, version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def project_version() -> str:
    source = (ROOT / "src/ghost_guard/__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__ = "([0-9]+\.[0-9]+\.[0-9]+)"$', source, re.M)
    if not match:
        raise ValueError("Unable to read the distribution version.")
    return match[1]


def windows_metadata(tag: str) -> str:
    numbers = tuple(map(int, tag.split("."))) + (0,)
    return (
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={numbers!r}, prodvers={numbers!r}, "
        "mask=63, flags=0, OS=262148, fileType=1, subtype=0, date=(0, 0)), kids=["
        "StringFileInfo([StringTable('040904B0', ["
        "StringStruct('CompanyName', 'nyx-0xff'), "
        "StringStruct('ProductName', 'Ghost Guard'), "
        "StringStruct('FileDescription', 'Ghost Guard CLI'), "
        f"StringStruct('FileVersion', '{tag}'), StringStruct('ProductVersion', '{tag}'), "
        "StringStruct('OriginalFilename', 'ghost-guard.exe')])]), "
        "VarFileInfo([VarStruct('Translation', [1033, 1200])])])\n"
    )


def windows_icon() -> bytes:
    """Render the Ghost Guard monogram as a Windows icon."""
    size = 64
    glyph = ("01110", "10001", "10000", "10111", "10001", "10001", "01110")
    foreground = bytes((200, 235, 131, 255))
    background = bytes((25, 26, 17, 255))
    pixels = bytearray()
    for y in reversed(range(size)):
        for x in range(size):
            gx, gy = x - 9, y - 18
            mark = (
                0 <= gx < 44
                and 0 <= gy < 28
                and gx % 24 < 20
                and glyph[gy // 4][(gx % 24) // 4] == "1"
            )
            pixels.extend(foreground if mark else background)
    mask = bytes(size * (size // 8))
    bitmap = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, len(pixels), 0, 0, 0, 0)
    bitmap += pixels + mask
    header = struct.pack("<HHHBBBBHHII", 0, 1, 1, size, size, 0, 0, 1, 32, len(bitmap), 22)
    return header + bitmap


def build(work: Path, output: Path) -> None:
    from PyInstaller.archive.readers import CArchiveReader

    tag = project_version()
    host = {"Darwin": "macos", "Linux": "linux", "Windows": "windows"}[platform.system()]
    arch = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}[
        platform.machine().lower()
    ]
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onefile",
        "--noupx",
        "--noconfirm",
        "--name",
        "ghost-guard",
        "--paths",
        str(ROOT / "src"),
        "--specpath",
        str(work),
        "--workpath",
        str(work / "build"),
        "--distpath",
        str(work / "bin"),
    ]
    suffix = ".exe" if host == "windows" else ""
    if suffix:
        metadata = work / "version.txt"
        metadata.write_text(windows_metadata(tag), encoding="utf-8")
        icon = work / "ghost-guard.ico"
        icon.write_bytes(windows_icon())
        args.extend(["--version-file", str(metadata), "--icon", str(icon)])
    subprocess.run([*args, str(ROOT / "tools/native_entry.py")], cwd=ROOT, check=True)
    executable = work / "bin" / ("ghost-guard" + suffix)
    subprocess.run(
        [sys.executable, str(ROOT / "tools/verify_native.py"), str(executable), tag], check=True
    )
    staged = work / "archive"
    staged.mkdir(exist_ok=True)
    shutil.copy2(executable, staged / executable.name)
    shutil.copyfile(ROOT / "LICENSE", staged / "LICENSE")
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if not python_license.is_file():
        python_license = Path(os.__file__).with_name("LICENSE.txt")
    if not python_license.is_file():
        raise ValueError("The build interpreter does not include its Python license.")
    shutil.copyfile(python_license, staged / "PYTHON-LICENSE.txt")
    pyinstaller = distribution("pyinstaller")
    pyinstaller_license = next(
        entry for entry in pyinstaller.files or () if entry.name == "COPYING.txt"
    )
    shutil.copyfile(pyinstaller_license.locate(), staged / "PYINSTALLER-COPYING.txt")
    for notice in sorted((ROOT / "tools/native_licenses").glob("*.txt")):
        shutil.copyfile(notice, staged / notice.name)
    notices = staged / "BUILD-NOTICES.txt"
    notices.write_text(
        "Ghost Guard by nyx-0xff, MIT license.\n"
        f"Includes CPython {platform.python_version()}. See PYTHON-LICENSE.txt.\n"
        f"Bundled using PyInstaller {version('pyinstaller')} and its bootloader. "
        "See PYINSTALLER-COPYING.txt.\n",
        encoding="utf-8",
    )
    prefix = f"ghost-guard-{tag}-{host}-{arch}"
    files = sorted(staged.iterdir())
    if suffix:
        archive = output / (prefix + ".zip")
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for file in files:
                bundle.write(file, file.name)
    else:
        archive = output / (prefix + ".tar.gz")
        with tarfile.open(archive, "w:gz") as bundle:
            for file in files:
                bundle.add(file, arcname=file.name)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    bom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "metadata": {
            "properties": [
                {"name": "ghost-guard:sbom:scope", "value": "runtime and packaged binaries"}
            ],
            "component": {
                "name": "Ghost Guard",
                "version": tag,
                "type": "application",
                "hashes": [{"alg": "SHA-256", "content": digest}],
                "licenses": [{"license": {"id": "MIT"}}],
            },
        },
        "components": [
            {"name": "CPython", "version": platform.python_version(), "type": "framework"},
            {"name": "PyInstaller", "version": version("pyinstaller"), "type": "library"},
        ],
    }
    bundled = CArchiveReader(str(executable))
    for name, item in sorted(bundled.toc.items()):
        if item[-1] != "b":
            continue
        bom["components"].append(
            {
                "type": "file",
                "name": name,
                "hashes": [
                    {"alg": "SHA-256", "content": hashlib.sha256(bundled.extract(name)).hexdigest()}
                ],
            }
        )
    sbom = output / (prefix + ".cdx.json")
    sbom.write_text(json.dumps(bom, indent=2) + "\n", encoding="utf-8")
    output.joinpath(prefix + ".sha256").write_text(
        f"{digest}  {archive.name}\n{hashlib.sha256(sbom.read_bytes()).hexdigest()}  {sbom.name}\n",
        encoding="ascii",
        newline="\n",
    )
    print(f"{archive.name} {archive.stat().st_size} bytes SHA-256 {digest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    build(options.work.resolve(), options.output.resolve())
