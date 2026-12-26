# -*- coding: utf-8 -*-
"""T-Zero EnvCloak — Blind Credential Prefix Broker & Zero-Leak Execution Proxy.

Allows AI coding agents to recognize API key providers from a strictly bounded
leading prefix (5-6 chars max for long tokens, 0 chars for short passwords)
without ever exposing raw secrets to any model context, MCP output, or logs.

Features:
1. Prefix-Only Cloaking (`mask_secret_value`, `cloak_env_text`, `cloak_env_file`):
   Identifies providers (`openai_project`, `nvidia_nim`, `google_gemini`,
   `anthropic_claude`, `github_token`, `groq`, `huggingface`, `stripe`, etc.),
   keeps only a bounded prefix hint (`sk-pro***`, `nvapi-***`, `AIzaSy***`) +
   cryptographic handle (`TZREF_xxxxxxxx`), and strips raw/URI credentials.
2. Interactive `.env` Access Policy (`deny` | `ask` | `cloaked`):
   Controls whether editor hooks hard-block raw `.env` reads (`deny`), prompt the
   user for interactive approval (`ask`), or serve cloaked-only guidance.
3. Blind Execution Proxy (`run_with_cloaked_env`):
   Injects real `.env` values solely into an isolated child process (`shell=False`)
   and scrubs any raw, URL-encoded, or base64-encoded secret occurrences out of
   captured `stdout`/`stderr` before returning output to AI callers.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from tzero.tzero_paths import path_within

POLICY_FILENAME = ".tzero.env_policy.json"
VALID_ENV_MODES = ("deny", "ask", "cloaked")

SAFE_PUBLIC_KEYS = frozenset({
    "PORT",
    "HOST",
    "BIND_HOST",
    "NODE_ENV",
    "ENV",
    "ENVIRONMENT",
    "DEBUG",
    "LOG_LEVEL",
    "TZ",
    "LANG",
    "PYTHONPATH",
})

SENSITIVE_KEY_TOKENS = (
    "KEY",
    "SECRET",
    "TOKEN",
    "PASS",
    "PWD",
    "AUTH",
    "CREDENTIAL",
    "PRIVATE",
    "DSN",
    "URI",
    "URL",
    "WEBHOOK",
    "CERT",
    "SALT",
    "SIGN",
)
_SENSITIVE_WORD_RE = re.compile(r"(?:^|_)(?:PIN|OTP|SECRET|TOKEN|PWD|PASS)(?:$|_)")

# Ordered longest-prefix-first so more specific prefixes match before generic ones.
_PREFIX_CATALOG: Tuple[Tuple[str, str, str], ...] = (
    ("github_pat_", "github_pat", "GitHub Fine-Grained PAT"),
    ("sk-proj-", "openai_project", "OpenAI Project API Key"),
    ("sk-ant-", "anthropic_claude", "Anthropic Claude API Key"),
    ("sk-or-v1-", "openrouter", "OpenRouter API Key"),
    ("sk_live_", "stripe_live", "Stripe Live Secret Key"),
    ("rk_live_", "stripe_restricted", "Stripe Restricted Key"),
    ("pk_live_", "stripe_publishable", "Stripe Publishable Key"),
    ("sk_test_", "stripe_test", "Stripe Test Key"),
    ("nvapi-", "nvidia_nim", "NVIDIA NIM API Key"),
    ("AIzaSy", "google_gemini", "Google Gemini / GCP API Key"),
    ("ghp_", "github_pat", "GitHub Personal Access Token"),
    ("gho_", "github_oauth", "GitHub OAuth Token"),
    ("ghu_", "github_user", "GitHub User-to-Server Token"),
    ("ghs_", "github_server", "GitHub Server Token"),
    ("gsk_", "groq", "Groq API Key"),
    ("xai-", "xai_grok", "xAI Grok API Key"),
    ("xoxb-", "slack_bot", "Slack Bot Token"),
    ("xoxp-", "slack_user", "Slack User Token"),
    ("xoxa-", "slack_app", "Slack App Token"),
    ("npm_", "npm_token", "npm Access Token"),
    ("pypi-", "pypi_token", "PyPI API Token"),
    ("hf_", "huggingface", "Hugging Face Access Token"),
    ("AKIA", "aws_access_key", "AWS Access Key ID"),
    ("ASIA", "aws_sts_key", "AWS STS Temporary Key ID"),
    ("sk-", "openai_compatible", "OpenAI / DeepSeek / Compatible API Key"),
    ("mongodb+srv://", "connection_uri", "MongoDB SRV Connection URI"),
    ("postgresql://", "connection_uri", "PostgreSQL Connection URI"),
    ("postgres://", "connection_uri", "PostgreSQL Connection URI"),
    ("mysql://", "connection_uri", "MySQL Connection URI"),
    ("mongodb://", "connection_uri", "MongoDB Connection URI"),
    ("rediss://", "connection_uri", "TLS Redis Connection URI"),
    ("redis://", "connection_uri", "Redis Connection URI"),
    ("amqp://", "connection_uri", "AMQP Connection URI"),
)

_ENV_LINE_RE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$")
_SCHEME_CRED_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.-]*://)([^/\s:@]+):([^@\s]+)@(.+)$")


def _ref_handle(key_name: str, raw_value: str) -> str:
    """Compute a non-reversible deterministic reference handle without exposing secret bytes."""
    digest = hashlib.sha256(f"{key_name}\0{raw_value}".encode("utf-8", errors="ignore")).hexdigest()[:8]
    return f"TZREF_{digest}"


def classify_secret(key_name: str, raw_value: str) -> Tuple[str, str]:
    """Identify likely provider type & label purely from leading prefix and key name."""
    val = str(raw_value or "").strip()
    val_lower = val.lower()
    if val.startswith("-----BEGIN "):
        return ("pem_private_key", "PEM Private Key Block")
    for prefix, provider, label in _PREFIX_CATALOG:
        if val.startswith(prefix) or (prefix.endswith("://") and val_lower.startswith(prefix)):
            return (provider, label)
    if val.startswith("Bearer "):
        return ("bearer_token", "Bearer Authorization Token")

    upper_name = str(key_name or "").upper()
    if "OPENAI" in upper_name:
        return ("openai_compatible", "OpenAI Key / Secret")
    if "NVIDIA" in upper_name or "NIM" in upper_name:
        return ("nvidia_nim", "NVIDIA Key / Secret")
    if "GEMINI" in upper_name or "GOOGLE" in upper_name:
        return ("google_gemini", "Google / Gemini Credential")
    if "ANTHROPIC" in upper_name or "CLAUDE" in upper_name:
        return ("anthropic_claude", "Anthropic Credential")
    if "GITHUB" in upper_name or upper_name == "GH_TOKEN":
        return ("github_token", "GitHub Token")
    if any(tok in upper_name for tok in ("DATABASE", "POSTGRES", "MYSQL", "REDIS", "MONGO", "DSN")):
        return ("connection_uri", "Database Credential")
    if any(tok in upper_name for tok in SENSITIVE_KEY_TOKENS) or _SENSITIVE_WORD_RE.search(upper_name):
        return ("generic_secret", "Sensitive Credential")
    return ("token", "Token / Secret")


def _should_mask_env_var(key_name: str, raw_value: str) -> bool:
    """Return True unless the entry is an explicitly safe short public config value."""
    val = str(raw_value or "").strip()
    if not val:
        return False
    upper_name = str(key_name or "").upper()
    if any(tok in upper_name for tok in SENSITIVE_KEY_TOKENS) or _SENSITIVE_WORD_RE.search(upper_name):
        return True
    if upper_name in SAFE_PUBLIC_KEYS and len(val) < 32:
        return False
    if "://" in val and "@" in val:
        return True
    for prefix, _, _ in _PREFIX_CATALOG:
        if val.startswith(prefix):
            return True
    if val.startswith("-----BEGIN "):
        return True
    if len(val) >= 20 and re.fullmatch(r"[A-Za-z0-9_\-+/=.:]{20,}", val):
        return True
    return False


def mask_secret_value(key_name: str, raw_value: str, prefix_len: int = 6) -> Dict[str, Any]:
    """Cloak a credential so at most `prefix_len` (default 6) identifying chars are visible."""
    val = str(raw_value or "").strip()
    provider, label = classify_secret(key_name, val)
    ref = _ref_handle(key_name, val)
    length = len(val)

    prefix_hint = ""
    if provider == "connection_uri":
        m = _SCHEME_CRED_RE.match(val)
        if m:
            prefix_hint = f"{m.group(1)}***"
        else:
            prefix_hint = val[: min(prefix_len, max(0, length // 4))] if length >= 14 else ""
    elif provider == "pem_private_key":
        prefix_hint = "-----BEGIN"
    elif length >= 14:
        bounded = max(1, min(int(prefix_len), 6, length - 8))
        prefix_hint = val[:bounded]
    elif length >= 12:
        bounded = max(1, min(4, length - 8))
        prefix_hint = val[:bounded]

    tag = f"[REDACTED:{provider}|len={length}|ref={ref}]"
    masked = f"{prefix_hint}***{tag}" if prefix_hint else tag
    return {
        "name": key_name,
        "provider": provider,
        "label": label,
        "prefix_hint": prefix_hint,
        "length": length,
        "ref": ref,
        "masked_value": masked,
    }


def _strip_matching_quotes(raw: str) -> str:
    val = raw.strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
        return val[1:-1]
    # Strip trailing unquoted shell comment (only when preceded by whitespace).
    if not (val.startswith('"') or val.startswith("'")):
        val = re.sub(r"\s+#.*$", "", val).strip()
    return val


def parse_env_entries(raw_text: str) -> List[Tuple[str, str]]:
    """Parse KEY=VALUE pairs from dotenv text without evaluating shell expansions."""
    entries: List[Tuple[str, str]] = []
    for line in str(raw_text or "").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m = _ENV_LINE_RE.match(line)
        if not m:
            continue
        entries.append((m.group(1), _strip_matching_quotes(m.group(2))))
    return entries


def cloak_env_text(raw_text: str, prefix_len: int = 6) -> Dict[str, Any]:
    """Return a zero-leak cloaked preview of dotenv content (never contains raw secrets)."""
    out_lines: List[str] = [
        "# Cloaked by T-Zero EnvCloak (raw secrets stripped; max 6-char prefix retained for provider ID)"
    ]
    variables: List[Dict[str, Any]] = []
    masked_count = 0

    for line in str(raw_text or "").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            out_lines.append(line)
            continue
        m = _ENV_LINE_RE.match(line)
        if not m:
            out_lines.append(line)
            continue

        key_name = m.group(1)
        val = _strip_matching_quotes(m.group(2))
        if _should_mask_env_var(key_name, val):
            meta = mask_secret_value(key_name, val, prefix_len=prefix_len)
            variables.append(meta)
            out_lines.append(f"{key_name}={meta['masked_value']}")
            masked_count += 1
        else:
            variables.append({
                "name": key_name,
                "provider": "public_config",
                "label": "Non-Secret Configuration",
                "prefix_hint": val,
                "length": len(val),
                "ref": "",
                "masked_value": val,
            })
            out_lines.append(f"{key_name}={val}")

    return {
        "cloaked_text": "\n".join(out_lines),
        "variables": variables,
        "total_variables": len(variables),
        "masked_variables": masked_count,
    }


def _resolve_workspace_file(target_path: str | Path, workspace_dir: str = ".") -> Path:
    ws_root = os.path.realpath(workspace_dir or ".")
    cand = str(target_path or ".env")
    resolved = os.path.realpath(cand if os.path.isabs(cand) else os.path.join(ws_root, cand))
    try:
        inside = path_within(resolved, ws_root)
    except ValueError:
        inside = False
    if not inside:
        raise ValueError(f"Access denied: env target outside workspace ({target_path})")
    return Path(resolved)


def _find_env_files(workspace_dir: str = ".") -> List[Path]:
    ws_root = Path(os.path.realpath(workspace_dir or "."))
    found: List[Path] = []
    for name in (".env", ".env.local", ".env.development", ".env.staging", ".env.production"):
        cand = ws_root / name
        if cand.is_file():
            found.append(cand)
    return found


def cloak_env_file(env_path: str | Path = ".env", workspace_dir: str = ".", prefix_len: int = 6) -> Dict[str, Any]:
    """Read a workspace-jailed dotenv file and return ONLY cloaked metadata (no raw secrets)."""
    resolved = _resolve_workspace_file(env_path, workspace_dir=workspace_dir)
    if not resolved.is_file():
        return {
            "exists": False,
            "path": resolved.name,
            "cloaked_text": "",
            "variables": [],
            "total_variables": 0,
            "masked_variables": 0,
        }
    raw = resolved.read_text(encoding="utf-8", errors="ignore")
    rep = cloak_env_text(raw, prefix_len=prefix_len)
    return {
        "exists": True,
        "path": resolved.name,
        **rep,
    }


def get_env_access_policy(workspace_dir: str = ".") -> Dict[str, Any]:
    """Read active `.env` hook access mode (`deny` [default], `ask`, or `cloaked`)."""
    env_override = os.environ.get("TZERO_ENV_ACCESS_MODE", "").strip().lower()
    if env_override in VALID_ENV_MODES:
        return {"mode": env_override, "source": "env:TZERO_ENV_ACCESS_MODE"}

    ws_root = Path(os.path.realpath(workspace_dir or "."))
    policy_path = ws_root / POLICY_FILENAME
    if policy_path.is_file():
        try:
            data = json.loads(policy_path.read_text(encoding="utf-8"))
            mode = str(data.get("mode", "deny")).strip().lower()
            if mode in VALID_ENV_MODES:
                return {"mode": mode, "source": POLICY_FILENAME, "prefix_len": int(data.get("prefix_len", 6))}
        except Exception:
            pass
    return {"mode": "deny", "source": "default", "prefix_len": 6}


def set_env_access_policy(mode: str, workspace_dir: str = ".", prefix_len: int = 6) -> Dict[str, Any]:
    """Persist `.tzero.env_policy.json` in workspace root cleanly."""
    mode_norm = str(mode or "deny").strip().lower()
    if mode_norm not in VALID_ENV_MODES:
        raise ValueError(f"Unsupported mode '{mode}'. Valid choices: {', '.join(VALID_ENV_MODES)}")
    prefix_bounded = max(0, min(6, int(prefix_len)))
    policy_path = _resolve_workspace_file(POLICY_FILENAME, workspace_dir=workspace_dir)
    payload = {
        "mode": mode_norm,
        "prefix_len": prefix_bounded,
        "never_expose_raw": True,
    }
    policy_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return {"policy_path": str(policy_path), **payload}


def inspect_env_files(root_dir: str = ".", prefix_len: int = 6) -> Dict[str, Any]:
    """Inspect all workspace dotenv files and return strictly cloaked descriptors (zero raw secrets)."""
    ws_root = os.path.realpath(root_dir or ".")
    files: List[Dict[str, Any]] = []
    total_vars = 0
    masked_vars = 0
    for env_path in _find_env_files(ws_root):
        rep = cloak_env_file(env_path.name, workspace_dir=ws_root, prefix_len=prefix_len)
        files.append(rep)
        total_vars += int(rep.get("total_variables", 0))
        masked_vars += int(rep.get("masked_variables", 0))
    return {
        "workspace_dir": ws_root,
        "files": files,
        "total_files": len(files),
        "total_variables": total_vars,
        "masked_variables": masked_vars,
        "policy": get_env_access_policy(ws_root),
    }


_TZREF_RE = re.compile(r"\b(TZREF_[0-9a-fA-F]{8})\b")
_RAW_NVAPI_RE = re.compile(r"\bnvapi-[A-Za-z0-9_-]{20,}\b")


class _ClassOrInstanceMethod:
    """Allows a helper to be called both on an EnvCloak instance and directly on EnvCloak."""

    def __init__(self, fn: Any) -> None:
        self._fn = fn

    def __get__(self, instance: Any, owner: Any = None) -> Any:
        def _bound(*args: Any, **kwargs: Any) -> Any:
            return self._fn(instance, owner, *args, **kwargs)
        return _bound


class EnvCloak:
    """Zero-Leak credential broker: loads secrets locally in-memory and scrubs any echoes."""

    def __init__(
        self,
        workspace_dir: str = ".",
        env_files: Optional[Sequence[str | Path]] = None,
        root_dir: Optional[str] = None,
    ) -> None:
        effective_dir = root_dir if root_dir is not None else workspace_dir
        self.workspace_dir = os.path.realpath(effective_dir or ".")
        self._secrets: Dict[str, str] = {}
        self._meta_by_key: Dict[str, Dict[str, Any]] = {}
        self._ref_to_key: Dict[str, str] = {}

        targets: List[Path] = (
            [_resolve_workspace_file(p, self.workspace_dir) for p in env_files]
            if env_files
            else _find_env_files(self.workspace_dir)
        )
        for path in targets:
            if not path.is_file():
                continue
            raw = path.read_text(encoding="utf-8", errors="ignore")
            for k, v in parse_env_entries(raw):
                self._secrets[k] = v
                if _should_mask_env_var(k, v):
                    meta = mask_secret_value(k, v)
                    self._meta_by_key[k] = meta
                    self._ref_to_key[meta["ref"]] = k

    def get_cloaked_summary(self) -> List[Dict[str, Any]]:
        """Return safe cloaked descriptors without raw values."""
        return [dict(meta) for meta in self._meta_by_key.values()]

    def sanitize_text(self, text: str) -> str:
        """Scrub all loaded raw, URL-encoded, and base64-encoded secrets from text."""
        if not text:
            return ""
        cleaned = str(text)
        # Replace longest secrets first to avoid partial overlapping replacements.
        items = sorted(self._meta_by_key.items(), key=lambda kv: len(self._secrets.get(kv[0], "")), reverse=True)
        for key_name, meta in items:
            raw_val = self._secrets.get(key_name, "")
            if len(raw_val) < 6:
                continue
            replacement = meta["masked_value"]
            cleaned = cleaned.replace(raw_val, replacement)
            url_enc = urllib.parse.quote(raw_val, safe="")
            if url_enc and url_enc != raw_val:
                cleaned = cleaned.replace(url_enc, replacement)
            b64_enc = base64.b64encode(raw_val.encode("utf-8", errors="ignore")).decode("ascii")
            if b64_enc and len(b64_enc) >= 8:
                cleaned = cleaned.replace(b64_enc, replacement)
        cleaned = _RAW_NVAPI_RE.sub("nvapi-***[REDACTED:nvidia_nim]", cleaned)
        return cleaned

    @_ClassOrInstanceMethod
    def scrub_text(
        instance: Optional["EnvCloak"],
        owner: Any,
        text: str,
        root_dir: Optional[str] = None,
    ) -> str:
        """Scrub raw, URL-encoded, and base64-encoded secrets from text."""
        cloak = instance if (instance is not None and root_dir is None) else owner(root_dir=root_dir or ".")
        return cloak.sanitize_text(text)

    @_ClassOrInstanceMethod
    def resolve_handle(
        instance: Optional["EnvCloak"],
        owner: Any,
        handle: str,
        root_dir: Optional[str] = None,
    ) -> Optional[Tuple[str, str]]:
        """Resolve a `TZREF_xxxxxxxx` handle strictly in-memory to `(env_name, real_value)` or `None`."""
        if not handle:
            return None
        cloak = instance if (instance is not None and root_dir is None) else owner(root_dir=root_dir or ".")
        candidate = str(handle).strip()
        if candidate.lower().startswith("bearer "):
            candidate = candidate[7:].strip()
        ref = candidate if candidate in cloak._ref_to_key else None
        if ref is None:
            m = _TZREF_RE.search(candidate)
            if m and m.group(1) in cloak._ref_to_key:
                ref = m.group(1)
        if ref is None:
            return None
        key_name = cloak._ref_to_key[ref]
        return (key_name, cloak._secrets[key_name])

    def run_with_cloaked_env(
        self,
        cmd_args: Sequence[str],
        allow_vars: Optional[Sequence[str]] = None,
        timeout: int = 120,
    ) -> Dict[str, Any]:
        """Run a command with real `.env` secrets injected in memory while scrubbing output."""
        if not cmd_args:
            raise ValueError("Missing command arguments.")
        child_env = os.environ.copy()
        allow_set = {str(v).strip() for v in allow_vars} if allow_vars else None

        injected: List[str] = []
        for key_name, raw_val in self._secrets.items():
            if allow_set is not None and key_name not in allow_set:
                continue
            child_env[key_name] = raw_val
            injected.append(key_name)

        # Resolve any TZREF_xxxxxxxx placeholder passed in command args solely inside child_env,
        # never substituting the raw secret into printed logs or responses.
        resolved_args: List[str] = []
        for arg in cmd_args:
            s_arg = str(arg)
            if s_arg in self._ref_to_key:
                k = self._ref_to_key[s_arg]
                if allow_set is None or k in allow_set:
                    resolved_args.append(self._secrets[k])
                    continue
            resolved_args.append(s_arg)

        proc = subprocess.run(
            resolved_args,
            cwd=self.workspace_dir,
            env=child_env,
            shell=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        safe_stdout = self.sanitize_text(proc.stdout or "")
        safe_stderr = self.sanitize_text(proc.stderr or "")
        return {
            "returncode": proc.returncode,
            "injected_variables": injected,
            "stdout": safe_stdout,
            "stderr": safe_stderr,
            "redacted_outputs": (safe_stdout != (proc.stdout or "")) or (safe_stderr != (proc.stderr or "")),
        }


def run_env_cli(argv: Optional[List[str]] = None) -> int:
    """CLI handler for `tzero env [inspect|mask|policy|run]`."""
    raw_args = list(argv if argv is not None else sys.argv[1:])
    if not raw_args or raw_args[0].lower() in ("-h", "--help", "help"):
        print(
            "Usage: tzero env <subcommand>\n"
            "  inspect [--file .env] [--dir .] [--json]  Show 5-6 char masked prefix view (never raw secrets)\n"
            "  policy  [--mode deny|ask|cloaked] [--dir .]\n"
            "          Configure AI hook .env access mode (ask = prompt user, deny = hard block)\n"
            "  run     [--dir .] [--allow KEY1,KEY2] -- <cmd...>\n"
            "          Execute command with real .env secrets while scrubbing stdout/stderr"
        )
        return 0

    sub = raw_args[0].lower()
    rest = raw_args[1:]

    if sub in ("inspect", "mask", "cloak"):
        p = argparse.ArgumentParser(prog="tzero env inspect")
        p.add_argument("--file", default=".env")
        p.add_argument("--dir", default=".")
        p.add_argument("--prefix-len", type=int, default=6)
        p.add_argument("--json", action="store_true")
        args = p.parse_args(rest)
        rep = cloak_env_file(args.file, workspace_dir=args.dir, prefix_len=max(0, min(6, args.prefix_len)))
        if args.json:
            print(json.dumps(rep, indent=2, ensure_ascii=False))
        else:
            if not rep["exists"]:
                print(f"[EnvCloak] No {args.file} found in {args.dir}.")
            else:
                print(f"[EnvCloak] {rep['path']} ({rep['masked_variables']}/{rep['total_variables']} masked):\n")
                print(rep["cloaked_text"])
        return 0

    if sub == "policy":
        p = argparse.ArgumentParser(prog="tzero env policy")
        p.add_argument("--mode", choices=VALID_ENV_MODES, default=None)
        p.add_argument("--dir", default=".")
        p.add_argument("--prefix-len", type=int, default=6)
        args = p.parse_args(rest)
        if args.mode:
            res = set_env_access_policy(args.mode, workspace_dir=args.dir, prefix_len=args.prefix_len)
            print(f"[EnvCloak] Policy set to '{res['mode']}' in {res['policy_path']}")
        else:
            res = get_env_access_policy(workspace_dir=args.dir)
            print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if sub in ("run", "exec"):
        if "--" in rest:
            sep = rest.index("--")
            flag_part = rest[:sep]
            cmd_part = rest[sep + 1:]
        else:
            flag_part = []
            cmd_part = rest
        p = argparse.ArgumentParser(prog="tzero env run")
        p.add_argument("--dir", default=".")
        p.add_argument("--allow", default="")
        args = p.parse_args(flag_part)
        if not cmd_part:
            print("[EnvCloak] Missing command after '--'. Example: tzero env run -- python app.py", file=sys.stderr)
            return 2
        allow = [v.strip() for v in args.allow.split(",") if v.strip()] if args.allow else None
        cloak = EnvCloak(workspace_dir=args.dir)
        res = cloak.run_with_cloaked_env(cmd_part, allow_vars=allow)
        if res["stdout"]:
            print(res["stdout"], end="" if res["stdout"].endswith("\n") else "\n")
        if res["stderr"]:
            print(res["stderr"], file=sys.stderr, end="" if res["stderr"].endswith("\n") else "\n")
        return int(res["returncode"])

    print(f"Unknown env subcommand: {sub}", file=sys.stderr)
    return 2
