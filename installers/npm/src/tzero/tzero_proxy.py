# -*- coding: utf-8 -*-
"""T-Zero Live Context Proxy (Zero-Config Transparent Token Reducer).

Acts as a local reverse proxy for OpenAI / Anthropic / Gemini compatible APIs.
Intercepts outbound code blocks or context payloads, compresses them via AST,
and transparently forwards to the upstream provider, slashing prompt tokens on the fly.
"""

from __future__ import annotations

import argparse
import base64
import http.server
import json
import logging
import re
import socketserver
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional, Tuple

try:
    from tzero.tzero_env_cloak import EnvCloak
except ImportError:
    from tzero_env_cloak import EnvCloak

logger = logging.getLogger("tzero.proxy")


class LiveContextPruner:
    """Detects and prunes source code in message payloads."""

    @staticmethod
    def prune_payload(payload: Dict[str, Any], threshold_lines: int = 15) -> Tuple[Dict[str, Any], int]:
        """Prunes large code blocks in payload messages. Returns (pruned_payload, tokens_saved_estimate)."""
        from tzero.tzero_polyglot import PolyglotTokenReducer

        reducer = PolyglotTokenReducer()
        messages = payload.get("messages", [])
        if not isinstance(messages, list):
            return payload, 0

        tokens_saved = 0
        new_messages = []

        code_block_pattern = re.compile(r"```([a-zA-Z0-9_\-\+]*)\n(.*?)```", re.DOTALL)

        for msg in messages:
            if not isinstance(msg, dict):
                new_messages.append(msg)
                continue

            content = msg.get("content")
            if not isinstance(content, str):
                new_messages.append(msg)
                continue

            def _replace_block(match: re.Match) -> str:
                nonlocal tokens_saved
                lang = match.group(1).lower().strip() or "python"
                code = match.group(2)
                lines = code.strip().split("\n")
                if len(lines) >= threshold_lines:
                    ext_map = {
                        "python": "py", "py": "py",
                        "javascript": "js", "js": "js",
                        "typescript": "ts", "ts": "ts",
                        "rust": "rs", "rs": "rs",
                        "go": "go", "golang": "go",
                    }
                    ext = ext_map.get(lang, "py")
                    fake_filename = f"snippet.{ext}"
                    try:
                        reduced = reducer.reduce_code(code, filename=fake_filename)
                        if len(reduced) < len(code):
                            saved_chars = len(code) - len(reduced)
                            tokens_saved += max(1, saved_chars // 4)
                            return f"```{lang}\n{reduced}\n```"
                    except Exception:
                        pass
                return match.group(0)

            pruned_content = code_block_pattern.sub(_replace_block, content)
            new_msg = dict(msg)
            new_msg["content"] = pruned_content
            new_messages.append(new_msg)

        new_payload = dict(payload)
        new_payload["messages"] = new_messages
        return new_payload, tokens_saved


class ContextProxyHandler(http.server.BaseHTTPRequestHandler):
    """HTTP handler that intercepts /v1/chat/completions with strict request bounds."""

    MAX_BODY_BYTES = 2 * 1024 * 1024  # 2 MiB max JSON payload
    MAX_REJECT_DRAIN_BYTES = 8 * 1024 * 1024  # Bound unread TCP drain on 413 to avoid Winsock RST
    REQUEST_TIMEOUT = 10.0

    def setup(self) -> None:
        super().setup()
        try:
            self.connection.settimeout(self.REQUEST_TIMEOUT)
        except Exception:
            pass

    def log_message(self, format: str, *args: Any) -> None:
        pass  # quiet

    def _drain_rejected_body(self, content_length: int) -> None:
        """Briefly drain bounded unread bytes so TCP close sends FIN instead of RST."""
        to_drain = min(max(0, content_length), self.MAX_REJECT_DRAIN_BYTES)
        if to_drain <= 0:
            return
        deadline = time.monotonic() + 0.5
        try:
            self.connection.settimeout(0.1)
            remaining = to_drain
            while remaining > 0 and time.monotonic() < deadline:
                chunk = self.rfile.read1(min(remaining, 65536)) if hasattr(self.rfile, "read1") else self.rfile.read(min(remaining, 65536))
                if not chunk:
                    break
                remaining -= len(chunk)
        except Exception:
            pass

    def _send_json_error(self, code: int, msg: str, drain_bytes: int = 0) -> None:
        err_msg = json.dumps({"error": msg}).encode("utf-8")
        self.close_connection = True
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(err_msg)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(err_msg)
        self.wfile.flush()
        if drain_bytes > 0:
            self._drain_rejected_body(drain_bytes)

    def _get_upstream_base(self) -> str:
        hdr = (self.headers.get("X-TZero-Upstream") or "").strip()
        if hdr:
            return hdr
        return (getattr(self.server, "upstream_url", None) or "").strip()

    @staticmethod
    def _build_upstream_url(upstream_base: str, req_path: str) -> str:
        parsed = urllib.parse.urlparse(upstream_base)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
            raise ValueError(f"Unsupported upstream URL: {upstream_base}")
        path_only, sep, query = req_path.partition("?")
        base = upstream_base.rstrip("/")
        rel = path_only if path_only.startswith("/") else f"/{path_only}"
        if base.endswith("/v1") and rel.startswith("/v1/"):
            rel = rel[3:]
        elif base.endswith("/v1") and rel == "/v1":
            rel = ""
        elif rel != "/" and base.endswith(rel):
            rel = ""
        return f"{base}{rel}{sep}{query}" if sep else f"{base}{rel}"

    def _get_env_cloak(self) -> EnvCloak:
        cloak = getattr(self.server, "env_cloak", None)
        if cloak is not None:
            return cloak
        ws_dir = getattr(self.server, "workspace_dir", ".") or "."
        return EnvCloak(root_dir=ws_dir)

    @staticmethod
    def _scrub_secret_variants(text: str, cloak: EnvCloak, resolved_secret: Optional[str] = None) -> str:
        cleaned = cloak.scrub_text(text)
        if resolved_secret and len(resolved_secret) >= 6:
            cleaned = cleaned.replace(resolved_secret, "***[REDACTED]***")
            url_enc = urllib.parse.quote(resolved_secret, safe="")
            if url_enc and url_enc != resolved_secret:
                cleaned = cleaned.replace(url_enc, "***[REDACTED]***")
            b64_enc = base64.b64encode(resolved_secret.encode("utf-8", errors="ignore")).decode("ascii")
            if b64_enc and len(b64_enc) >= 8:
                cleaned = cleaned.replace(b64_enc, "***[REDACTED]***")
        return cleaned

    def _resolve_outbound_headers(
        self,
        upstream_url: str,
        cloak: EnvCloak,
        has_body: bool = True,
    ) -> Tuple[Dict[str, str], Optional[str]]:
        out_headers: Dict[str, str] = {}
        if has_body:
            out_headers["Content-Type"] = self.headers.get("Content-Type", "application/json")

        env_key_hdr = (self.headers.get("X-TZero-Env-Key") or "").strip()
        auth_hdr = (self.headers.get("Authorization") or "").strip()
        nvidia_hdr = (self.headers.get("X-Nvidia-Api-Key") or "").strip()

        resolved_name: Optional[str] = None
        resolved_secret: Optional[str] = None
        saw_handle = False

        for candidate in (env_key_hdr, auth_hdr, nvidia_hdr):
            if not candidate:
                continue
            if "TZREF_" in candidate:
                saw_handle = True
                res = cloak.resolve_handle(candidate)
                if res is not None:
                    resolved_name, resolved_secret = res
                    break

        if saw_handle and resolved_secret is None:
            raise PermissionError("Unresolved TZREF credential handle")

        if resolved_secret is not None:
            out_headers["Authorization"] = f"Bearer {resolved_secret}"
            from urllib.parse import urlsplit
            _host = (urlsplit(upstream_url).hostname or "").lower()
            is_nvidia = (
                resolved_secret.startswith("nvapi-")
                or _host == "nvidia.com"
                or _host.endswith(".nvidia.com")
                or (resolved_name is not None and ("nvidia" in resolved_name.lower() or "nim" in resolved_name.lower()))
            )
            if is_nvidia:
                out_headers["X-Nvidia-Api-Key"] = resolved_secret
        else:
            if auth_hdr:
                out_headers["Authorization"] = auth_hdr
            if nvidia_hdr:
                out_headers["X-Nvidia-Api-Key"] = nvidia_hdr

        return out_headers, resolved_secret

    def _forward_upstream(
        self,
        method: str,
        upstream_base: str,
        body_bytes: Optional[bytes] = None,
        saved_tokens: int = 0,
    ) -> None:
        cloak = self._get_env_cloak()
        resolved_secret: Optional[str] = None
        try:
            target_url = self._build_upstream_url(upstream_base, self.path)
            out_headers, resolved_secret = self._resolve_outbound_headers(
                target_url,
                cloak,
                has_body=body_bytes is not None,
            )
        except PermissionError as exc:
            self._send_json_error(401, self._scrub_secret_variants(str(exc), cloak, resolved_secret))
            return
        except ValueError as exc:
            self._send_json_error(400, self._scrub_secret_variants(str(exc), cloak, resolved_secret))
            return

        timeout = float(getattr(self.server, "upstream_timeout", 30.0) or 30.0)
        req = urllib.request.Request(
            target_url,
            data=body_bytes,
            headers=out_headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw_resp = resp.read()
                resp_text = raw_resp.decode("utf-8", errors="replace")
                safe_text = self._scrub_secret_variants(resp_text, cloak, resolved_secret)
                safe_bytes = safe_text.encode("utf-8")
                content_type = resp.headers.get("Content-Type", "application/json")
                self.send_response(resp.status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(safe_bytes)))
                self.send_header("X-TZero-Saved-Tokens", str(saved_tokens))
                self.send_header("X-TZero-Cloaked", "1" if resolved_secret else "0")
                self.end_headers()
                self.wfile.write(safe_bytes)
        except urllib.error.HTTPError as http_err:
            try:
                err_raw = http_err.read()
            except Exception:
                err_raw = b""
            err_text = err_raw.decode("utf-8", errors="replace") if err_raw else str(http_err)
            safe_err = self._scrub_secret_variants(err_text, cloak, resolved_secret)
            safe_bytes = safe_err.encode("utf-8")
            content_type = (
                http_err.headers.get("Content-Type", "application/json")
                if http_err.headers
                else "application/json"
            )
            self.close_connection = True
            self.send_response(http_err.code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(safe_bytes)))
            self.send_header("X-TZero-Saved-Tokens", str(saved_tokens))
            self.send_header("X-TZero-Cloaked", "1" if resolved_secret else "0")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(safe_bytes)
            self.wfile.flush()
        except TimeoutError:
            self._send_json_error(504, "Upstream request timed out")
        except Exception as exc:
            safe_msg = self._scrub_secret_variants(str(exc), cloak, resolved_secret)
            self._send_json_error(502, f"Upstream forwarding error: {safe_msg}")

    def do_GET(self) -> None:
        upstream_base = self._get_upstream_base()
        if not upstream_base:
            self._send_json_error(405, "GET requires upstream forwarding mode")
            return
        sem = getattr(self.server, "concurrency_semaphore", None)
        acquired = False
        if sem is not None:
            acquired = sem.acquire(blocking=False)
            if not acquired:
                self._send_json_error(503, "Too many concurrent requests")
                return
        try:
            self._forward_upstream("GET", upstream_base, body_bytes=None, saved_tokens=0)
        finally:
            if sem is not None and acquired:
                sem.release()

    def do_POST(self) -> None:
        sem = getattr(self.server, "concurrency_semaphore", None)
        acquired = False
        if sem is not None:
            acquired = sem.acquire(blocking=False)
            if not acquired:
                self._send_json_error(503, "Too many concurrent requests")
                return

        try:
            raw_len = self.headers.get("Content-Length")
            if raw_len is None:
                self._send_json_error(411, "Content-Length header required")
                return
            try:
                content_length = int(raw_len)
            except ValueError:
                self._send_json_error(400, "Invalid Content-Length header")
                return
            if content_length < 0:
                self._send_json_error(400, "Negative Content-Length rejected")
                return
            if content_length > self.MAX_BODY_BYTES:
                self._send_json_error(
                    413,
                    f"Payload exceeds {self.MAX_BODY_BYTES} byte limit",
                    drain_bytes=content_length,
                )
                return

            raw_bytes = bytearray()
            remaining = content_length
            while remaining > 0:
                chunk = self.rfile.read(min(remaining, 65536))
                if not chunk:
                    self._send_json_error(400, "Truncated request body")
                    return
                raw_bytes.extend(chunk)
                remaining -= len(chunk)

            body = raw_bytes.decode("utf-8", errors="replace")
            data = json.loads(body)
            pruned_data, saved = LiveContextPruner.prune_payload(data)

            upstream_base = self._get_upstream_base()
            if upstream_base:
                forward_bytes = json.dumps(pruned_data).encode("utf-8")
                self._forward_upstream("POST", upstream_base, body_bytes=forward_bytes, saved_tokens=saved)
                return

            resp = {
                "id": "tzero-proxy-intercept",
                "object": "chat.completion",
                "status": "pruned",
                "estimated_tokens_saved": saved,
                "payload": pruned_data,
            }
            resp_bytes = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp_bytes)))
            self.send_header("X-TZero-Saved-Tokens", str(saved))
            self.end_headers()
            self.wfile.write(resp_bytes)
        except TimeoutError:
            try:
                self._send_json_error(408, "Request body read timed out")
            except Exception:
                pass
        except Exception as exc:
            try:
                self._send_json_error(400, str(exc))
            except Exception:
                pass
        finally:
            if sem is not None and acquired:
                sem.release()


class _BoundedThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address: Tuple[str, int],
        handler_cls: Any,
        max_concurrent: int = 16,
        upstream_url: Optional[str] = None,
        workspace_dir: str = ".",
        env_cloak: Optional[EnvCloak] = None,
        upstream_timeout: float = 30.0,
    ):
        self.concurrency_semaphore = threading.Semaphore(max(1, int(max_concurrent)))
        self.upstream_url = upstream_url
        self.workspace_dir = workspace_dir
        self.env_cloak = env_cloak
        self.upstream_timeout = upstream_timeout
        super().__init__(server_address, handler_cls)


def start_context_proxy(
    host: str = "127.0.0.1",
    port: int = 7350,
    max_concurrent: int = 16,
    upstream_url: Optional[str] = None,
    workspace_dir: str = ".",
    env_cloak: Optional[EnvCloak] = None,
    upstream_timeout: float = 30.0,
) -> socketserver.TCPServer:
    """Start local transparent context optimizer proxy with optional blind EnvCloak upstream forwarding."""
    server = _BoundedThreadingHTTPServer(
        (host, port),
        ContextProxyHandler,
        max_concurrent=max_concurrent,
        upstream_url=upstream_url,
        workspace_dir=workspace_dir,
        env_cloak=env_cloak,
        upstream_timeout=upstream_timeout,
    )
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    return server


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="T-Zero Live Context & Blind EnvCloak Proxy")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host")
    parser.add_argument("--port", type=int, default=7350, help="Bind port")
    parser.add_argument("--upstream", default=None, help="Optional upstream API base URL (e.g. https://integrate.api.nvidia.com/v1)")
    parser.add_argument("--dir", "--workspace", dest="workspace_dir", default=".", help="Workspace directory containing .env")
    parser.add_argument("--max-concurrent", type=int, default=16, help="Max concurrent requests")
    args = parser.parse_args(argv)

    srv = start_context_proxy(
        host=args.host,
        port=args.port,
        max_concurrent=args.max_concurrent,
        upstream_url=args.upstream,
        workspace_dir=args.workspace_dir,
    )
    mode = f"blind upstream -> {args.upstream}" if args.upstream else "local AST prune-only"
    print(f"[T-Zero Proxy] Listening on http://{args.host}:{srv.server_address[1]} ({mode})")
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        srv.shutdown()
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
