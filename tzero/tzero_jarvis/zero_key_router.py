# -*- coding: utf-8 -*-
"""
JARVIS ZERO-KEY INTELLIGENCE ROUTER
-----------------------------------
Developer: Toprak Ahmet Aydoğmuş (Siber Akademi)
Version: 4.2.0

Runs keyless inference through a local Ollama API and exposes a separate web
search helper.

Network policy
--------------
* ``query_intelligence`` talks only to a local Ollama daemon
  (``127.0.0.1:11434``). If Ollama is unavailable or returns no content it
  returns ``provider: "unavailable"``. It NEVER falls back to any remote or
  third-party service, and it never places prompt content in a URL.
* ``search_duckduckgo_free`` is explicit opt-in: it runs only when a caller
  invokes it directly, uses the optional ``duckduckgo_search`` package (not a
  required dependency), and is skipped when ``TZERO_DISABLE_NETWORK=1``.
"""

import json
import os
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional


LOCAL_OLLAMA_HOST = "127.0.0.1"
LOCAL_OLLAMA_PORT = 11434
LOCAL_OLLAMA_BASE_URL = f"http://{LOCAL_OLLAMA_HOST}:{LOCAL_OLLAMA_PORT}"
ALLOWED_OLLAMA_HOSTS = frozenset({"127.0.0.1", "localhost"})
NETWORK_DISABLE_ENV = "TZERO_DISABLE_NETWORK"


class ZeroCostSecurityGuard:
    """Ücretli hiçbir modelin çağrılmamasını garanti eden güvenlik kalkanı."""
    
    FORBIDDEN_MODELS = {
        "gpt-4o", "gpt-4", "claude-3-5-sonnet", "claude-3-opus",
        "gemini-1.5-pro", "super-vl", "nemotron 3.5 super vl"
    }

    @classmethod
    def assert_free(cls, model_name: str):
        m_low = model_name.lower()
        for forbidden in cls.FORBIDDEN_MODELS:
            if forbidden in m_low:
                raise PermissionError(
                    f"[SIFIR MALİYET KALKANI]: '{model_name}' ücretli bir modeldir! "
                    f"T-Zero Jarvis ekosistemi %100 BEDAVA garantisiyle çalışır. Çağrı iptal edildi."
                )


class ZeroKeyAIRouter:
    """API Key gerektirmeyen, hatasız ve yedekli yapay zeka motoru.

    Only local Ollama is contacted for inference. There is no automatic
    third-party fallback: when Ollama is unavailable the router returns
    ``provider: "unavailable"`` without sending the prompt anywhere else.
    """

    EXTERNAL_FALLBACKS_ENABLED = False
    NETWORK_SCOPE = "local_ollama_only"
    OLLAMA_BASE_URL = LOCAL_OLLAMA_BASE_URL
    ALLOWED_OLLAMA_HOSTS = ALLOWED_OLLAMA_HOSTS

    @classmethod
    def network_policy(cls) -> Dict[str, Any]:
        """Return the effective network policy for this router."""
        return {
            "scope": cls.NETWORK_SCOPE,
            "external_fallbacks": cls.EXTERNAL_FALLBACKS_ENABLED,
            "ollama_only": True,
            "ollama_base_url": cls.OLLAMA_BASE_URL,
            "web_search_opt_in": True,
        }

    @classmethod
    def resolved_ollama_base_url(cls) -> str:
        """Return the configured Ollama base URL, but only if its host is loopback.

        A non-loopback override would make inference leave the machine, so it
        fails closed to ``LOCAL_OLLAMA_BASE_URL``.
        """
        base = (cls.OLLAMA_BASE_URL or LOCAL_OLLAMA_BASE_URL).rstrip("/")
        host = (urllib.parse.urlsplit(base).hostname or "").lower()
        if host in cls.ALLOWED_OLLAMA_HOSTS:
            return base
        return LOCAL_OLLAMA_BASE_URL

    @classmethod
    def check_ollama_available(cls) -> bool:
        """Yerel makinede Ollama'nın çalışıp çalışmadığını yoklar."""
        try:
            req = urllib.request.Request(f"{cls.resolved_ollama_base_url()}/api/tags", headers={"User-Agent": "T-Zero-Jarvis"})
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                return resp.status == 200
        except Exception:
            return False

    @classmethod
    def call_ollama(cls, prompt: str, model: str = "qwen2.5:3b") -> str:
        """Yerel Ollama servisi üzerinden tamamen internetsiz çıkarım yapar."""
        url = f"{cls.resolved_ollama_base_url()}/api/generate"
        payload = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("response", "")

    @staticmethod
    def is_network_disabled() -> bool:
        """True when the operator disabled outbound network helpers via env."""
        return os.environ.get(NETWORK_DISABLE_ENV, "").strip().lower() in ("1", "true", "yes", "on")

    @classmethod
    def search_duckduckgo_free(cls, query: str, max_results: int = 4) -> str:
        """Explicit opt-in web search via DuckDuckGo (``duckduckgo_search``).

        This helper is never used as an inference fallback: it runs only when a
        caller invokes it directly. When ``TZERO_DISABLE_NETWORK`` is truthy it
        returns a notice without importing the optional search package.
        """
        if cls.is_network_disabled():
            return "Web search is disabled because TZERO_DISABLE_NETWORK is set."
        try:
            from duckduckgo_search import DDGS
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=max_results))
                if not results:
                    return f"'{query}' için sonuç bulunamadı."
                out = []
                for idx, r in enumerate(results, 1):
                    out.append(f"{idx}. {r.get('title', '')}\n   {r.get('href', '')}\n   {r.get('body', '')}")
                return "\n\n".join(out)
        except Exception as e:
            return f"Web arama servisi ulaşılamadı ({e})"

    @classmethod
    def query_intelligence(cls, prompt: str, system_prompt: Optional[str] = None) -> Dict[str, Any]:
        """Return an Ollama completion or report that local inference is unavailable.

        No remote fallback is attempted: when the local Ollama daemon is not
        reachable (or returns empty content) the prompt is not sent anywhere
        and the result is ``provider: "unavailable"`` with ``fallback: "none"``.
        """
        sys_p = system_prompt or "Sen Siber Akademi T-Zero Jarvis otonom yazılım mühendisisin."

        # 1. Yerel Ollama (Maksimum Gizlilik & Sıfır İnternet) — tek ağ hedefi.
        if cls.check_ollama_available():
            try:
                ans = cls.call_ollama(f"{sys_p}\n\nKullanıcı: {prompt}")
                if ans.strip():
                    return {
                        "provider": "ollama_local",
                        "model": "local-qwen/llama",
                        "cost": "0.00$",
                        "response": ans,
                        "fallback": "none",
                        "network_scope": cls.NETWORK_SCOPE,
                    }
            except Exception:
                pass

        return {
            "provider": "unavailable",
            "model": "",
            "cost": "0.00$",
            "response": "Local Ollama is unavailable or returned no response.",
            "fallback": "none",
            "network_scope": cls.NETWORK_SCOPE,
        }

    route_query = query_intelligence

ZeroKeyRouter = ZeroKeyAIRouter
ZeroCostModelRouter = ZeroKeyAIRouter

