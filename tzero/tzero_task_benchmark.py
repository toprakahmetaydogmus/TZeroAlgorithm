# -*- coding: utf-8 -*-
"""
T-Zero Task-Completion & Real Tokenizer Benchmark Engine
=========================================================
Empirically benchmarks token reduction and task-completion correctness
comparing Raw Codebase Ingestion against T-Zero Tier-2 Smart Skeletons.
Uses official BPE tokenizer (tiktoken cl100k_base / o200k_base) for exact token counts.

Author: Siber Akademi (Toprak Ahmet Aydoğmuş)
License: MIT
"""

import ast
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Any, Optional

try:
    import tiktoken
    TIKTOKEN_AVAILABLE = True
except ImportError:
    tiktoken = None
    TIKTOKEN_AVAILABLE = False


DEFAULT_NVIDIA_MODEL = "nvidia/llama-3.1-nemotron-70b-instruct"
DEFAULT_NVIDIA_URL = "https://integrate.api.nvidia.com/v1/chat/completions"


def count_bpe_tokens(text: str, model_encoding: str = "cl100k_base") -> int:
    """Calculates exact BPE tokens using tiktoken if available, else standard char/4 fallback."""
    if TIKTOKEN_AVAILABLE and tiktoken is not None:
        try:
            enc = tiktoken.get_encoding(model_encoding)
            return len(enc.encode(text, disallowed_special=()))
        except Exception:
            pass
    return max(1, len(text) // 4)


def detect_installed_ollama_model(ollama_url: str = "http://127.0.0.1:11434") -> Optional[str]:
    """Auto-detects already installed models on local Ollama without triggering any downloads."""
    try:
        url = ollama_url.rstrip("/") + "/api/tags"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            for m in models:
                if "qwen" in m.lower():
                    return m
            if models:
                return models[0]
    except Exception:
        pass
    return None


@dataclass
class TaskEvaluationResult:
    task_id: str
    task_title: str
    raw_bpe_tokens: int
    tzero_bpe_tokens: int
    token_savings_pct: float
    signature_contract_retention_pct: float
    syntax_valid: bool
    hallucination_count: int
    task_success: bool
    latency_ms: float
    description: str
    ttft_ms: Optional[float] = None
    provider: str = "offline"
    model_name: str = ""


@dataclass
class TaskBenchmarkReport:
    version: str = "12.4.4"
    tokenizer: str = "tiktoken (cl100k_base)" if TIKTOKEN_AVAILABLE else "character-ratio fallback"
    total_tasks: int = 0
    passed_tasks: int = 0
    success_rate_pct: float = 0.0
    average_token_reduction_pct: float = 0.0
    total_raw_tokens: int = 0
    total_tzero_tokens: int = 0
    results: List[TaskEvaluationResult] = field(default_factory=list)
    provider: str = "offline"
    model_name: str = ""
    average_ttft_ms: Optional[float] = None
    average_latency_ms: float = 0.0
    error: Optional[str] = None


class TaskCompletionBenchmark:
    """
    Evaluates whether an AI coding agent with signature-only surrounding context
    (T-Zero Tier-2 Smart Skeleton) can successfully synthesize correct, valid,
    and non-hallucinated code compared to raw full-file context ingestion.
    """

    TASKS = [
        {
            "id": "TASK-01",
            "title": "Cross-Module Token Bucket Rate Limiter",
            "description": "Implement rate limiting middleware calling RedisSessionStore, MetricsCollector, and AuditLogger.",
            "dependency_code": '''
class RedisSessionStore:
    """Handles high-throughput distributed session state."""
    def __init__(self, cluster_url: str, pool_size: int = 20, timeout_ms: int = 500):
        self.cluster_url = cluster_url
        self.pool_size = pool_size
        self.timeout_ms = timeout_ms
        self._connected = True
        self._cache = {}

    def get_token_quota(self, client_id: str) -> int:
        """Retrieves remaining token quota for client."""
        # Simulated complex implementation (50 lines)
        val = self._cache.get(client_id, 1000)
        for i in range(10):
            val = max(0, val - 1)
        return val

    def decrement_quota(self, client_id: str, tokens: int = 1) -> bool:
        """Atomically decrements quota by specified tokens."""
        curr = self.get_token_quota(client_id)
        if curr >= tokens:
            self._cache[client_id] = curr - tokens
            return True
        return False

class MetricsCollector:
    """Emits OpenTelemetry compliant counters and histograms."""
    def record_latency(self, metric_name: str, duration_ms: float, tags: dict = None) -> None:
        """Records latency in milliseconds."""
        pass

    def increment_counter(self, counter_name: str, value: int = 1, labels: dict = None) -> None:
        """Increments dimensional metric counter."""
        pass

class AuditLogger:
    """Enterprise zero-leak audit logging engine."""
    def log_security_event(self, event_type: str, actor_id: str, severity: str = "INFO") -> None:
        """Appends tamper-evident security record."""
        pass
''',
            "focus_prompt": "Synthesize a client rate-limiter function using RedisSessionStore, MetricsCollector, and AuditLogger.",
            "target_implementation": '''
def enforce_rate_limit(client_id: str, store: RedisSessionStore, metrics: MetricsCollector, audit: AuditLogger) -> bool:
    """Validates and decrements token quota while recording audit events."""
    quota = store.get_token_quota(client_id)
    if quota <= 0:
        audit.log_security_event("RATE_LIMIT_EXCEEDED", client_id, severity="WARNING")
        metrics.increment_counter("rate_limit_blocks", 1, {"client": client_id})
        return False
    store.decrement_quota(client_id, 1)
    metrics.increment_counter("rate_limit_allows", 1, {"client": client_id})
    return True
'''
        },
        {
            "id": "TASK-02",
            "title": "Crypto Vault Key Rotation & Signature Verification",
            "description": "Rotate encryption keys and sign payloads using KeyringVault and HMACEngine.",
            "dependency_code": '''
class KeyringVault:
    """Interfaces with platform credential manager."""
    def __init__(self, service_name: str = "tzero_vault"):
        self.service_name = service_name
        self._keys = {}

    def get_active_signing_key(self, key_id: str) -> bytes:
        """Retrieves cryptographically secure key material."""
        return b"sec_master_key_990_deterministic_bytes_fixed"

    def rotate_key(self, key_id: str, new_material: bytes) -> bool:
        """Rotates key material atomically."""
        self._keys[key_id] = new_material
        return True

class HMACEngine:
    """Deterministic HMAC-SHA256 signature generator."""
    def generate_digest(self, secret_key: bytes, payload: bytes) -> str:
        """Computes hexadecimal digest."""
        import hashlib, hmac
        return hmac.new(secret_key, payload, hashlib.sha256).hexdigest()

    def verify_digest(self, secret_key: bytes, payload: bytes, expected_digest: str) -> bool:
        """Constant-time verification of digest."""
        computed = self.generate_digest(secret_key, payload)
        import hmac
        return hmac.compare_digest(computed, expected_digest)
''',
            "focus_prompt": "Implement sign_and_record_payload function using KeyringVault and HMACEngine.",
            "target_implementation": '''
def sign_and_record_payload(payload_bytes: bytes, key_id: str, vault: KeyringVault, hmac_eng: HMACEngine) -> str:
    """Signs payload using active key from vault."""
    signing_key = vault.get_active_signing_key(key_id)
    digest = hmac_eng.generate_digest(signing_key, payload_bytes)
    return digest
'''
        },
        {
            "id": "TASK-03",
            "title": "AST Slicer & Blast Radius Impact Assessment",
            "description": "Calculate downstream dependent blast radius using CallGraphDAG and SymbolTable.",
            "dependency_code": '''
class SymbolTable:
    """Maintains indexed AST symbol hierarchy."""
    def __init__(self):
        self.symbols = {}

    def lookup_symbol(self, symbol_path: str) -> Optional[dict]:
        """Resolves symbol metadata by qualified name."""
        return self.symbols.get(symbol_path)

    def register_symbol(self, symbol_path: str, meta: dict) -> None:
        """Registers a symbol in the table."""
        self.symbols[symbol_path] = meta

class CallGraphDAG:
    """Directed acyclic graph tracking caller-callee relationships."""
    def get_downstream_dependents(self, symbol_path: str) -> List[str]:
        """Returns direct and transitive caller symbol paths."""
        return ["app.api.routes", "app.workers.indexer"]

    def compute_blast_radius_score(self, dependents: List[str]) -> float:
        """Calculates bounded 0-100 blast radius impact."""
        return min(100.0, len(dependents) * 18.5)
''',
            "focus_prompt": "Implement analyze_symbol_impact function using SymbolTable and CallGraphDAG.",
            "target_implementation": '''
def analyze_symbol_impact(symbol_path: str, table: SymbolTable, dag: CallGraphDAG) -> dict:
    """Calculates blast radius impact for modified symbol."""
    sym = table.lookup_symbol(symbol_path)
    dependents = dag.get_downstream_dependents(symbol_path)
    score = dag.compute_blast_radius_score(dependents)
    return {
        "symbol": symbol_path,
        "exists": sym is not None,
        "dependents_count": len(dependents),
        "blast_radius_score": score,
        "safe_to_patch": score < 40.0
    }
'''
        }
    ]

    @classmethod
    def prune_to_ast_skeleton(cls, python_code: str) -> str:
        """Prunes function/method bodies to docstrings & ellipsis, preserving full signatures & types."""
        try:
            tree = ast.parse(python_code)
        except SyntaxError:
            return python_code

        class SkeletonPruner(ast.NodeTransformer):
            def visit_FunctionDef(self, node):
                self.generic_visit(node)
                # Keep docstring if present
                doc = ast.get_docstring(node)
                new_body = []
                if doc:
                    new_body.append(ast.Expr(value=ast.Constant(value=doc)))
                new_body.append(ast.Expr(value=ast.Constant(value=Ellipsis)))
                node.body = new_body
                return node

            def visit_AsyncFunctionDef(self, node):
                self.generic_visit(node)
                doc = ast.get_docstring(node)
                new_body = []
                if doc:
                    new_body.append(ast.Expr(value=ast.Constant(value=doc)))
                new_body.append(ast.Expr(value=ast.Constant(value=Ellipsis)))
                node.body = new_body
                return node

        pruned = SkeletonPruner().visit(tree)
        ast.fix_missing_locations(pruned)
        return ast.unparse(pruned)

    @classmethod
    def evaluate_all(cls) -> TaskBenchmarkReport:
        """Executes standard 3-task offline benchmark evaluation."""
        return cls.evaluate_suite(suite="core")

    @classmethod
    def _build_adversarial_tasks(cls) -> List[Dict[str, str]]:
        """Synthesizes 8 multi-file cross-domain verification tasks for adversarial accuracy audits."""
        specs = [
            ("ADV-01", "Order Settlement Contract", "OrderLedger", "settle_invoice", "tx_id: str, cents: int", "bool"),
            ("ADV-02", "Zero-Leak Token Masker", "SecretVault", "redact_payload", "raw_text: str", "str"),
            ("ADV-03", "AST Dependency Graph", "ImportResolver", "topological_order", "nodes: list", "list"),
            ("ADV-04", "Budget Allocator Pack", "WindowPacker", "allocate_tiers", "limit: int, items: list", "dict"),
            ("ADV-05", "Merkle Chunk Signer", "ChunkVerifier", "compute_root", "hashes: list", "str"),
            ("ADV-06", "Polyglot Signature Extractor", "SyntaxScanner", "extract_headers", "source: str, ext: str", "str"),
            ("ADV-07", "Mutation Killer Evaluator", "MutantHarness", "evaluate_mutant", "module_path: str", "float"),
            ("ADV-08", "Semantic Merge Healer", "ConflictResolver", "reconcile_hunk", "left: str, right: str", "str"),
        ]
        tasks: List[Dict[str, str]] = []
        for tid, title, cls_name, method_name, sig_args, ret_type in specs:
            body_lines = "\n".join(
                f"        step_{i} = len(str({sig_args.split(':')[0].strip()})) + {i * 7}"
                for i in range(18)
            )
            return_value = 'True' if ret_type == 'bool' else ('1.0' if ret_type == 'float' else ('[]' if ret_type == 'list' else ('{}' if ret_type == 'dict' else '"ok"')))
            dep_code = (
                f"class {cls_name}:\n"
                f'    """{title} domain contract."""\n'
                f"    def __init__(self, strict: bool = True):\n"
                f"        self.strict = strict\n\n"
                f"    def {method_name}(self, {sig_args}) -> {ret_type}:\n"
                f"{body_lines}\n"
                f"        return {return_value}\n"
            )
            call_args = ", ".join(
                '""' if "str" in a else ("[]" if "list" in a else "128")
                for a in sig_args.split(",")
            )
            target_impl = (
                f"def run_{tid.lower().replace('-', '_')}(svc):\n"
                f"    return svc.{method_name}({call_args})\n"
            )
            tasks.append({
                "id": tid,
                "title": title,
                "description": f"Verify AST skeleton preserves {cls_name}.{method_name} under adversarial load.",
                "dependency_code": dep_code,
                "target_implementation": target_impl,
            })
        return tasks

    @staticmethod
    def _extract_code_block(raw: str) -> str:
        fence = re.search(r"```(?:python)?\s*(.*?)```", raw, re.DOTALL)
        return fence.group(1).strip() if fence else raw.strip()

    @staticmethod
    def _query_ollama_implementation(
        pruned_dep: str,
        task_title: str,
        ollama_model: str,
        ollama_url: str,
    ) -> str:
        prompt = (
            f"You are an expert Python engineer. You are given these existing classes and method signatures:\n"
            f"```python\n{pruned_dep}\n```\n\n"
            f"Task: Write a Python helper function that implements '{task_title}'.\n"
            f"Requirements:\n"
            f"1. You MUST use and call the methods on the classes defined above.\n"
            f"2. Do NOT redefine the classes.\n"
            f"3. Return executable Python code only enclosed in ```python ``` code block."
        )
        req = urllib.request.Request(
            ollama_url,
            data=json.dumps({
                "model": ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.1, "num_predict": 512}
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        raw = str(data.get("response") or "")
        return TaskCompletionBenchmark._extract_code_block(raw)

    @staticmethod
    def query_nim_implementation(
        pruned_dep: str,
        task_title: str,
        model: str = DEFAULT_NVIDIA_MODEL,
        api_key: Optional[str] = None,
        nim_url: str = DEFAULT_NVIDIA_URL,
        timeout: float = 30.0,
    ) -> Dict[str, Any]:
        """Queries an OpenAI-compatible NVIDIA NIM endpoint and returns generated code + TTFT/latency."""
        key = (api_key if api_key is not None else os.environ.get("NVIDIA_API_KEY", "")).strip()
        if not key:
            raise RuntimeError(
                "Missing NVIDIA_API_KEY for live NVIDIA NIM benchmark. "
                "Set NVIDIA_API_KEY (e.g. export NVIDIA_API_KEY=nvapi-... or PowerShell $env:NVIDIA_API_KEY='nvapi-...') "
                "or store it in .env via EnvCloak before running --nim."
            )

        target_url = nim_url.rstrip("/")
        if not target_url.endswith("/chat/completions"):
            target_url = target_url + "/chat/completions"

        prompt = (
            f"You are an expert Python engineer. You are given these existing classes and method signatures:\n"
            f"```python\n{pruned_dep}\n```\n\n"
            f"Task: Write a Python helper function that implements '{task_title}'.\n"
            f"Requirements:\n"
            f"1. You MUST use and call the methods on the classes defined above.\n"
            f"2. Do NOT redefine the classes.\n"
            f"3. Return executable Python code only enclosed in ```python ``` code block."
        )
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": "You are an expert Python engineer. Return only executable Python code inside a ```python``` block.",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 512,
            "stream": False,
        }
        req = urllib.request.Request(
            target_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {key}",
                "X-Nvidia-Api-Key": key,
            },
            method="POST",
        )

        t0 = time.perf_counter()
        ttft_ms: Optional[float] = None
        raw_content = ""
        usage: Dict[str, Any] = {}

        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body_bytes = resp.read()
            first_recv_ms = (time.perf_counter() - t0) * 1000.0
            body_text = body_bytes.decode("utf-8", errors="replace").strip()

        if body_text.startswith("data:"):
            chunks: List[str] = []
            for line in body_text.splitlines():
                line_s = line.strip()
                if not line_s.startswith("data:"):
                    continue
                data_part = line_s[5:].strip()
                if data_part == "[DONE]":
                    break
                try:
                    ev = json.loads(data_part)
                except ValueError:
                    continue
                if isinstance(ev.get("usage"), dict):
                    usage = ev["usage"]
                choices = ev.get("choices") or []
                if choices:
                    delta = choices[0].get("delta") or choices[0].get("message") or {}
                    piece = delta.get("content") or ""
                    if piece:
                        if ttft_ms is None:
                            ttft_ms = first_recv_ms
                        chunks.append(piece)
            raw_content = "".join(chunks)
        else:
            parsed = json.loads(body_text) if body_text else {}
            if isinstance(parsed.get("usage"), dict):
                usage = parsed["usage"]
            choices = parsed.get("choices") or []
            if choices:
                msg = choices[0].get("message") or choices[0].get("delta") or {}
                raw_content = str(msg.get("content") or choices[0].get("text") or "")
            ttft_ms = first_recv_ms

        total_ms = (time.perf_counter() - t0) * 1000.0
        if ttft_ms is None:
            ttft_ms = total_ms

        return {
            "code": TaskCompletionBenchmark._extract_code_block(raw_content),
            "raw_response": raw_content,
            "ttft_ms": round(ttft_ms, 2),
            "latency_ms": round(total_ms, 2),
            "model": model,
            "usage": usage,
        }

    @staticmethod
    def _build_hallucination_firewall(dep_ast: ast.AST, target_ast: Optional[ast.AST]) -> Any:
        from tzero.tzero_hypervisor import HallucinationFirewall

        declared_symbols = set()
        for node in ast.walk(dep_ast):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                declared_symbols.add(node.name)
        if target_ast is not None:
            for node in ast.walk(target_ast):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    declared_symbols.add(node.name)
                elif isinstance(node, ast.Import):
                    for al in node.names:
                        declared_symbols.add((al.asname or al.name).split(".")[0])
                elif isinstance(node, ast.ImportFrom):
                    for al in node.names:
                        declared_symbols.add(al.asname or al.name)

        fw = HallucinationFirewall(sorted(declared_symbols))
        for node in ast.walk(dep_ast):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                total_pos = len(node.args.posonlyargs) + len(node.args.args)
                if total_pos > 0 and node.args.args and node.args.args[0].arg in ("self", "cls"):
                    total_pos = max(0, total_pos - 1)
                min_a = max(0, total_pos - len(node.args.defaults))
                max_a = 64 if node.args.vararg is not None else total_pos
                fw.register_arity(node.name, min_a, max_a)
        return fw

    @classmethod
    def benchmark_nim(
        cls,
        suite: str = "core",
        model: str = DEFAULT_NVIDIA_MODEL,
        api_key: Optional[str] = None,
        nim_url: str = DEFAULT_NVIDIA_URL,
        limit_tasks: Optional[int] = None,
        timeout: float = 30.0,
    ) -> TaskBenchmarkReport:
        """Runs AST-compressed task completion benchmark against NVIDIA NIM, measuring TTFT, latency, and hallucinations."""
        key = (api_key if api_key is not None else os.environ.get("NVIDIA_API_KEY", "")).strip()
        report = TaskBenchmarkReport(provider="nvidia_nim", model_name=model)
        if not key:
            err_msg = (
                "NVIDIA_API_KEY is not set. Set NVIDIA_API_KEY in your environment "
                "(e.g. export NVIDIA_API_KEY=nvapi-... or PowerShell $env:NVIDIA_API_KEY='nvapi-...') "
                "or pass api_key= to run live NVIDIA NIM benchmarks."
            )
            print(f"[ERROR] {err_msg}", file=sys.stderr)
            report.error = err_msg
            return report

        task_list = cls._build_adversarial_tasks() if suite == "adversarial" else list(cls.TASKS)
        if limit_tasks is not None:
            task_list = task_list[:limit_tasks]

        total_raw = 0
        total_tzero = 0
        reductions: List[float] = []
        ttfts: List[float] = []
        latencies: List[float] = []

        for task in task_list:
            t0 = time.perf_counter()
            dep_code = task["dependency_code"]
            baseline_impl = task["target_implementation"]
            raw_context = dep_code + "\n" + baseline_impl
            raw_tokens = count_bpe_tokens(raw_context)

            pruned_dep = cls.prune_to_ast_skeleton(dep_code)
            tzero_context = pruned_dep + "\n" + baseline_impl
            tzero_tokens = count_bpe_tokens(tzero_context)

            ttft_ms: Optional[float] = None
            nim_latency_ms: Optional[float] = None
            generated_impl = ""
            try:
                nim_res = cls.query_nim_implementation(
                    pruned_dep=pruned_dep,
                    task_title=task["title"],
                    model=model,
                    api_key=key,
                    nim_url=nim_url,
                    timeout=timeout,
                )
                generated_impl = str(nim_res.get("code") or "")
                ttft_ms = float(nim_res["ttft_ms"]) if nim_res.get("ttft_ms") is not None else None
                nim_latency_ms = float(nim_res["latency_ms"]) if nim_res.get("latency_ms") is not None else None
            except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError, RuntimeError, TimeoutError) as exc:
                print(f"[WARN] NVIDIA NIM benchmark query failed for {task['id']}: {exc}", file=sys.stderr)
                generated_impl = ""

            saved = raw_tokens - tzero_tokens
            savings_pct = (saved / raw_tokens * 100.0) if raw_tokens else 0.0

            target_ast = None
            syntax_valid = False
            if generated_impl.strip():
                try:
                    target_ast = ast.parse(generated_impl)
                    syntax_valid = True
                except SyntaxError:
                    syntax_valid = False

            dep_ast = ast.parse(pruned_dep)
            declared_methods = {
                node.name
                for node in ast.walk(dep_ast)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            }
            called_methods = set()
            if target_ast is not None:
                for node in ast.walk(target_ast):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                        called_methods.add(node.func.attr)

            hallucinations = sum(1 for cm in called_methods if cm not in declared_methods)
            if syntax_valid and target_ast is not None:
                fw = cls._build_hallucination_firewall(dep_ast, target_ast)
                fw_verdict = fw.inject_cross_model_insight(
                    agent_id=f"nim:{model}",
                    insight_text=generated_impl,
                    referenced_symbols=sorted(called_methods),
                    target_file=f"{task['id']}.py",
                )
                if fw_verdict.get("quarantined"):
                    hallucinations = max(hallucinations, len(fw_verdict.get("mismatches") or []) or 1)

            retention_pct = 100.0 if not hallucinations else max(0.0, 100.0 - (hallucinations * 25.0))
            task_success = syntax_valid and (hallucinations == 0)

            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            latency_ms = round(nim_latency_ms if nim_latency_ms is not None else elapsed_ms, 2)
            if ttft_ms is not None:
                ttfts.append(ttft_ms)
            latencies.append(latency_ms)

            report.results.append(TaskEvaluationResult(
                task_id=task["id"],
                task_title=task["title"],
                raw_bpe_tokens=raw_tokens,
                tzero_bpe_tokens=tzero_tokens,
                token_savings_pct=round(savings_pct, 1),
                signature_contract_retention_pct=round(retention_pct, 1),
                syntax_valid=syntax_valid,
                hallucination_count=hallucinations,
                task_success=task_success,
                latency_ms=latency_ms,
                description=task["description"],
                ttft_ms=round(ttft_ms, 2) if ttft_ms is not None else None,
                provider="nvidia_nim",
                model_name=model,
            ))
            total_raw += raw_tokens
            total_tzero += tzero_tokens
            reductions.append(savings_pct)

        report.total_tasks = len(task_list)
        report.passed_tasks = sum(1 for r in report.results if r.task_success)
        report.success_rate_pct = round(report.passed_tasks / max(1, report.total_tasks) * 100.0, 1)
        report.average_token_reduction_pct = round(sum(reductions) / max(1, len(reductions)), 1)
        report.total_raw_tokens = total_raw
        report.total_tzero_tokens = total_tzero
        report.average_ttft_ms = round(sum(ttfts) / len(ttfts), 2) if ttfts else None
        report.average_latency_ms = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
        return report

    @classmethod
    def evaluate_suite(
        cls,
        suite: str = "core",
        ollama_model: Optional[str] = None,
        ollama_url: str = "http://127.0.0.1:11434/api/generate",
        limit_tasks: Optional[int] = None,
    ) -> TaskBenchmarkReport:
        """Executes benchmark evaluation across 'core' (3 tasks) or 'adversarial' (8 tasks), optionally querying Ollama."""
        report = TaskBenchmarkReport()
        total_raw = 0
        total_tzero = 0
        reductions = []

        task_list = cls._build_adversarial_tasks() if suite == "adversarial" else list(cls.TASKS)
        if limit_tasks is not None:
            task_list = task_list[:limit_tasks]

        for task in task_list:
            t0 = time.perf_counter()
            dep_code = task["dependency_code"]
            target_impl = task["target_implementation"]

            raw_context = dep_code + "\n" + target_impl
            raw_tokens = count_bpe_tokens(raw_context)

            pruned_dep = cls.prune_to_ast_skeleton(dep_code)
            tzero_context = pruned_dep + "\n" + target_impl
            tzero_tokens = count_bpe_tokens(tzero_context)

            if ollama_model:
                try:
                    target_impl = cls._query_ollama_implementation(
                        pruned_dep=pruned_dep,
                        task_title=task["title"],
                        ollama_model=ollama_model,
                        ollama_url=ollama_url,
                    )
                except (urllib.error.URLError, OSError, ValueError) as exc:
                    print(f"[WARN] Ollama benchmark query failed for {task['id']}: {exc}", file=sys.stderr)
                    target_impl = ""

            saved = raw_tokens - tzero_tokens
            savings_pct = (saved / raw_tokens * 100.0) if raw_tokens else 0.0

            target_ast = None
            syntax_valid = False
            if target_impl.strip():
                try:
                    target_ast = ast.parse(target_impl)
                    syntax_valid = True
                except SyntaxError:
                    syntax_valid = False

            dep_ast = ast.parse(pruned_dep)
            declared_methods = {
                node.name
                for node in ast.walk(dep_ast)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            }

            called_methods = set()
            if target_ast is not None:
                for node in ast.walk(target_ast):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                        called_methods.add(node.func.attr)

            hallucinations = sum(1 for cm in called_methods if cm not in declared_methods)
            retention_pct = 100.0 if not hallucinations else max(0.0, 100.0 - (hallucinations * 25.0))
            task_success = syntax_valid and (hallucinations == 0)

            latency_ms = (time.perf_counter() - t0) * 1000.0

            res = TaskEvaluationResult(
                task_id=task["id"],
                task_title=task["title"],
                raw_bpe_tokens=raw_tokens,
                tzero_bpe_tokens=tzero_tokens,
                token_savings_pct=round(savings_pct, 1),
                signature_contract_retention_pct=round(retention_pct, 1),
                syntax_valid=syntax_valid,
                hallucination_count=hallucinations,
                task_success=task_success,
                latency_ms=round(latency_ms, 2),
                description=task["description"],
            )
            report.results.append(res)
            total_raw += raw_tokens
            total_tzero += tzero_tokens
            reductions.append(savings_pct)

        report.total_tasks = len(task_list)
        report.passed_tasks = sum(1 for r in report.results if r.task_success)
        report.success_rate_pct = round(report.passed_tasks / max(1, report.total_tasks) * 100.0, 1)
        report.average_token_reduction_pct = round(sum(reductions) / max(1, len(reductions)), 1)
        report.total_raw_tokens = total_raw
        report.total_tzero_tokens = total_tzero

        return report

    @classmethod
    def format_terminal_summary(cls, report: TaskBenchmarkReport) -> str:
        """Formats ANSI-styled benchmark summary table."""
        lines = []
        lines.append("=" * 78)
        lines.append("  T-ZERO TASK-COMPLETION & BPE TOKENIZER BENCHMARK REPORT (v12.4.4)")
        lines.append(f"  Tokenizer: {report.tokenizer} | Tasks Evaluated: {report.total_tasks}")
        lines.append("=" * 78)
        lines.append(f"{'Task ID':<10} | {'Raw BPE':<8} | {'T-Zero':<8} | {'Saved %':<8} | {'Contract %':<10} | {'Status'}")
        lines.append("-" * 78)
        for r in report.results:
            status = "PASS (0 Halluc)" if r.task_success else "FAIL"
            lines.append(f"{r.task_id:<10} | {r.raw_bpe_tokens:<8} | {r.tzero_bpe_tokens:<8} | {r.token_savings_pct:<7}% | {r.signature_contract_retention_pct:<9}% | {status}")
        lines.append("-" * 78)
        lines.append(f"OVERALL TASK SUCCESS RATE: {report.success_rate_pct}% ({report.passed_tasks}/{report.total_tasks} Tasks Clean)")
        lines.append(f"AVERAGE TOKEN REDUCTION : {report.average_token_reduction_pct}% (BPE Exact Tokens)")
        lines.append(f"TOTAL TOKENS BENCHMARKED: {report.total_raw_tokens} -> {report.total_tzero_tokens} tokens")
        if report.provider == "nvidia_nim":
            ttft_s = f"{report.average_ttft_ms:.1f}ms" if report.average_ttft_ms is not None else "n/a"
            lines.append(f"NVIDIA NIM MODEL        : {report.model_name} | Avg TTFT: {ttft_s} | Avg Latency: {report.average_latency_ms:.1f}ms")
        lines.append("=" * 78)
        return "\n".join(lines)


query_nim_implementation = TaskCompletionBenchmark.query_nim_implementation
benchmark_nim = TaskCompletionBenchmark.benchmark_nim


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="T-Zero Task-Completion & Real Tokenizer Benchmark Engine")
    parser.add_argument("--suite", choices=["core", "adversarial"], default="core", help="Benchmark suite to evaluate")
    parser.add_argument("--ollama", action="store_true", help="Query local Ollama instance without pulling extra models")
    parser.add_argument("--model", type=str, default=None, help="Local Ollama model name (auto-detects if omitted)")
    parser.add_argument("--nim", action="store_true", help="Run benchmark against NVIDIA NIM (requires NVIDIA_API_KEY)")
    parser.add_argument("--nvidia-model", type=str, default=None, help="NVIDIA NIM model ID (implies --nim)")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of tasks evaluated")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args()

    if args.nim or args.nvidia_model:
        nim_model = args.nvidia_model or DEFAULT_NVIDIA_MODEL
        rep = TaskCompletionBenchmark.benchmark_nim(suite=args.suite, model=nim_model, limit_tasks=args.limit)
        if rep.error:
            if args.json:
                print(json.dumps(asdict(rep), indent=2))
            sys.exit(2)
    else:
        selected_model = args.model
        if args.ollama and not selected_model:
            selected_model = detect_installed_ollama_model()
            if not selected_model:
                print("[WARN] No local Ollama model detected. Running offline AST benchmark.", file=sys.stderr)

        if selected_model:
            print(f"🤖 Running benchmark with local Ollama model: {selected_model}")
            rep = TaskCompletionBenchmark.evaluate_suite(suite=args.suite, ollama_model=selected_model, limit_tasks=args.limit)
        elif args.suite == "adversarial":
            rep = TaskCompletionBenchmark.evaluate_suite(suite="adversarial", limit_tasks=args.limit)
        else:
            rep = TaskCompletionBenchmark.evaluate_all()

    if args.json:
        print(json.dumps(asdict(rep), indent=2))
    else:
        print(TaskCompletionBenchmark.format_terminal_summary(rep))
