"""Optional startup updater for the standalone Windows desktop executable."""

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import urllib.parse
import urllib.request
from pathlib import Path

from tzero import __version__

API_URL = "https://api.github.com/repos/toprakahmetaydogmus/TZeroAlgorithm/releases/latest"
RELEASE_BASE = "https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/"
ASSET_NAME = "TZeroAlgorithm.exe"
MAX_SIZE = 512 * 1024 * 1024


def _version(value):
    match = re.fullmatch(r"v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", value)
    return tuple(map(int, match.groups())) if match else None


def _get_release():
    request = urllib.request.Request(API_URL, headers={"User-Agent": "T-Zero-Updater", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=6) as response:
        raw = response.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError("Release metadata is too large")
    release = json.loads(raw)
    latest = _version(str(release.get("tag_name", "")))
    current = _version(__version__)
    if release.get("draft") or release.get("prerelease") or not latest or not current or latest <= current:
        return None
    assets = [a for a in release.get("assets", []) if a.get("name") == ASSET_NAME and a.get("state") == "uploaded"]
    if len(assets) != 1:
        raise ValueError("Release executable not found")
    asset = assets[0]
    digest = str(asset.get("digest") or "")
    size = asset.get("size")
    expected_url = RELEASE_BASE + urllib.parse.quote(release["tag_name"], safe="") + "/" + ASSET_NAME
    if (not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest)
            or not isinstance(size, int) or isinstance(size, bool) or not 0 < size <= MAX_SIZE
            or asset.get("browser_download_url") != expected_url):
        raise ValueError("Invalid release metadata")
    return {"url": expected_url, "sha256": digest[7:].lower(), "size": size, "version": release["tag_name"]}


def _download(asset, destination, cancelled):
    request = urllib.request.Request(asset["url"], headers={"User-Agent": "T-Zero-Updater"})
    digest = hashlib.sha256()
    size = 0
    try:
        with urllib.request.urlopen(request, timeout=15) as response, open(destination, "wb") as output:
            if urllib.parse.urlparse(response.geturl()).scheme != "https":
                raise ValueError("Insecure download")
            while True:
                if cancelled.is_set():
                    raise InterruptedError("Update cancelled")
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > asset["size"]:
                    raise ValueError("Unexpected download size")
                digest.update(chunk)
                output.write(chunk)
        if size != asset["size"] or digest.hexdigest() != asset["sha256"]:
            raise ValueError("Update verification failed")
    except BaseException:
        Path(destination).unlink(missing_ok=True)
        raise


def _start_replacement(current, staged, digest):
    # Paths are encoded as data, never interpolated as PowerShell commands.
    def encoded(value):
        return base64.b64encode(str(value).encode("utf-8")).decode("ascii")
    script = r'''$ErrorActionPreference = 'Stop'
function Decode($s) { [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($s)) }
$current = Decode 'CURRENT_VALUE'
$staged = Decode 'STAGED_VALUE'
$backup = $staged + '.old'
try {
  Get-Process -Id PARENT_VALUE -ErrorAction SilentlyContinue | Wait-Process -Timeout 30 -ErrorAction Stop
  if ((Get-FileHash -LiteralPath $staged -Algorithm SHA256).Hash.ToLowerInvariant() -ne 'DIGEST_VALUE') { throw 'Hash mismatch' }
  [IO.File]::Move($current, $backup)
  try { [IO.File]::Move($staged, $current) } catch { [IO.File]::Move($backup, $current); throw }
  try { Start-Process -FilePath $current -WorkingDirectory ([IO.Path]::GetDirectoryName($current)) }
  catch { [IO.File]::Delete($current); [IO.File]::Move($backup, $current); throw }
  Remove-Item -LiteralPath $backup -Force -ErrorAction SilentlyContinue
} catch {
  if (Test-Path -LiteralPath $current) { Start-Process -FilePath $current -ArgumentList '--skip-startup-update' -ErrorAction SilentlyContinue }
  Remove-Item -LiteralPath $staged -Force -ErrorAction SilentlyContinue
}
'''
    script = (script.replace("CURRENT_VALUE", encoded(current)).replace("STAGED_VALUE", encoded(staged))
              .replace("PARENT_VALUE", str(os.getpid())).replace("DIGEST_VALUE", digest))
    command = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    powershell = os.path.join(system_root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    subprocess.Popen([powershell, "-NoProfile", "-NonInteractive", "-EncodedCommand", command],
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), close_fds=True)


def check_on_startup():
    """Return True only when a verified update helper was launched."""
    current = Path(sys.executable)
    if current.name.lower() != ASSET_NAME.lower():
        return False
    try:
        import tkinter as tk
        root = tk.Tk()
        root.title("T-Zero Update")
        root.configure(bg="#101827")
        root.resizable(False, False)
        root.geometry("420x155")
        root.eval("tk::PlaceWindow . center")
        tk.Label(root, text="T-ZERO", bg="#101827", fg="#75d4ff", font=("Segoe UI", 11, "bold")).pack(pady=(22, 6))
        label = tk.Label(root, text="Looking for updates", bg="#101827", fg="white", font=("Segoe UI", 14))
        label.pack()
        tk.Label(root, text="Checking the official GitHub release", bg="#101827", fg="#9baac1", font=("Segoe UI", 9)).pack(pady=(6, 0))
    except Exception:
        return False

    cancelled = threading.Event()
    result = {"ready": False, "done": False, "status": "Looking for updates"}
    def close():
        cancelled.set()
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", close)

    def worker():
        staged = None
        try:
            asset = _get_release()
            if asset and not cancelled.is_set():
                result["status"] = "Downloading update"
                fd, staged = tempfile.mkstemp(prefix=".tzero-update-", suffix=".exe", dir=str(current.parent))
                os.close(fd)
                _download(asset, staged, cancelled)
                if not cancelled.is_set():
                    _start_replacement(current, staged, asset["sha256"])
                    staged = None
                    result["ready"] = True
        except Exception:
            pass  # Continue with the installed version if offline or update fails.
        finally:
            if staged:
                Path(staged).unlink(missing_ok=True)
            result["done"] = True

    threading.Thread(target=worker, daemon=True).start()
    tick = [0]
    def poll():
        if result["done"]:
            root.destroy()
            return
        tick[0] += 1
        label.config(text=result["status"] + "." * (tick[0] % 4))
        root.after(180, poll)
    root.after(180, poll)
    root.mainloop()
    return result["ready"]
