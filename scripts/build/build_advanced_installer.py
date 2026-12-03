# -*- coding: utf-8 -*-
"""Build Windows Setup Installer (.exe) via Caphyon Advanced Installer CLI.

Creates a self-contained single-EXE Windows installer (`TZero-v<ver>-Setup.exe`)
from the compiled standalone executables in `dist/` using Advanced Installer.
"""

from __future__ import annotations

import hashlib
import os
import pathlib
import shutil
import subprocess
import sys
import tomllib
from typing import Optional

ROOT_DIR = pathlib.Path(__file__).resolve().parents[2]
DIST_DIR = ROOT_DIR / "dist"
ADVINST_WORK_DIR = ROOT_DIR / "build" / "advinst"

ADVINST_CANDIDATES = (
    r"C:\Program Files (x86)\Caphyon\Advanced Installer 24.2.1\bin\x86\AdvancedInstaller.com",
    r"C:\Program Files\Caphyon\Advanced Installer\bin\x86\AdvancedInstaller.com",
    r"C:\Program Files (x86)\Caphyon\Advanced Installer\bin\x86\AdvancedInstaller.com",
)


def find_advanced_installer() -> Optional[str]:
    """Locate AdvancedInstaller.com CLI binary on this Windows machine."""
    env_bin = os.environ.get("ADVANCED_INSTALLER_CLI")
    if env_bin and os.path.isfile(env_bin):
        return env_bin
    for cand in ADVINST_CANDIDATES:
        if os.path.isfile(cand):
            return cand
    found = shutil.which("AdvancedInstaller.com")
    if found and os.path.isfile(found):
        return found
    base_roots = (r"C:\Program Files (x86)\Caphyon", r"C:\Program Files\Caphyon")
    for base in base_roots:
        if os.path.isdir(base):
            for match in pathlib.Path(base).rglob("AdvancedInstaller.com"):
                if "bin\\x86" in str(match) or "bin/x86" in str(match):
                    return str(match)
            for match in pathlib.Path(base).rglob("AdvancedInstaller.com"):
                return str(match)
    return None


def get_project_version() -> str:
    pyproject = tomllib.loads((ROOT_DIR / "pyproject.toml").read_text(encoding="utf-8"))
    return pyproject["project"]["version"]


def compute_sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def build_advanced_installer(version: Optional[str] = None) -> pathlib.Path:
    """Create and compile `dist/TZero-v<version>-Setup.exe` via AdvancedInstaller.com."""
    adv_cli = find_advanced_installer()
    if not adv_cli:
        raise FileNotFoundError("AdvancedInstaller.com not found on this Windows machine.")

    ver = version or get_project_version()
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    if ADVINST_WORK_DIR.exists():
        shutil.rmtree(ADVINST_WORK_DIR, ignore_errors=True)
    ADVINST_WORK_DIR.mkdir(parents=True, exist_ok=True)

    stage_out = ADVINST_WORK_DIR / "out"
    stage_out.mkdir(parents=True, exist_ok=True)
    aip_path = ADVINST_WORK_DIR / f"TZero-v{ver}.aip"

    required_exes = (
        "TZeroAlgorithm.exe",
        "TZeroCLI.exe",
        "TZeroMCP.exe",
        "AddMCP.exe",
        "TZeroCI.exe",
    )
    payload_files = []
    for exe_name in required_exes:
        exe_p = DIST_DIR / exe_name
        if not exe_p.is_file():
            raise FileNotFoundError(f"Missing standalone executable in dist/: {exe_p}")
        payload_files.append(exe_p)

    for extra_rel in (
        "README.md",
        "docs/README.tr.md",
        f"docs/releases/v{ver}.md",
        "LICENSE",
        "NOTICE",
        "tzero/siber_akademi.ico",
    ):
        extra_p = ROOT_DIR / extra_rel
        if extra_p.is_file():
            payload_files.append(extra_p)

    print(f"[ADVINST] Using CLI: {adv_cli}", flush=True)
    subprocess.run(
        [adv_cli, "/newproject", str(aip_path), "-type", "professional", "-overwrite"],
        cwd=ROOT_DIR,
        check=True,
    )

    icon_p = ROOT_DIR / "tzero" / "siber_akademi.ico"
    setup_name = f"TZero-v{ver}-Setup.exe"
    cmd_batches = [
        ["/SetVersion", ver],
        ["/SetProperty", "ProductName=T-Zero Context Architect & Agency"],
        ["/SetProperty", "Manufacturer=Siber Akademi"],
        ["/SetProperty", "ARPURLINFOABOUT=https://github.com/toprakahmetaydogmus/TZeroAlgorithm"],
        ["/SetPackageType", "x64"],
    ]
    for pfile in payload_files:
        cmd_batches.append(["/AddFile", "APPDIR", str(pfile)])

    sc1 = ["/NewShortcut", "-name", "T-Zero Cockpit & Agency", "-dir", "SHORTCUTDIR", "-target", "[APPDIR]TZeroAlgorithm.exe"]
    sc2 = ["/NewShortcut", "-name", "T-Zero AddMCP Setup", "-dir", "SHORTCUTDIR", "-target", "[APPDIR]AddMCP.exe"]
    if icon_p.is_file():
        sc1.extend(["-icon", str(icon_p)])
        sc2.extend(["-icon", str(icon_p)])
    cmd_batches.extend([
        sc1,
        sc2,
        ["/NewEnvironment", "-name", "PATH", "-value", "[APPDIR]", "-install_operation", "CreateUpdate", "-preserve_uninstall", "-behavior", "Append", "-separator", ";"],
        ["/SetOutputType", "ExeInside", "-buildname", "DefaultBuild"],
        ["/SetOutputLocation", "-buildname", "DefaultBuild", "-path", str(stage_out)],
    ])
    if icon_p.is_file():
        cmd_batches.append(["/SetOutputExeIcon", "-buildname", "DefaultBuild", "-iconpath", str(icon_p)])

    for edit_args in cmd_batches:
        subprocess.run([adv_cli, "/edit", str(aip_path), *edit_args], cwd=ROOT_DIR, check=True)
    subprocess.run([adv_cli, "/build", str(aip_path)], cwd=ROOT_DIR, check=True)

    built_exes = sorted(stage_out.glob("*.exe"))
    if not built_exes:
        raise RuntimeError(f"Advanced Installer produced no .exe output in {stage_out}")

    target_setup = DIST_DIR / setup_name
    if target_setup.exists():
        target_setup.unlink()
    shutil.copy2(built_exes[0], target_setup)

    sha = compute_sha256(target_setup)
    sha_file = DIST_DIR / f"{setup_name}.sha256"
    sha_file.write_text(f"{sha}  {setup_name}\n", encoding="ascii")
    size_mb = target_setup.stat().st_size / (1024 * 1024)
    print(f"[SUCCESS] Advanced Installer setup built: {target_setup} ({size_mb:.2f} MB) | SHA-256: {sha}", flush=True)
    return target_setup


def main() -> int:
    os.chdir(ROOT_DIR)
    build_advanced_installer()
    return 0


if __name__ == "__main__":
    sys.exit(main())
