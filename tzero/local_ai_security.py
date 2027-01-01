"""Optional local-AI (Ollama) hardware-aware security review advisor.

100% opt-in and local-only:
  - Detects hardware tier (RAM / NVIDIA VRAM) without network access.
  - Recommends an appropriately sized local Ollama coding/security model.
  - Never auto-installs Ollama or runs external commands without explicit user action.
  - Redacts obvious secret patterns before building a local review prompt.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import urllib.request
from typing import Any, Dict, List, Optional

from tzero.server_gate import enforce_pro_feature

LOCAL_OLLAMA_ENDPOINT = "http://127.0.0.1:11434/api/generate"
PRO_FEATURE_ID = "pro_local_ai_security"

_SECRET_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9\-_]{16,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)


def redact_secrets_for_prompt(text: str) -> str:
    """Mask common credential patterns before passing snippets to a local LLM."""
    cleaned = str(text or "")
    for pat in _SECRET_PATTERNS:
        cleaned = pat.sub("[REDACTED_SECRET]", cleaned)
    return cleaned


def detect_gpu_vram_gb() -> float:
    """Best-effort local NVIDIA VRAM detection in GB (returns 0.0 when unavailable)."""
    smi = shutil.which("nvidia-smi")
    if not smi:
        return 0.0
    try:
        out = subprocess.check_output(
            [smi, "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL,
            timeout=3,
        ).decode("utf-8", errors="ignore")
        total_mb = sum(
            float(line.strip())
            for line in out.splitlines()
            if line.strip().replace(".", "", 1).isdigit()
        )
        return round(total_mb / 1024.0, 2)
    except Exception:
        return 0.0


def detect_ram_gb() -> float:
    """Best-effort system RAM detection in GB (stdlib-safe fallback)."""
    try:
        import psutil  # type: ignore

        return round(psutil.virtual_memory().total / (1024 ** 3), 2)
    except Exception:
        pass
    try:
        pages = os.sysconf("SC_PHYS_PAGES")  # type: ignore[attr-defined]
        page_size = os.sysconf("SC_PAGE_SIZE")  # type: ignore[attr-defined]
        return round((pages * page_size) / (1024 ** 3), 2)
    except Exception:
        return 0.0


def recommend_ollama_model(vram_gb: float, ram_gb: float) -> Dict[str, Any]:
    """Select the best balanced local Ollama model for security analysis."""
    vram = max(0.0, float(vram_gb))
    ram = max(0.0, float(ram_gb))
    if vram >= 20.0:
        return {
            "tier": "high_vram",
            "model": "qwen2.5-coder:32b",
            "reason": f"Detected {vram:.1f} GB VRAM — capable of 32B local security review.",
        }
    if vram >= 10.0:
        return {
            "tier": "mid_vram",
            "model": "qwen2.5-coder:14b",
            "reason": f"Detected {vram:.1f} GB VRAM — optimal balance for 14B local review.",
        }
    if vram >= 6.0 or ram >= 16.0:
        return {
            "tier": "standard",
            "model": "qwen2.5-coder:7b",
            "reason": f"Detected {vram:.1f} GB VRAM / {ram:.1f} GB RAM — fast 7B local review.",
        }
    return {
        "tier": "lightweight",
        "model": "qwen2.5-coder:3b",
        "reason": f"Limited VRAM/RAM ({vram:.1f} GB / {ram:.1f} GB) — lightweight 3B model recommended.",
    }


def get_ollama_setup_plan(
    vram_gb: Optional[float] = None,
    ram_gb: Optional[float] = None,
    opt_in: bool = False,
) -> Dict[str, Any]:
    """Build an explicit opt-in setup plan for local AI security tracking."""
    vram = detect_gpu_vram_gb() if vram_gb is None else float(vram_gb)
    ram = detect_ram_gb() if ram_gb is None else float(ram_gb)
    installed = shutil.which("ollama") is not None
    rec = recommend_ollama_model(vram, ram)
    model = rec["model"]
    return {
        "opt_in": bool(opt_in),
        "ollama_installed": installed,
        "vram_gb": vram,
        "ram_gb": ram,
        "recommendation": rec,
        "commands": (
            [f"ollama pull {model}"]
            if installed
            else [
                "# Install Ollama first from https://ollama.com/download",
                f"ollama pull {model}",
            ]
        ),
        "privacy": "Runs 100% locally via Ollama. No source code or secrets leave your PC.",
    }


def build_local_security_prompt(findings: List[Dict[str, Any]], max_items: int = 20) -> str:
    """Create a secret-redacted local LLM prompt from security scanner findings."""
    lines = [
        "You are a local security reviewer. Analyze these static findings and suggest minimal, safe fixes:",
        "",
    ]
    for item in findings[: max(1, int(max_items))]:
        rule = redact_secrets_for_prompt(str(item.get("rule") or "UNKNOWN"))
        path = redact_secrets_for_prompt(str(item.get("file") or "unknown"))
        line_no = item.get("line", "?")
        msg = redact_secrets_for_prompt(str(item.get("message") or ""))
        lines.append(f"- [{rule}] {path}:{line_no} — {msg}")
    return "\n".join(lines)


def run_local_ollama_security_review(
    findings: List[Dict[str, Any]],
    license_token: str,
    device_id: str = "",
    model: Optional[str] = None,
    timeout: float = 30.0,
) -> Dict[str, Any]:
    """Run a Pro-gated, secret-redacted security review against local Ollama (127.0.0.1 only)."""
    enforce_pro_feature(
        token=license_token,
        feature=PRO_FEATURE_ID,
        device_id=device_id,
    )
    selected_model = model or recommend_ollama_model(detect_gpu_vram_gb(), detect_ram_gb())["model"]
    prompt = build_local_security_prompt(findings)
    payload = json.dumps(
        {
            "model": selected_model,
            "prompt": prompt,
            "stream": False,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        LOCAL_OLLAMA_ENDPOINT,
        data=payload,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
            return {
                "ok": True,
                "model": selected_model,
                "local_only": True,
                "review": str(data.get("response") or "").strip(),
            }
    except Exception as exc:
        return {
            "ok": False,
            "model": selected_model,
            "local_only": True,
            "error": f"Local Ollama unavailable: {exc}",
        }
