"""Generate registry candidates using hashes of the locally verified release assets."""

import argparse
import hashlib
import json
from pathlib import Path

from build_native import project_version

REPO = "https://github.com/nyx-0xff/ghost-guard"


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--windows-zip", type=Path, required=True)
    parser.add_argument("--sdist", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    version = project_version()
    zip_name = f"ghost-guard-{version}-windows-x64.zip"
    source_name = f"nyx_ghost_guard-{version}.tar.gz"
    if args.windows_zip.name != zip_name or args.sdist.name != source_name:
        parser.error("Expected verified assets for the current version and Windows x64.")
    digest = checksum(args.windows_zip)
    base = f"{REPO}/releases/download/v{version}"
    winget = args.output / "winget"
    winget.mkdir(parents=True, exist_ok=True)
    (winget / "nyx-0xff.GhostGuard.yaml").write_text(
        f"""# yaml-language-server: $schema=https://aka.ms/winget-manifest.singleton.1.9.0.schema.json
PackageIdentifier: nyx-0xff.GhostGuard
PackageVersion: {version}
PackageLocale: en-US
Publisher: nyx-0xff
PackageName: Ghost Guard
PackageUrl: {REPO}
License: MIT
LicenseUrl: {REPO}/blob/v{version}/LICENSE
ShortDescription: Offline credential leak prevention for staged Git changes
Installers:
  - Architecture: x64
    InstallerType: zip
    NestedInstallerType: portable
    NestedInstallerFiles:
      - RelativeFilePath: ghost-guard.exe
        PortableCommandAlias: ghost-guard
    InstallerUrl: {base}/{zip_name}
    InstallerSha256: {digest.upper()}
    Dependencies:
      PackageDependencies:
        - PackageIdentifier: Git.Git
ManifestType: singleton
ManifestVersion: 1.9.0
""",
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
                "architecture": {"64bit": {"url": f"{base}/{zip_name}", "hash": digest}},
                "bin": "ghost-guard.exe",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    brew = args.output / "homebrew"
    brew.mkdir(exist_ok=True)
    (brew / "ghost-guard.rb").write_text(
        f"""class GhostGuard < Formula
  include Language::Python::Virtualenv
  desc "Offline scanner for staged Git changes"
  homepage "{REPO}"
  url "{base}/{source_name}"
  sha256 "{checksum(args.sdist)}"
  license "MIT"

  depends_on "git"
  depends_on "python@3.14"

  def install
    virtualenv_install_with_resources
  end

  test do
    assert_match "{version}", shell_output("#{{bin}}/ghost-guard --version")
  end
end
""",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
