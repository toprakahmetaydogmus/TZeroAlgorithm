# -*- coding: utf-8 -*-
"""Comprehensive tests for NVIDIA NIM / Nemotron, NVML/multi-GPU telemetry, and EnvCloak blind HTTP proxy."""

import base64
import http.server
import io
import json
import os
import socketserver
import subprocess
import sys
import tempfile
import threading
import types
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tzero.tzero_benchmark import TZeroBenchmarkEngine
from tzero.tzero_cost import TokenCostCalculator
from tzero.tzero_env_cloak import EnvCloak, inspect_env_files, mask_secret_value
from tzero.tzero_hypervisor import HardwareLoadScheduler, ModelProfile
from tzero.tzero_proxy import start_context_proxy
from tzero.tzero_task_benchmark import DEFAULT_NVIDIA_MODEL, TaskCompletionBenchmark


class _MockUpstreamHandler(http.server.BaseHTTPRequestHandler):
    """In-process mock NVIDIA NIM server capturing headers/bodies for blind-proxy verification."""

    captured_requests = []
    next_status = 200
    echo_secret = ""

    def log_message(self, format, *args):
        pass

    def do_GET(self):
        self.__class__.captured_requests.append({
            "method": "GET",
            "path": self.path,
            "headers": {k.lower(): v for k, v in self.headers.items()},
            "body": None,
        })
        payload = json.dumps({
            "object": "list",
            "data": [{"id": "nvidia/llama-3.1-nemotron-70b-instruct"}],
            "echo": self.echo_secret,
        }).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8", errors="replace") if length else "{}"
        parsed = json.loads(raw)
        self.__class__.captured_requests.append({
            "method": "POST",
            "path": self.path,
            "headers": {k.lower(): v for k, v in self.headers.items()},
            "body": parsed,
        })
        sec = self.__class__.echo_secret
        if self.__class__.next_status >= 400:
            err_body = json.dumps({
                "error": f"Upstream auth failed for raw={sec} url={urllib.parse.quote(sec, safe='')}"
            }).encode("utf-8")
            self.send_response(self.__class__.next_status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(err_body)))
            self.end_headers()
            self.wfile.write(err_body)
            return

        b64_sec = base64.b64encode(sec.encode("utf-8")).decode("ascii") if sec else ""
        resp_body = json.dumps({
            "id": "nim-mock-1",
            "object": "chat.completion",
            "choices": [{
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": f"OK leaked={sec} b64={b64_sec}",
                },
            }],
        }).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(resp_body)))
        self.end_headers()
        self.wfile.write(resp_body)


class _MockHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class TestNvidiaEcosystem(unittest.TestCase):
    def setUp(self):
        self._old_no_proxy = os.environ.get("NO_PROXY")
        os.environ["NO_PROXY"] = "127.0.0.1,localhost"

    def tearDown(self):
        if self._old_no_proxy is None:
            os.environ.pop("NO_PROXY", None)
        else:
            os.environ["NO_PROXY"] = self._old_no_proxy

    def test_model_profile_resolves_nemotron_and_nim_before_llama(self):
        p70 = ModelProfile.resolve("nvidia/llama-3.1-nemotron-70b-instruct")
        self.assertEqual(p70.context_window_tokens, 128_000)
        self.assertEqual(p70.effective_input_budget, int(128_000 * 0.70))

        pultra = ModelProfile.resolve("nvidia/llama-3.1-nemotron-ultra-253b-v1")
        self.assertEqual(pultra.context_window_tokens, 256_000)
        self.assertEqual(pultra.preferred_tier, "full_body")

        p256 = ModelProfile.resolve("nemotron-ultra-256k")
        self.assertEqual(p256.context_window_tokens, 256_000)

        pnano = ModelProfile.resolve("nemotron-nano")
        self.assertEqual(pnano.context_window_tokens, 128_000)

        psuper = ModelProfile.resolve("nvidia/llama-3.3-nemotron-super-49b-v1")
        self.assertEqual(psuper.context_window_tokens, 128_000)

        pnim = ModelProfile.resolve("nim/custom-endpoint")
        self.assertEqual(pnim.context_window_tokens, 128_000)

        pllama = ModelProfile.resolve("meta/llama-3.1-8b-instruct")
        self.assertEqual(pllama.context_window_tokens, 8_192)
        self.assertEqual(pllama.preferred_tier, "signature_only")

    def test_hardware_scheduler_pynvml_multi_gpu_and_nvidia_smi_compatibility(self):
        fake_pynvml = types.SimpleNamespace(
            NVML_TEMPERATURE_GPU=0,
            nvmlInit=lambda: None,
            nvmlShutdown=lambda: None,
            nvmlDeviceGetCount=lambda: 2,
            nvmlDeviceGetHandleByIndex=lambda idx: idx,
            nvmlDeviceGetName=lambda idx: b"NVIDIA RTX 4090" if idx == 0 else "NVIDIA RTX 4090",
            nvmlDeviceGetMemoryInfo=lambda idx: types.SimpleNamespace(
                total=24576 * 1024 * 1024,
                used=(4096 if idx == 0 else 8192) * 1024 * 1024,
                free=(20480 if idx == 0 else 16384) * 1024 * 1024,
            ),
            nvmlDeviceGetUtilizationRates=lambda idx: types.SimpleNamespace(gpu=20 if idx == 0 else 60),
            nvmlDeviceGetTemperature=lambda idx, _s: 54 if idx == 0 else 68,
            nvmlDeviceGetPowerUsage=lambda idx: 180000 if idx == 0 else 240000,
            nvmlDeviceGetCudaComputeCapability=lambda idx: (8, 9),
        )
        with mock.patch.dict(sys.modules, {"pynvml": fake_pynvml}):
            tel = HardwareLoadScheduler.sample_telemetry()
            self.assertEqual(tel["telemetry_backend"], "pynvml")
            self.assertEqual(tel["source"], "nvidia-smi")
            self.assertEqual(tel["gpu_count"], 2)
            self.assertEqual(tel["gpu_name"], "2x NVIDIA RTX 4090")
            self.assertEqual(tel["vram_total_mb"], 49152)
            self.assertEqual(tel["vram_used_mb"], 12288)
            self.assertEqual(tel["vram_free_mb"], 36864)
            self.assertEqual(tel["gpu_util_pct"], 40.0)
            self.assertEqual(tel["gpu_util_max_pct"], 60.0)
            self.assertEqual(tel["gpu_temp_c"], 68.0)
            self.assertEqual(tel["gpu_power_w"], 420.0)

        # Fallback to multi-GPU nvidia-smi when pynvml is absent
        smi_multi = mock.Mock(
            returncode=0,
            stdout=(
                "NVIDIA A100-SXM4-80GB, 81920, 10240, 15, 71680, 46, 120.5\n"
                "NVIDIA A100-SXM4-80GB, 81920, 20480, 45, 61440, 58, 195.5\n"
            ),
        )
        with mock.patch.dict(sys.modules, {"pynvml": None}), \
             mock.patch("shutil.which", return_value="nvidia-smi"), \
             mock.patch("subprocess.run", return_value=smi_multi):
            tel_smi = HardwareLoadScheduler.sample_telemetry()
            self.assertEqual(tel_smi["telemetry_backend"], "nvidia-smi")
            self.assertEqual(tel_smi["gpu_count"], 2)
            self.assertEqual(tel_smi["vram_total_mb"], 163840)
            self.assertEqual(tel_smi["vram_free_mb"], 133120)
            self.assertEqual(tel_smi["gpu_util_pct"], 30.0)
            self.assertEqual(tel_smi["gpu_util_max_pct"], 45.0)
            self.assertEqual(tel_smi["gpu_temp_c"], 58.0)
            self.assertEqual(tel_smi["gpu_power_w"], 316.0)

        # Backward compatibility with 4-column mocked nvidia-smi output
        smi_4col = mock.Mock(returncode=0, stdout="RTX 3060, 12288, 3072, 25\n")
        with mock.patch.dict(sys.modules, {"pynvml": None}), \
             mock.patch("shutil.which", return_value="nvidia-smi"), \
             mock.patch("subprocess.run", return_value=smi_4col):
            tel_4col = HardwareLoadScheduler.sample_telemetry()
            self.assertEqual(tel_4col["gpu_name"], "RTX 3060")
            self.assertEqual(tel_4col["vram_total_mb"], 12288)
            self.assertEqual(tel_4col["vram_used_mb"], 3072)
            self.assertEqual(tel_4col["vram_free_mb"], 9216)
            self.assertEqual(tel_4col["gpu_util_pct"], 25.0)
            self.assertEqual(tel_4col["source"], "nvidia-smi")

    def test_select_execution_target_and_evaluate_dispatch_routing(self):
        # Fits 48GB GPU -> local_nim for Nemotron Super 49B
        big_gpu = {"vram_total_mb": 49152, "vram_used_mb": 2048, "nvme_queue_depth": 1}
        sel_nim = HardwareLoadScheduler.select_execution_target(
            "nvidia/llama-3.3-nemotron-super-49b-v1",
            telemetry_override=big_gpu,
        )
        self.assertEqual(sel_nim["target"], "local_nim")
        self.assertTrue(sel_nim["fits_vram"])
        self.assertFalse(sel_nim["cpu_only"])

        # Lightweight local model on 12GB GPU -> local_ollama
        mid_gpu = {"vram_total_mb": 12288, "vram_used_mb": 2048, "nvme_queue_depth": 1}
        sel_ollama = HardwareLoadScheduler.select_execution_target(
            "qwen2.5-coder:7b",
            telemetry_override=mid_gpu,
        )
        self.assertEqual(sel_ollama["target"], "local_ollama")
        self.assertTrue(sel_ollama["fits_vram"])

        # Exceeds free VRAM -> cloud_nim
        sel_cloud = HardwareLoadScheduler.select_execution_target(
            "nvidia/llama-3.1-nemotron-70b-instruct",
            telemetry_override=mid_gpu,
        )
        self.assertEqual(sel_cloud["target"], "cloud_nim")
        self.assertFalse(sel_cloud["fits_vram"])

        # CPU-only fallback -> safe cloud_nim (or local_ollama if explicitly available & small)
        cpu_tel = {"vram_total_mb": 0, "vram_used_mb": 0, "nvme_queue_depth": 1}
        sel_cpu = HardwareLoadScheduler.select_execution_target(
            "nvidia/llama-3.1-nemotron-70b-instruct",
            telemetry_override=cpu_tel,
        )
        self.assertEqual(sel_cpu["target"], "cloud_nim")
        self.assertTrue(sel_cpu["cpu_only"])
        self.assertEqual(sel_cpu["execution_mode"], "cpu_fallback")

        sel_cpu_ollama = HardwareLoadScheduler.select_execution_target(
            "qwen2.5:3b",
            local_ollama_available=True,
            telemetry_override=cpu_tel,
        )
        self.assertEqual(sel_cpu_ollama["target"], "local_ollama")
        self.assertEqual(sel_cpu_ollama["execution_mode"], "cpu_fallback")

        disp = HardwareLoadScheduler.evaluate_dispatch(
            "heavy_ast",
            32_000,
            telemetry_override=big_gpu,
            model_name="nvidia/llama-3.3-nemotron-super-49b-v1",
        )
        self.assertEqual(disp["route"], "local")
        self.assertEqual(disp["execution_target"], "local_nim")

    def test_benchmark_and_cost_engines_include_nvidia_nemotron_models(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "app.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")

            base_rep = TZeroBenchmarkEngine.run_benchmark(tmp)
            self.assertEqual(len(base_rep.models), 4)

            nv_rep = TZeroBenchmarkEngine.run_benchmark(tmp, include_nvidia=True)
            nv_names = [m.name for m in nv_rep.models]
            self.assertIn("nvidia/llama-3.1-nemotron-70b-instruct", nv_names)
            self.assertIn("nvidia/llama-3.3-nemotron-super-49b-v1", nv_names)

            cost_rep = TokenCostCalculator.calculate_cost(tmp)
            cost_names = [c.model_name for c in cost_rep.comparisons]
            self.assertIn("nvidia/llama-3.1-nemotron-70b-instruct", cost_names)
            self.assertIn("nvidia/llama-3.3-nemotron-super-49b-v1", cost_names)

    def test_task_benchmark_nim_missing_key_and_mocked_live_execution(self):
        # Missing NVIDIA_API_KEY fails cleanly with instructions
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError) as ctx:
                TaskCompletionBenchmark.query_nim_implementation("class Svc: pass", "Test task")
            self.assertIn("NVIDIA_API_KEY", str(ctx.exception))

            rep_missing = TaskCompletionBenchmark.benchmark_nim(suite="core", limit_tasks=1)
            self.assertIsNotNone(rep_missing.error)
            self.assertIn("NVIDIA_API_KEY", rep_missing.error)
            self.assertEqual(rep_missing.passed_tasks, 0)

        class _FakeHTTPResp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        captured_auth = []

        def fake_urlopen_ok(req, timeout=30.0):
            captured_auth.append((req.get_header("Authorization"), req.get_header("X-nvidia-api-key")))
            body = json.dumps({
                "choices": [{
                    "message": {
                        "content": (
                            "```python\n"
                            "def run_rate_check(client_id: str, store, metrics, audit) -> bool:\n"
                            "    q = store.get_token_quota(client_id)\n"
                            "    if q <= 0:\n"
                            "        audit.log_security_event('BLOCK', client_id)\n"
                            "        return False\n"
                            "    metrics.increment_counter('allow')\n"
                            "    return True\n"
                            "```"
                        )
                    }
                }],
                "usage": {"prompt_tokens": 90, "completion_tokens": 45},
            }).encode("utf-8")
            return _FakeHTTPResp(body)

        fake_key = "nvapi-" + "MockNimBenchmarkKey1234567890"
        with mock.patch.dict(os.environ, {"NVIDIA_API_KEY": fake_key}):
            with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen_ok):
                rep_ok = TaskCompletionBenchmark.benchmark_nim(
                    suite="core",
                    model=DEFAULT_NVIDIA_MODEL,
                    limit_tasks=1,
                )
            self.assertIsNone(rep_ok.error)
            self.assertEqual(rep_ok.provider, "nvidia_nim")
            self.assertEqual(rep_ok.total_tasks, 1)
            self.assertEqual(rep_ok.passed_tasks, 1)
            self.assertGreater(rep_ok.average_token_reduction_pct, 10.0)
            self.assertIsNotNone(rep_ok.average_ttft_ms)
            self.assertGreaterEqual(rep_ok.average_latency_ms, 0.0)
            self.assertEqual(captured_auth[0][0], f"Bearer {fake_key}")
            self.assertEqual(captured_auth[0][1], fake_key)

        # Hallucination firewall catches fabricated method calls from NIM
        def fake_urlopen_halluc(req, timeout=30.0):
            body = json.dumps({
                "choices": [{
                    "message": {
                        "content": (
                            "```python\n"
                            "def bad_rate_check(client_id: str, store) -> int:\n"
                            "    return store.nonexistent_quota_method(client_id)\n"
                            "```"
                        )
                    }
                }]
            }).encode("utf-8")
            return _FakeHTTPResp(body)

        with mock.patch.dict(os.environ, {"NVIDIA_API_KEY": fake_key}):
            with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen_halluc):
                rep_bad = TaskCompletionBenchmark.benchmark_nim(suite="core", limit_tasks=1)
            self.assertEqual(rep_bad.passed_tasks, 0)
            self.assertGreater(rep_bad.results[0].hallucination_count, 0)
            self.assertFalse(rep_bad.results[0].task_success)

        # CLI --nim with missing NVIDIA_API_KEY exits cleanly with code 2
        env_clean = os.environ.copy()
        env_clean.pop("NVIDIA_API_KEY", None)
        cli = subprocess.run(
            [sys.executable, "-m", "tzero.tzero_task_benchmark", "--nim", "--limit", "1"],
            cwd=ROOT_DIR,
            env=env_clean,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(cli.returncode, 2)
        self.assertIn("NVIDIA_API_KEY", cli.stderr)

    def test_env_cloak_helpers_and_blind_proxy_upstream_forwarding(self):
        with tempfile.TemporaryDirectory() as tmp:
            nv_secret = "nvapi-" + "BlindProxySecretKey9876543210"
            (Path(tmp) / ".env").write_text(f"NVIDIA_API_KEY={nv_secret}\nPORT=7350\n", encoding="utf-8")

            meta = mask_secret_value("NVIDIA_API_KEY", nv_secret)
            ref = meta["ref"]

            # Test both instance and class helper forms
            cloak = EnvCloak(root_dir=tmp)
            self.assertEqual(cloak.resolve_handle(ref), ("NVIDIA_API_KEY", nv_secret))
            self.assertEqual(EnvCloak.resolve_handle(f"Bearer {ref}", root_dir=tmp), ("NVIDIA_API_KEY", nv_secret))
            self.assertIsNone(cloak.resolve_handle("TZREF_00000000"))

            scrubbed = cloak.scrub_text(
                f"raw={nv_secret} url={urllib.parse.quote(nv_secret, safe='')} "
                f"b64={base64.b64encode(nv_secret.encode()).decode()}"
            )
            self.assertNotIn(nv_secret, scrubbed)
            self.assertNotIn(urllib.parse.quote(nv_secret, safe=""), scrubbed)
            self.assertNotIn(base64.b64encode(nv_secret.encode()).decode(), scrubbed)
            self.assertEqual(EnvCloak.scrub_text(nv_secret, root_dir=tmp), meta["masked_value"])

            inspected = inspect_env_files(root_dir=tmp)
            self.assertEqual(inspected["total_files"], 1)
            self.assertEqual(inspected["masked_variables"], 1)
            self.assertNotIn(nv_secret, json.dumps(inspected))

            # Start mock upstream server + blind ContextProxyHandler
            _MockUpstreamHandler.captured_requests = []
            _MockUpstreamHandler.next_status = 200
            _MockUpstreamHandler.echo_secret = nv_secret
            upstream_srv = _MockHTTPServer(("127.0.0.1", 0), _MockUpstreamHandler)
            threading.Thread(target=upstream_srv.serve_forever, daemon=True).start()
            upstream_port = upstream_srv.server_address[1]

            proxy_srv = start_context_proxy(
                host="127.0.0.1",
                port=0,
                upstream_url=f"http://127.0.0.1:{upstream_port}/v1",
                workspace_dir=tmp,
            )
            proxy_port = proxy_srv.server_address[1]

            try:
                big_code = "\n".join(f"def step_{i}(x: int) -> int:\n    val = x + {i}\n    return val" for i in range(18))
                payload = json.dumps({
                    "model": DEFAULT_NVIDIA_MODEL,
                    "messages": [{"role": "user", "content": f"```python\n{big_code}\n```"}],
                }).encode("utf-8")

                # 1. Forward POST /v1/chat/completions with Authorization: Bearer TZREF_...
                req = urllib.request.Request(
                    f"http://127.0.0.1:{proxy_port}/v1/chat/completions",
                    data=payload,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {ref}",
                    },
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.headers.get("X-TZero-Cloaked"), "1")
                    self.assertGreater(int(resp.headers.get("X-TZero-Saved-Tokens", "0")), 0)
                    body_txt = resp.read().decode("utf-8")
                    self.assertNotIn(nv_secret, body_txt)
                    self.assertNotIn(base64.b64encode(nv_secret.encode()).decode(), body_txt)
                    self.assertIn("nvapi-***[REDACTED:nvidia_nim|", body_txt)

                self.assertEqual(len(_MockUpstreamHandler.captured_requests), 1)
                cap = _MockUpstreamHandler.captured_requests[0]
                self.assertEqual(cap["path"], "/v1/chat/completions")
                self.assertEqual(cap["headers"]["authorization"], f"Bearer {nv_secret}")
                self.assertEqual(cap["headers"]["x-nvidia-api-key"], nv_secret)
                self.assertLess(len(cap["body"]["messages"][0]["content"]), len(big_code))

                # 2. Forward error payload from upstream and verify secret is scrubbed
                _MockUpstreamHandler.next_status = 401
                err_req = urllib.request.Request(
                    f"http://127.0.0.1:{proxy_port}/v1/chat/completions",
                    data=json.dumps({"messages": [{"role": "user", "content": "hi"}]}).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "X-TZero-Env-Key": ref,
                    },
                )
                with self.assertRaises(urllib.error.HTTPError) as err_ctx:
                    urllib.request.urlopen(err_req, timeout=5)
                self.assertEqual(err_ctx.exception.code, 401)
                err_body = err_ctx.exception.read().decode("utf-8")
                err_ctx.exception.close()
                self.assertNotIn(nv_secret, err_body)
                self.assertNotIn(urllib.parse.quote(nv_secret, safe=""), err_body)

                # 3. Unresolved TZREF_ handle is rejected locally (never sent upstream)
                before_count = len(_MockUpstreamHandler.captured_requests)
                bad_req = urllib.request.Request(
                    f"http://127.0.0.1:{proxy_port}/v1/chat/completions",
                    data=json.dumps({"messages": [{"role": "user", "content": "hi"}]}).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": "Bearer TZREF_deadbeef",
                    },
                )
                with self.assertRaises(urllib.error.HTTPError) as bad_ctx:
                    urllib.request.urlopen(bad_req, timeout=5)
                self.assertEqual(bad_ctx.exception.code, 401)
                bad_ctx.exception.close()
                self.assertEqual(len(_MockUpstreamHandler.captured_requests), before_count)

                # 4. GET /v1/models forwarding with X-TZero-Env-Key
                get_req = urllib.request.Request(
                    f"http://127.0.0.1:{proxy_port}/v1/models",
                    headers={"X-TZero-Env-Key": ref},
                )
                with urllib.request.urlopen(get_req, timeout=5) as g_resp:
                    self.assertEqual(g_resp.status, 200)
                    g_body = g_resp.read().decode("utf-8")
                    self.assertNotIn(nv_secret, g_body)
                    self.assertIn("nvidia/llama-3.1-nemotron-70b-instruct", g_body)
            finally:
                proxy_srv.shutdown()
                proxy_srv.server_close()
                upstream_srv.shutdown()
                upstream_srv.server_close()


if __name__ == "__main__":
    unittest.main()
