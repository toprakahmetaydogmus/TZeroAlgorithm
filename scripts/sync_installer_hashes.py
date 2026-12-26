# -*- coding: utf-8 -*-
"""Synchronize installer checksums (Winget, Scoop, Homebrew) with GitHub release assets.

Prevents stale hashes when a new release is cut: reads the SHA-256 digests that
GitHub stores for the published release assets and writes them into the local
manifests.

Usage:
    python scripts/sync_installer_hashes.py            # update manifests for pyproject version
    python scripts/sync_installer_hashes.py --check    # exit 1 if any manifest is stale
    python scripts/sync_installer_hashes.py --version 12.4.5
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
import tomllib
from typing import Dict, List, Optional

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
REPO = "toprakahmetaydogmus/TZeroAlgorithm"


def _canonical_version() -> str:
    data = tomllib.loads((ROOT_DIR / "pyproject.toml").read_text(encoding="utf-8"))
    return data["project"]["version"]


def fetch_release_digests(version: str) -> Dict[str, str]:
    """Return {asset_name: lowercase_sha256} for the v<version> GitHub release."""
    if not re.fullmatch(r"[0-9A-Za-z.+_-]+", version):
        raise ValueError(f"Unsafe version string: {version!r}")
    tag = version if version.startswith("v") else f"v{version}"
    proc = subprocess.run(
        ["gh", "api", f"repos/{REPO}/releases/tags/{tag}", "--jq", ".assets[] | [.name, .digest] | @tsv"],
        capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            "Could not read release assets via `gh api` (is the GitHub CLI installed and authenticated?): "
            + proc.stderr.decode("utf-8", errors="replace").strip()
        )
    digests: Dict[str, str] = {}
    for line in proc.stdout.decode("utf-8", errors="replace").splitlines():
        if "\t" not in line:
            continue
        name, digest = line.split("\t", 1)
        digest = digest.strip()
        if digest.startswith("sha256:"):
            digests[name.strip()] = digest.split(":", 1)[1].strip().lower()
    return digests


def _replace_once(path: pathlib.Path, pattern: str, repl: str, check_only: bool) -> bool:
    text = path.read_text(encoding="utf-8")
    new_text, count = re.subn(pattern, repl, text, count=1)
    if count == 0:
        raise ValueError(f"Pattern not found in {path}: {pattern}")
    if new_text != text and not check_only:
        path.write_text(new_text, encoding="utf-8")
    return new_text != text


def sync_installer_hashes(version: str, digests: Dict[str, str], check_only: bool = False) -> List[str]:
    """Update or verify manifest hashes; returns human-readable status notes."""
    notes: List[str] = []

    zip_name = f"TZero-v{version}-Windows-x64.zip"
    exe_name = "TZeroAlgorithm.exe"
    tar_name = f"tzero_mcp-{version}.tar.gz"

    # Winget installer manifest for this version
    winget = (
        ROOT_DIR / "installers" / "winget" / "manifests" / "s" / "SiberAkademi" / "TZero"
        / version / "SiberAkademi.TZero.installer.yaml"
    )
    if winget.exists() and zip_name in digests:
        changed = _replace_once(winget, r"InstallerSha256:\s*[0-9A-Fa-f]{64}", "InstallerSha256: " + digests[zip_name].upper(), check_only)
        notes.append(("UPDATED " if changed else "OK      ") + str(winget.relative_to(ROOT_DIR)))

    # Scoop manifest (portable TZeroAlgorithm.exe)
    scoop = ROOT_DIR / "installers" / "scoop" / "tzero.json"
    if scoop.exists() and exe_name in digests:
        data = json.loads(scoop.read_text(encoding="utf-8"))
        arch = data.get("architecture", {}).get("64bit", {})
        stale = arch.get("hash") != digests[exe_name] or f"/v{version}/" not in arch.get("url", "")
        if stale and not check_only:
            arch["url"] = (
                f"https://github.com/{REPO}/releases/download/v{version}/{exe_name}"
            )
            arch["hash"] = digests[exe_name]
            scoop.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        notes.append(("UPDATED " if stale else "OK      ") + str(scoop.relative_to(ROOT_DIR)))

    # Homebrew formulas (source tarball checksum)
    if tar_name in digests:
        for rel in ("Formula/tzero.rb", "installers/brew/tzero.rb"):
            formula = ROOT_DIR / rel
            if formula.exists():
                changed = _replace_once(formula, r'sha256\s+"[0-9a-f]{64}"', f'sha256 "{digests[tar_name]}"', check_only)
                notes.append(("UPDATED " if changed else "OK      ") + rel)

    return notes


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Sync installer SHA-256 hashes with the GitHub release")
    parser.add_argument("--version", default=None, help="Release version (default: pyproject.toml version)")
    parser.add_argument("--check", action="store_true", help="Verify only; exit 1 when stale")
    args = parser.parse_args(argv)

    version = (args.version or _canonical_version()).lstrip("v")
    try:
        digests = fetch_release_digests(version)
    except (RuntimeError, ValueError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    notes = sync_installer_hashes(version, digests, check_only=args.check)
    stale = False
    for note in notes:
        print(note)
        if note.startswith("UPDATED"):
            stale = True
    if not notes:
        print(f"[WARN] No matching assets found on release v{version}; nothing checked.")
        return 0
    if args.check and stale:
        print("\n[FAIL] Installer manifests have stale hashes. Run: python scripts/sync_installer_hashes.py")
        return 1
    print(f"\n[OK] Installer hashes match release v{version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
