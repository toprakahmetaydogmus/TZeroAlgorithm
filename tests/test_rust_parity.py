# -*- coding: utf-8 -*-
"""Unit & parity tests for tzero_rust_bridge and crates/tzero_core contracts."""

import ctypes
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

from tzero import tzero_rust_bridge


class TestCdylibSignaturesAndDispatch(unittest.TestCase):
    def test_configure_cdylib_signatures_binds_all_five_exports(self):
        fake_lib = mock.MagicMock()
        configured = tzero_rust_bridge.RustCoreBridge._configure_cdylib_signatures(fake_lib)
        self.assertIs(configured, fake_lib)

        self.assertEqual(fake_lib.tzero_fnv1a_hash64.argtypes, [ctypes.c_char_p, ctypes.c_size_t])
        self.assertEqual(fake_lib.tzero_fnv1a_hash64.restype, ctypes.c_uint64)

        self.assertEqual(
            fake_lib.tzero_damerau_levenshtein.argtypes,
            [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t],
        )
        self.assertEqual(fake_lib.tzero_damerau_levenshtein.restype, ctypes.c_size_t)

        self.assertEqual(
            fake_lib.tzero_fuzzy_similarity_f64.argtypes,
            [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t],
        )
        self.assertEqual(fake_lib.tzero_fuzzy_similarity_f64.restype, ctypes.c_double)

    def test_cdylib_damerau_and_fuzzy_dispatch_and_error_fallback(self):
        fake_lib = mock.MagicMock()
        fake_lib.tzero_damerau_levenshtein.return_value = 2
        fake_lib.tzero_fuzzy_similarity_f64.return_value = 0.912

        with mock.patch.object(tzero_rust_bridge.RustCoreBridge, "_try_load_pyo3", return_value=None):
            with mock.patch.object(tzero_rust_bridge.RustCoreBridge, "_try_load_cdylib", return_value=fake_lib):
                bridge = tzero_rust_bridge.RustCoreBridge(prefer_native=True)
                self.assertEqual(bridge.backend(), "ctypes")
                self.assertEqual(bridge.damerau_levenshtein("alpha", "alhpa"), 2)
                self.assertAlmostEqual(bridge.fuzzy_similarity("alpha", "alhpa"), 0.912, places=3)
                fake_lib.tzero_damerau_levenshtein.assert_called_once()
                fake_lib.tzero_fuzzy_similarity_f64.assert_called_once()

                # Native failure falls back cleanly to pure-Python implementation
                fake_lib.tzero_damerau_levenshtein.side_effect = RuntimeError("ffi failure")
                fake_lib.tzero_fuzzy_similarity_f64.side_effect = RuntimeError("ffi failure")
                self.assertEqual(bridge.damerau_levenshtein("teh", "the"), 1)
                self.assertGreater(bridge.fuzzy_similarity("PaymentController", "PaymentControler"), 0.9)


class TestSubprocessTruthfulnessAndWiring(unittest.TestCase):
    def test_non_working_binary_never_reports_subprocess_backend(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_bin = os.path.join(tmp, "tzero-core.exe" if os.name == "nt" else "tzero-core")
            with open(fake_bin, "wb") as fh:
                fh.write(b"NOT_A_VALID_BINARY")

            with mock.patch.dict(os.environ, {"TZERO_CORE_PATH": fake_bin}, clear=False):
                os.environ.pop("TZERO_CORE_SHA256", None)
                with mock.patch.object(tzero_rust_bridge.RustCoreBridge, "_try_load_pyo3", return_value=None):
                    with mock.patch.object(tzero_rust_bridge.RustCoreBridge, "_try_load_cdylib", return_value=None):
                        bridge = tzero_rust_bridge.RustCoreBridge(prefer_native=True)
                        self.assertEqual(bridge.backend(), "python-fallback")
                        self.assertFalse(bridge.is_native_available())

    def test_verified_subprocess_binary_reports_true_and_executes_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_bin = os.path.join(tmp, "tzero-core")
            with open(fake_bin, "w", encoding="utf-8") as fh:
                fh.write("#!/bin/sh\n")

            def _fake_run(cmd, **kwargs):
                subcmd = cmd[1] if len(cmd) > 1 else ""
                if subcmd == "version":
                    return subprocess.CompletedProcess(cmd, 0, "tzero-core v12.4.2\n", "")
                if subcmd == "pagerank":
                    payload = [{"node": "core", "score": 0.61, "rank": 1, "in_degree": 2, "out_degree": 1}]
                    return subprocess.CompletedProcess(cmd, 0, json.dumps(payload), "")
                if subcmd == "prune":
                    payload = {
                        "pruned_code": "def foo(): ...",
                        "original_lines": 4,
                        "pruned_lines": 1,
                        "reduction_ratio": 75.0,
                        "language": "Python",
                    }
                    return subprocess.CompletedProcess(cmd, 0, json.dumps(payload), "")
                return subprocess.CompletedProcess(cmd, 1, "", "unsupported")

            with mock.patch.object(tzero_rust_bridge.RustCoreBridge, "_try_load_pyo3", return_value=None):
                with mock.patch.object(tzero_rust_bridge.RustCoreBridge, "_try_load_cdylib", return_value=None):
                    with mock.patch.object(tzero_rust_bridge.RustCoreBridge, "_find_native_binary", return_value=fake_bin):
                        with mock.patch("tzero.tzero_rust_bridge.subprocess.run", side_effect=_fake_run):
                            bridge = tzero_rust_bridge.RustCoreBridge(prefer_native=True)
                            self.assertEqual(bridge.backend(), "subprocess")
                            self.assertTrue(bridge.is_native_available())

                            ranks = bridge.pagerank([{"source": "cli", "target": "core"}])
                            self.assertEqual(ranks[0]["node"], "core")
                            self.assertAlmostEqual(ranks[0]["score"], 0.61, places=2)

                            pruned = bridge.prune_ast("def foo():\n    return 1\n", language="python")
                            self.assertEqual(pruned, "def foo(): ...")


class TestBridgeParityAndFallbackMethods(unittest.TestCase):
    def test_bm25_search_and_stateful_index_tokenization(self):
        bridge = tzero_rust_bridge.RustCoreBridge(prefer_native=False)
        docs = [
            {"id": "1", "path": "auth.py", "content": "def verifyJwtSessionToken(): pass"},
            {"id": "2", "path": "db.py", "content": "def fetch_user_profile_record(): pass"},
        ]
        hits = bridge.bm25_search(docs, "jwt session", top_k=2)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["path"], "auth.py")

        idx = bridge.create_bm25_index()
        self.assertEqual(len(idx), 0)
        idx.add_documents([docs[0]])
        idx.add_documents([docs[1]])
        self.assertEqual(len(idx), 2)
        snake_hits = idx.search("user profile", top_k=2)
        self.assertEqual(snake_hits[0]["id"], "2")
        idx.clear()
        self.assertEqual(len(idx), 0)

    def test_pagerank_find_duplicates_and_scan_secrets_entropy_safe_fallback(self):
        fake_pyo3 = mock.MagicMock()
        fake_pyo3.bm25_search.side_effect = RuntimeError("boom")
        fake_pyo3.compute_pagerank.side_effect = RuntimeError("boom")
        fake_pyo3.find_code_duplicity.side_effect = RuntimeError("boom")
        fake_pyo3.scan_entropy_secrets.side_effect = RuntimeError("boom")

        with mock.patch.object(tzero_rust_bridge.RustCoreBridge, "_try_load_pyo3", return_value=fake_pyo3):
            bridge = tzero_rust_bridge.RustCoreBridge(prefer_native=True)

            bm25 = bridge.bm25_search(
                [{"id": "a", "path": "a.py", "content": "def parse_http_header(): pass"}],
                "http header",
                top_k=1,
            )
            self.assertEqual(len(bm25), 1)

            pr = bridge.pagerank([{"source": "a", "target": "b"}, {"source": "c", "target": "b"}])
            self.assertEqual(pr[0]["node"], "b")

            block = "x = 1\ny = 2\nz = 3\nw = 4\nu = 5\nv = 6\n"
            dups = bridge.find_duplicates({"f1.py": f"def a():\n{block}", "f2.py": f"def b():\n{block}"}, min_lines=6)
            self.assertGreaterEqual(dups["duplicate_block_count"], 1)

            nv_tok = "nvapi-" + "AbCdEf1234567890GhIjKl1234567890"
            gh_tok = "ghp_" + "1234567890abcdef1234567890abcdef1234"
            aws_tok = "AKIA" + "IOSFODNN7EXAMPLE"
            sri_tok = "sha512-" + "47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU="
            secret_payload = (
                f'NV = "{nv_tok}"\n'
                f'GH = "{gh_tok}"\n'
                f'AWS = "{aws_tok}"\n'
                f'"integrity": "{sri_tok}"\n'
            )
            findings = bridge.scan_secrets_entropy(secret_payload)
            rule_ids = {f["rule_id"] for f in findings}
            self.assertIn("SEC-AI-005", rule_ids)
            self.assertIn("SEC-GH-001", rule_ids)
            self.assertIn("SEC-AWS-001", rule_ids)
            self.assertFalse(any("sha512-" in f["token"] for f in findings))


class TestRustSourceContractChecks(unittest.TestCase):
    """Static verification of Rust source contracts when cargo is checked in CI."""

    def _read_rust(self, rel_path: str) -> str:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "crates", "tzero_core", "src", rel_path), "r", encoding="utf-8") as fh:
            return fh.read()

    def test_semantic_gravity_orders_nvidia_nim_nemotron_before_llama(self):
        src = self._read_rust("semantic_gravity.rs")
        nem_idx = src.find("nemotron")
        llama_idx = src.find('"llama"')
        self.assertGreater(nem_idx, 0)
        self.assertGreater(llama_idx, nem_idx)
        self.assertIn("256_000", src)
        self.assertIn("128_000", src)

    def test_hardware_scheduler_has_multigpu_nvidia_smi_parser(self):
        src = self._read_rust("hardware_scheduler.rs")
        self.assertIn("parse_nvidia_smi_summary", src)
        self.assertIn("parse_nvidia_smi_csv", src)
        self.assertIn("vram_free_mb", src)

    def test_bm25_pyclass_and_entropy_regex_rules_present(self):
        bm25_src = self._read_rust("bm25_search.rs")
        py_src = self._read_rust("python_bindings.rs")
        ent_src = self._read_rust("entropy_guard.rs")

        self.assertIn("pub fn add_documents", bm25_src)
        self.assertIn('#[pyclass(name = "Bm25Index")]', py_src)
        self.assertIn("add_class::<PyBm25Index>", py_src)
        for marker in ("nvapi-", "sk-", "ghp_", "AKIA", "PRIVATE KEY", "sha512-"):
            self.assertIn(marker, ent_src)


if __name__ == "__main__":
    unittest.main()
