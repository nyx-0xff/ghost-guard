"""Generate registry candidates using hashes of the locally verified release assets."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from build_native import project_version

REPO = "https://github.com/nyx-0xff/ghost-guard"


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render_homebrew(output: Path, version: str, source: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    (output / "ghost-guard.rb").write_text(
        f"""class GhostGuard < Formula
  include Language::Python::Virtualenv

  desc "Offline scanner for staged Git changes"
  homepage "{REPO}"
  url "{REPO}/releases/download/v{version}/{source.name}"
  sha256 "{checksum(source)}"
  license "MIT"

  depends_on "git"
  depends_on "python@3.14"

  resource "setuptools" do
    url "https://files.pythonhosted.org/packages/70/b3/c19426f783614d625699a4b247faf628ea9ab1db228674491767b417f9e1/setuptools-84.2.1.tar.gz"
    sha256 "3ff8b3b5492a0aa66960f4419365a86b84e013070d4313e4d4a6894f5d64d6bc"
  end

  def install
    virtualenv_install_with_resources
  end

  test do
    assert_match "Ghost Guard {version}", shell_output("#{{bin}}/ghost-guard --version")
    system Formula["git"].opt_bin/"git", "init", "--quiet"
    (testpath/"file.txt").write("synthetic fixture\\n")
    system Formula["git"].opt_bin/"git", "add", "--", "file.txt"
    system bin/"ghost-guard", "scan", "--quiet"
  end
end
""",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--windows-zip", type=Path)
    parser.add_argument("--windows-arm64-zip", type=Path)
    parser.add_argument("--sdist", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--version", default=project_version())
    args = parser.parse_args()
    version = args.version
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version):
        parser.error("Expected a stable version in MAJOR.MINOR.PATCH form.")
    zip_name = f"ghost-guard-{version}-windows-x64.zip"
    source_name = f"nyx_ghost_guard-{version}.tar.gz"
    if args.sdist.name != source_name:
        parser.error("Expected the verified sdist for the selected release.")
    if args.windows_zip is None:
        if args.windows_arm64_zip:
            parser.error("Include the Windows x64 ZIP when generating Windows manifests.")
        render_homebrew(args.output / "homebrew", version, args.sdist)
        return
    if args.windows_zip.name != zip_name:
        parser.error("Expected the verified Windows x64 ZIP for the selected release.")
    windows = {"x64": args.windows_zip}
    if args.windows_arm64_zip:
        if args.windows_arm64_zip.name != f"ghost-guard-{version}-windows-arm64.zip":
            parser.error("Expected the verified Windows ARM64 ZIP for the current version.")
        windows["arm64"] = args.windows_arm64_zip
    base = f"{REPO}/releases/download/v{version}"
    entries = {arch: (f"{base}/{path.name}", checksum(path)) for arch, path in windows.items()}
    installers = "".join(
        f"""  - Architecture: {arch}
    InstallerType: zip
    NestedInstallerType: portable
    NestedInstallerFiles:
      - RelativeFilePath: ghost-guard.exe
        PortableCommandAlias: ghost-guard
    InstallerUrl: {url}
    InstallerSha256: {digest.upper()}
    Dependencies:
      PackageDependencies:
        - PackageIdentifier: Git.Git
"""
        for arch, (url, digest) in entries.items()
    )
    winget = args.output / "winget/manifests/n/nyx-0xff/GhostGuard" / version
    winget.mkdir(parents=True, exist_ok=True)
    identifier = f"PackageIdentifier: nyx-0xff.GhostGuard\nPackageVersion: {version}\n"
    schema = "# yaml-language-server: $schema=https://aka.ms/winget-manifest."
    (winget / "nyx-0xff.GhostGuard.yaml").write_text(
        f"{schema}version.1.9.0.schema.json\n"
        + identifier
        + "DefaultLocale: en-US\nManifestType: version\nManifestVersion: 1.9.0\n",
        encoding="utf-8",
    )
    (winget / "nyx-0xff.GhostGuard.locale.en-US.yaml").write_text(
        f"{schema}defaultLocale.1.9.0.schema.json\n"
        + identifier
        + f"""PackageLocale: en-US
Publisher: nyx-0xff
PackageName: Ghost Guard
PackageUrl: {REPO}
License: MIT
LicenseUrl: {REPO}/blob/v{version}/LICENSE
ShortDescription: Offline credential leak prevention for staged Git changes
ManifestType: defaultLocale
ManifestVersion: 1.9.0
""",
        encoding="utf-8",
    )
    (winget / "nyx-0xff.GhostGuard.installer.yaml").write_text(
        f"{schema}installer.1.9.0.schema.json\n"
        + identifier
        + f"Installers:\n{installers}ManifestType: installer\nManifestVersion: 1.9.0\n",
        encoding="utf-8",
    )
    scoop = args.output / "scoop"
    scoop.mkdir(exist_ok=True)
    (scoop / "ghost-guard.json").write_text(
        json.dumps(
            {
                "version": version,
                "description": "Offline scanner for staged Git changes",
                "homepage": REPO,
                "license": "MIT",
                "depends": "git",
                "architecture": {
                    "64bit" if arch == "x64" else "arm64": {"url": url, "hash": digest}
                    for arch, (url, digest) in entries.items()
                },
                "bin": "ghost-guard.exe",
                "checkver": "github",
                "autoupdate": {
                    "architecture": {
                        "64bit" if arch == "x64" else "arm64": {
                            "url": f"{REPO}/releases/download/v$version/ghost-guard-$version-windows-{arch}.zip"
                        }
                        for arch in entries
                    }
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    render_homebrew(args.output / "homebrew", version, args.sdist)


if __name__ == "__main__":
    main()
