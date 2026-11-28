#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T-Zero Benchmark & Live Laboratory Server
Hosts the benchmark dashboard locally on http://127.0.0.1:8080 and opens browser.

Extra JSON API (read-only, served from cortex_caps.json):
  GET /api/health                       -> server status and capability count
  GET /api/capabilities                 -> all capabilities
      ?status=ACTIVE  &tier=T-2  &tag=ast  &q=text   (all filters optional, AND-combined)
  GET /api/capabilities/summary         -> counts by status, tier and pillar

Flags:
  --port N        listen port (default 8080; falls back to 8085 if busy)
  --no-browser    do not open the dashboard in a browser
"""

import argparse
import json
import os
import sys
import webbrowser
import http.server
import socketserver
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

# Safe utf-8 stdout for Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PORT = 8080
FALLBACK_PORT = 8085
SITE_DIR = Path(__file__).resolve().parent
CAPS_FILE = SITE_DIR / "cortex_caps.json"


def load_capabilities(path: Path = CAPS_FILE) -> List[Dict[str, Any]]:
    """Loads the capability catalog; returns [] if missing or unreadable."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def filter_capabilities(caps: List[Dict[str, Any]], params: Dict[str, List[str]]) -> List[Dict[str, Any]]:
    """Applies AND-combined filters: status, tier, tag (exact, case-insensitive) and q (name/description substring)."""
    def first(key: str) -> str:
        values = params.get(key) or [""]
        return values[0].strip()

    status = first("status").upper()
    tier = first("tier").upper()
    tag = first("tag").lower()
    query = first("q").lower()

    out = []
    for cap in caps:
        if status and str(cap.get("status", "")).upper() != status:
            continue
        if tier and str(cap.get("tier", "")).upper() != tier:
            continue
        if tag and tag not in [str(t).lower() for t in cap.get("tags", [])]:
            continue
        if query:
            haystack = f"{cap.get('name', '')} {cap.get('description', '')}".lower()
            if query not in haystack:
                continue
        out.append(cap)
    return out


def summarize_capabilities(caps: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "total": len(caps),
        "by_status": dict(Counter(str(c.get("status", "UNKNOWN")) for c in caps)),
        "by_tier": dict(Counter(str(c.get("tier", "UNKNOWN")) for c in caps)),
        "by_pillar": dict(Counter(str(c.get("pillar", "UNKNOWN")) for c in caps)),
    }


def build_api_response(path: str, caps: Optional[List[Dict[str, Any]]] = None,
                       port: int = PORT) -> Tuple[int, Dict[str, Any]]:
    """Pure routing for the JSON API. Returns (http_status, payload). Non-/api paths return 404."""
    parsed = urlparse(path)
    route = parsed.path.rstrip("/") or "/"
    if caps is None:
        caps = load_capabilities()

    if route == "/api/health":
        return 200, {"status": "ok", "port": port, "capabilities": len(caps)}
    if route == "/api/capabilities":
        items = filter_capabilities(caps, parse_qs(parsed.query))
        return 200, {"count": len(items), "items": items}
    if route == "/api/capabilities/summary":
        return 200, summarize_capabilities(caps)
    return 404, {"error": "not_found", "path": parsed.path}


class CustomHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(SITE_DIR), **kwargs)

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802 (stdlib naming)
        if urlparse(self.path).path.startswith("/api/"):
            status, payload = build_api_response(self.path, port=self.server.server_address[1])
            self._send_json(status, payload)
            return
        super().do_GET()


def _serve(port: int, open_browser: bool) -> None:
    url = f"http://127.0.0.1:{port}"
    with socketserver.TCPServer(("127.0.0.1", port), CustomHandler) as httpd:
        if open_browser:
            try:
                webbrowser.open(url)
            except Exception:
                pass
        httpd.serve_forever()


def start_server(port: int = PORT, open_browser: bool = True) -> None:
    os.chdir(SITE_DIR)
    url = f"http://127.0.0.1:{port}"

    print("=" * 60)
    print("SIBER AKADEMI - T-ZERO BENCHMARK & ANALYTICS LABORATORY")
    print(f"Server URL: {url}")
    print(f"JSON API:   {url}/api/health, /api/capabilities, /api/capabilities/summary")
    print("=" * 60)

    try:
        _serve(port, open_browser)
    except OSError as e:
        if "address already in use" in str(e).lower() or getattr(e, "errno", None) in (98, 10048):
            print(f"Port {port} in use, trying {FALLBACK_PORT}...")
            _serve(FALLBACK_PORT, open_browser)
        else:
            raise e


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="T-Zero benchmark & analytics lab server")
    parser.add_argument("--port", type=int, default=PORT, help="listen port (default 8080)")
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    args = parser.parse_args(argv)
    start_server(port=args.port, open_browser=not args.no_browser)


if __name__ == "__main__":
    main()
