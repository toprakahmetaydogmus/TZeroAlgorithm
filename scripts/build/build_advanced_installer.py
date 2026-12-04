# -*- coding: utf-8 -*-
"""Build Windows Setup Installer (.exe) and MSIX Package (.msix) via Advanced Installer CLI.

Creates both a single-EXE Windows installer (`TZero-v<ver>-Setup.exe`) and a native
Windows MSIX package (`TZero-v<ver>.msix`) from the compiled standalone executables
in `dist/` using Caphyon Advanced Installer.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tomllib
from typing import List, Optional

ROOT_DIR = pathlib.Path(__file__).resolve().parents[2]
DIST_DIR = ROOT_DIR / "dist"
ADVINST_WORK_DIR = ROOT_DIR / "build" / "advinst"
ADVINST_MSIX_DIR = ROOT_DIR / "build" / "advinst_msix"

REQUIRED_EXES = (
    "TZeroAlgorithm.exe",
    "TZeroCLI.exe",
    "TZeroMCP.exe",
    "AddMCP.exe",
    "TZeroCI.exe",
)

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


def _collect_payload_files(ver: str) -> List[pathlib.Path]:
    """Collect verified standalone executables and documentation assets for packaging."""
    payload_files: List[pathlib.Path] = []
    for exe_name in REQUIRED_EXES:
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
    return payload_files


def _write_sha256_sidecar(target_path: pathlib.Path, label: str) -> pathlib.Path:
    sha = compute_sha256(target_path)
    sha_file = DIST_DIR / f"{target_path.name}.sha256"
    sha_file.write_text(f"{sha}  {target_path.name}\n", encoding="ascii")
    size_mb = target_path.stat().st_size / (1024 * 1024)
    print(f"[SUCCESS] {label}: {target_path} ({size_mb:.2f} MB) | SHA-256: {sha}", flush=True)
    return sha_file


def _adv_build_env() -> dict[str, str]:
    """Ensure TEMP/TMP point to a user-writable folder for MakePri/SignTool."""
    env = os.environ.copy()
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        user_tmp = pathlib.Path(local_app) / "Temp"
        user_tmp.mkdir(parents=True, exist_ok=True)
        env["TEMP"] = str(user_tmp)
        env["TMP"] = str(user_tmp)
    return env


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
    payload_files = _collect_payload_files(ver)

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
    _write_sha256_sidecar(target_setup, "Advanced Installer setup built")
    return target_setup


def _four_part_msix_version(ver: str) -> str:
    """Normalize semver (e.g. `12.4.1`) into 4-part Windows MSIX version `12.4.1.0`."""
    nums = [int(p) for p in re.findall(r"\d+", ver)[:4]]
    while len(nums) < 4:
        nums.append(0)
    return ".".join(str(n) for n in nums)


def build_advanced_installer_msix(version: Optional[str] = None) -> pathlib.Path:
    """Create and compile `dist/TZero-v<version>.msix` via AdvancedInstaller.com."""
    adv_cli = find_advanced_installer()
    if not adv_cli:
        raise FileNotFoundError("AdvancedInstaller.com not found on this Windows machine.")

    adv_root = pathlib.Path(adv_cli).parents[2]
    template_aip = adv_root / "templates" / "template-sparse.aip"
    if not template_aip.is_file():
        raise FileNotFoundError(f"Missing Advanced Installer MSIX template: {template_aip}")

    ver = version or get_project_version()
    msix_ver = _four_part_msix_version(ver)
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    if ADVINST_MSIX_DIR.exists():
        shutil.rmtree(ADVINST_MSIX_DIR, ignore_errors=True)
    ADVINST_MSIX_DIR.mkdir(parents=True, exist_ok=True)

    stage_out = ADVINST_MSIX_DIR / "out"
    stage_out.mkdir(parents=True, exist_ok=True)
    assets_dir = ADVINST_MSIX_DIR / "Assets"
    aip_path = ADVINST_MSIX_DIR / f"TZero-v{ver}-msix.aip"

    raw_xml = template_aip.read_text(encoding="utf-8")
    # Convert sparse-package template into a self-contained FullTrust Desktop Bridge MSIX.
    raw_xml = re.sub(r'\s*<ROW XmlAttribute="Name_2" XmlElement="Capability"[^/]*/>', "", raw_xml)
    raw_xml = re.sub(r'\s*<ROW XmlElement="Capability"[^/]*/>', "", raw_xml)
    raw_xml = re.sub(r'\s*<ROW XmlElement="AllowExternalContent"[^/]*/>', "", raw_xml)
    raw_xml = re.sub(r'\s*<ROW File="SparsePackageSquare44x44Logo\.scale100\.png"[^/]*/>', "", raw_xml)
    raw_xml = re.sub(r'\s*<ROW File="SparsePackageSquare150x150Logo\.scale100\.png"[^/]*/>', "", raw_xml)
    raw_xml = re.sub(r'\s*<ROW File="Store50x50Logo\.scale100\.png"[^/]*/>', "", raw_xml)
    aip_path.write_text(raw_xml, encoding="utf-8")

    payload_files = _collect_payload_files(ver)
    icon_p = ROOT_DIR / "tzero" / "siber_akademi.ico"
    build_env = _adv_build_env()
    msix_stem = f"TZero-v{ver}"
    msix_name = f"{msix_stem}.msix"

    cmd_batches: List[List[str]] = [
        ["/SetVersion", ver],
        ["/SetProperty", "ProductName=T-Zero Context Architect & Agency"],
        ["/SetProperty", "Manufacturer=Siber Akademi"],
        [
            "/SetUwpAppxPackageProperties",
            "-id", "SiberAkademi.TZeroContextArchitect",
            "-display_name", "T-Zero Context Architect & Agency",
            "-description", "Local-first AST context engine, Swarm Hypervisor, and Zero-Leak MCP server",
            "-version", msix_ver,
        ],
        ["/SetUwpAppxPackagePublisher", "-id", "CN=Siber Akademi", "-display_name", "Siber Akademi"],
        ["/SetUwpAppxPackageVirtualization", "-file_system", "yes", "-registry", "yes"],
    ]
    for pfile in payload_files:
        cmd_batches.append(["/AddFile", "APPDIR", str(pfile)])

    cmd_batches.extend([
        [
            "/SetUwpAppxAppProperties",
            "-current_id", "SparsePackage",
            "-new_id", "TZeroAlgorithm",
            "-display_name", "T-Zero Cockpit & Agency",
            "-description", "T-Zero Context Architect, Agency and Security Cockpit",
            "-app_list_entry", "Default",
        ],
        [
            "/SetUwpAppxAppEntryPoint",
            "-id", "TZeroAlgorithm",
            "-executable", r"APPDIR\TZeroAlgorithm.exe",
            "-entry_point", "Windows.FullTrustApplication",
        ],
    ])
    if icon_p.is_file():
        cmd_batches.append([
            "/GenerateAssets",
            "-src_image_path", str(icon_p),
            "-dest_folder_path", str(assets_dir),
            "-package",
            "-app_id", "TZeroAlgorithm",
        ])

    pfx_path = os.environ.get("TZERO_CODESIGN_PFX", "").strip()
    if pfx_path and os.path.isfile(pfx_path):
        cert_cmd = ["/SetDigitalCertificateFile", "-file", pfx_path, "-enable_signing"]
        pfx_pw = os.environ.get("TZERO_CODESIGN_PASSWORD", "")
        if pfx_pw:
            cert_cmd.extend(["-password", pfx_pw])
        cmd_batches.append(cert_cmd)

    cmd_batches.extend([
        [
            "/SetUwpAppxBuildOutput",
            "-name", "Build_MSIX_APPX",
            "-output_folder", str(stage_out),
            "-output_name", msix_stem,
        ],
        [
            "/SetUwpAppxBuildArchitectures",
            "-name", "Build_MSIX_APPX",
            "-neutral", "no",
            "-x64", "yes",
        ],
        [
            "/SetUwpAppxBuildPackaging",
            "-name", "Build_MSIX_APPX",
            "-use_bundle", "no",
            "-upload_to_store", "no",
        ],
    ])

    print(f"[ADVINST-MSIX] Building {msix_name} via {adv_cli}", flush=True)
    for edit_args in cmd_batches:
        subprocess.run([adv_cli, "/edit", str(aip_path), *edit_args], cwd=ROOT_DIR, env=build_env, check=True)

    # Link VisualElements / Package Logo references to the scaled assets generated above.
    edited_xml = aip_path.read_text(encoding="utf-8")
    edited_xml = edited_xml.replace(
        'FileId="SparsePackageSquare150x150Logo.scale100.png"',
        'FileId="TZeroAlgorithmSquare150x150Logo.scale100.png"',
    )
    edited_xml = edited_xml.replace(
        'FileId="SparsePackageSquare44x44Logo.scale100.png"',
        'FileId="TZeroAlgorithmSquare44x44Logo.scale100.png"',
    )
    edited_xml = edited_xml.replace(
        'FileId="Store50x50Logo.scale100.png"',
        'FileId="siber_akademi.scale100.png"',
    )
    edited_xml = edited_xml.replace(
        'KeyPath="SparsePackageSquare44x44Logo.scale100.png"',
        'KeyPath="siber_akademi.scale100.png"',
    )
    aip_path.write_text(edited_xml, encoding="utf-8")

    subprocess.run([adv_cli, "/build", str(aip_path)], cwd=ROOT_DIR, env=build_env, check=True)

    built_msix = sorted(stage_out.glob("*.msix"))
    if not built_msix:
        raise RuntimeError(f"Advanced Installer produced no .msix output in {stage_out}")

    target_msix = DIST_DIR / msix_name
    if target_msix.exists():
        target_msix.unlink()
    shutil.copy2(built_msix[0], target_msix)
    _write_sha256_sidecar(target_msix, "Advanced Installer MSIX built")
    return target_msix


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build T-Zero Windows installers (.exe and .msix) via Advanced Installer.")
    parser.add_argument("--version", default=None, help="Explicit version override (defaults to pyproject.toml).")
    parser.add_argument("--exe-only", action="store_true", help="Build only the Setup.exe installer.")
    parser.add_argument("--msix-only", action="store_true", help="Build only the MSIX package.")
    args = parser.parse_args(argv)

    os.chdir(ROOT_DIR)
    if not args.msix_only:
        build_advanced_installer(version=args.version)
    if not args.exe_only:
        build_advanced_installer_msix(version=args.version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
