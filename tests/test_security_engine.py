# -*- coding: utf-8 -*-
"""
Tests for T-Zero Unified Zero-Leak & Shannon Entropy Security Engine.
"""

import ast
import unittest
from tzero.tzero_security import (
    calculate_shannon_entropy,
    ZeroLeakEngine,
    SECRET_RULES,
)


class TestZeroLeakSecurityEngine(unittest.TestCase):
    """Verifies 100% Zero-Leak security detection, entropy scoring, and redaction."""

    def test_shannon_entropy_calculation(self):
        # Repetitive string has low entropy
        self.assertAlmostEqual(calculate_shannon_entropy("aaaaaaaaaaaa"), 0.0, places=2)
        
        # English text has moderate entropy (2.5 - 3.5)
        eng_ent = calculate_shannon_entropy("hello world this is standard english text")
        self.assertTrue(2.5 <= eng_ent <= 3.8)

        # Base64 random cryptographic key has high entropy (> 4.5)
        crypto_key = "aF9z+3kL/90zXy7QmN8123OpQvR=="
        high_ent = calculate_shannon_entropy(crypto_key)
        self.assertGreater(high_ent, 4.0)

    def test_openai_key_detection(self):
        pfx = "sk"
        sample = f'client = OpenAI(api_key="{pfx}-1234567890abcdef1234567890abcdef1234")'
        findings = ZeroLeakEngine.scan_text(sample)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].provider, "OpenAI")
        self.assertEqual(findings[0].severity, "CRITICAL")

    def test_anthropic_key_detection(self):
        pfx = "sk-ant"
        sample = f'ANTHROPIC_KEY = "{pfx}-api03-abcdef1234567890abcdef1234567890abcdef12"'
        findings = ZeroLeakEngine.scan_text(sample)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].provider, "Anthropic")

    def test_gemini_key_detection(self):
        pfx = "AIza"
        sample = f'GEMINI_API_KEY = "{pfx}SyD-1234567890abcdef1234567890ab"'
        findings = ZeroLeakEngine.scan_text(sample)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].provider, "Google")

    def test_github_fine_grained_pat(self):
        pfx = "github_pat"
        sample = f'token = "{pfx}_11AAAAAAA0123456789abcdefghijklmnopqrstuvwxyz0123456789abcdefghijklmnopqrstuvwxyz"'
        findings = ZeroLeakEngine.scan_text(sample)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].provider, "GitHub")

    def test_slack_token_detection(self):
        pfx = "xoxb"
        sample = f'SLACK_BOT_TOKEN = "{pfx}-123456789012-1234567890123-abcdefghijklmnopqrstuvwx"'
        findings = ZeroLeakEngine.scan_text(sample)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].provider, "Slack")

    def test_stripe_live_key_detection(self):
        pfx = "sk_live"
        sample = f'stripe.api_key = "{pfx}_51Abcdef1234567890Abcdef1234"'
        findings = ZeroLeakEngine.scan_text(sample)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].provider, "Stripe")

    def test_huggingface_token_detection(self):
        sample = 'hf_token = "hf_AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"'
        findings = ZeroLeakEngine.scan_text(sample)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].provider, "HuggingFace")

    def test_db_credentials_uri(self):
        sample = 'DATABASE_URL = "postgres://admin:SuperSecretPass123!@db.internal.net:5432/production_db"'
        findings = ZeroLeakEngine.scan_text(sample)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].provider, "Database")

    def test_private_key_header(self):
        sample = "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA0..."
        findings = ZeroLeakEngine.scan_text(sample)
        self.assertGreaterEqual(len(findings), 1)
        self.assertEqual(findings[0].provider, "PKI")

    def test_jwt_detection(self):
        sample = 'auth = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozGzV_cefaSmDeReWzLUpQx6vKk12345"'
        findings = ZeroLeakEngine.scan_text(sample)
        self.assertGreaterEqual(len(findings), 1)

    def test_placeholder_rejection(self):
        sample = 'OPENAI_API_KEY = "sk-YOUR_API_KEY_HERE_PLACEHOLDER"'
        findings = ZeroLeakEngine.scan_text(sample)
        self.assertEqual(len(findings), 0, "Placeholder keys must not trigger false positives")

    def test_provider_token_with_demo_or_mock_is_not_a_placeholder(self):
        for word in ("demo", "mock"):
            token = "sk-" + "aB3x" * 6 + word + "9Zq2" * 4
            source = f'api_key = "{token}"'
            self.assertTrue(ZeroLeakEngine.scan_text(source))
            self.assertNotIn(token, ZeroLeakEngine.sanitize_text(source))

    def test_placeholder_in_variable_name_does_not_hide_real_value(self):
        token = "sk-" + "aB3x" * 10
        source = f'demo_api_key = "{token}"'
        self.assertTrue(ZeroLeakEngine.scan_text(source))
        self.assertNotIn(token, ZeroLeakEngine.sanitize_text(source))

    def test_shannon_entropy_anomaly_detection(self):
        # A 48-character completely random high-entropy token without any standard provider prefix
        sample = 'custom_secret = "q7X9mLz2vBw4kP8jR5tY1nEaBcDeFgHiJkLmNoPqRsTuVw"'
        findings = ZeroLeakEngine.scan_text(sample, check_entropy=True)
        self.assertGreaterEqual(len(findings), 1)
        self.assertTrue(any(f.is_entropy_anomaly for f in findings))

    def test_entropy_detection_accepts_base64_slash_tokens(self):
        # Base64 alphabet includes '/', so random 32-byte keys often contain it.
        sample = 'custom_secret = "q7X9mLz2vBw4kP8jR5tY1nEa/BcDe/FgHiJkLmNoPqRsTuVw=="'
        findings = ZeroLeakEngine.scan_text(sample, check_entropy=True)
        self.assertTrue(any(f.is_entropy_anomaly for f in findings))

    def test_entropy_detection_skips_absolute_paths(self):
        sample = 'bundle = "/usr/local/share/SomeMixedCase/ResourcePath/Assets/index"'
        findings = ZeroLeakEngine.scan_text(sample, check_entropy=True)
        self.assertFalse(any(f.is_entropy_anomaly for f in findings))

    def test_sanitize_text(self):
        raw = 'my_key = "sk-1234567890abcdef1234567890abcdef1234"\ndb = "postgres://root:secret@localhost/db"'
        sanitized = ZeroLeakEngine.sanitize_text(raw)
        self.assertNotIn("sk-1234567890abcdef", sanitized)
        self.assertNotIn("postgres://root:secret", sanitized)
        self.assertIn("[ZERO_LEAK_MASKED_OPENAI_KEY]", sanitized)
        self.assertIn("[ZERO_LEAK_MASKED_DB_URL]", sanitized)

    def test_sanitize_ast(self):
        code = 'def connect():\n    api_key = "sk-1234567890abcdef1234567890abcdef1234"\n    return api_key'
        tree = ast.parse(code)
        sanitized_tree = ZeroLeakEngine.sanitize_ast(tree)
        # Verify the constant string inside the AST was replaced
        for node in ast.walk(sanitized_tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                self.assertNotIn("sk-1234567890abcdef", node.value)

    def test_scan_files_map(self):
        pfx = "AKIA"
        files = {
            "src/safe.py": "def add(a, b): return a + b\n",
            "src/config.py": f'AWS_ID = "{pfx}1234567890ABCDEF"\n'
        }
        res = ZeroLeakEngine.scan_files_map(files)
        self.assertFalse(res["clean"])
        self.assertEqual(res["violation_count"], 1)
        self.assertEqual(res["files_with_violations"], 1)
        self.assertEqual(res["violations"][0]["file"], "src/config.py")

    def test_groq_and_openrouter_detection(self):
        g_pfx = "gsk"
        or_pfx = "sk-or"
        sample = f'GROQ_KEY = "{g_pfx}_abcdef1234567890abcdef1234567890abcdef1234567890abcdef"\nOR_KEY = "{or_pfx}-v1-0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"'
        findings = ZeroLeakEngine.scan_text(sample)
        providers = [f.provider for f in findings]
        self.assertIn("Groq", providers)
        self.assertIn("OpenRouter", providers)

    def test_npm_and_perplexity_detection(self):
        n_pfx = "npm"
        p_pfx = "pplx"
        sample = f'NPM_T = "{n_pfx}_abcdef1234567890abcdef123456789012"\nPPLX = "{p_pfx}-abcdef1234567890abcdef1234567890abcdef1234567890"'
        findings = ZeroLeakEngine.scan_text(sample)
        providers = [f.provider for f in findings]
        self.assertIn("NPM", providers)
        self.assertIn("Perplexity", providers)

    def test_git_sha_and_sha256_hex_are_not_entropy_secrets(self):
        sha40 = "0123456789abcdef0123456789abcdef01234567"
        sha64 = "a3f5c9e1b7d2f8a4c6e0b2d4f6a8c0e2b4d6f8a0c2e4b6d8f0a2c4e6b8d0f2a4"
        text = f'commit = "{sha40}"\ndigest = "{sha64}"\n'
        findings = ZeroLeakEngine.scan_text(text, check_entropy=True)
        self.assertFalse(any(f.is_entropy_anomaly for f in findings))

    def test_context_boost_raises_confidence_for_secret_named_vars(self):
        token = "q7X9mLz2vBw4kP8jR5tY1nEaBcDeFgHiJkLmNoPqRsTuVw"
        boosted = ZeroLeakEngine.scan_text(f'session_token = "{token}"', check_entropy=True)
        plain = ZeroLeakEngine.scan_text(f'value = "{token}"', check_entropy=True)
        boosted_ent = [f for f in boosted if f.is_entropy_anomaly]
        plain_ent = [f for f in plain if f.is_entropy_anomaly]
        self.assertTrue(boosted_ent and plain_ent)
        self.assertGreater(boosted_ent[0].confidence, plain_ent[0].confidence)
        self.assertEqual(boosted_ent[0].confidence, 0.9)

    def test_hash_or_fixture_context_skips_entropy_anomaly(self):
        token = "q7X9mLz2vBw4kP8jR5tY1nEaBcDeFgHiJkLmNoPqRsTuVw"
        for line in (f'checksum = "{token}"', f'uuid = "{token}"', f'mock_name = "{token}"'):
            findings = ZeroLeakEngine.scan_text(line, check_entropy=True)
            self.assertFalse(any(f.is_entropy_anomaly for f in findings), line)

    def test_scan_workspace_skips_lockfiles_and_excludes_tests_by_default(self):
        import os
        import tempfile

        key = "sk-1234567890abcdef1234567890abcdef1234"
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "src"))
            os.makedirs(os.path.join(tmp, "tests"))
            os.makedirs(os.path.join(tmp, "fixtures"))
            with open(os.path.join(tmp, "src", "app.py"), "w", encoding="utf-8") as fh:
                fh.write("CLEAN = 1\n")
            with open(os.path.join(tmp, "package-lock.json"), "w", encoding="utf-8") as fh:
                fh.write('{"token": "' + key + '"}\n')
            with open(os.path.join(tmp, "src", "app.test.ts"), "w", encoding="utf-8") as fh:
                fh.write(f'const k = "{key}";\n')
            with open(os.path.join(tmp, "tests", "test_app.py"), "w", encoding="utf-8") as fh:
                fh.write(f'KEY = "{key}"\n')
            with open(os.path.join(tmp, "fixtures", "data.json"), "w", encoding="utf-8") as fh:
                fh.write('{"key": "' + key + '"}\n')

            default = ZeroLeakEngine.scan_workspace(tmp)
            self.assertTrue(default["clean"], default["violations"])

            included = ZeroLeakEngine.scan_workspace(tmp, include_tests=True)
            self.assertFalse(included["clean"])
            files = {os.path.basename(v["file"]) for v in included["violations"]}
            self.assertIn("test_app.py", files)
            self.assertIn("app.test.ts", files)
            self.assertIn("data.json", files)
            # Lockfiles stay excluded even when tests are included.
            self.assertNotIn("package-lock.json", files)

    def test_mask_secret_format(self):
        self.assertEqual(ZeroLeakEngine.mask_secret("sk-1234567890abcdef1234abcd"), "sk-****...****abcd")
        self.assertEqual(ZeroLeakEngine.mask_secret("AKIAIOSFODNN7EXAMPLE"), "AKI****...****MPLE")
        self.assertEqual(ZeroLeakEngine.mask_secret("ab"), "****")
        self.assertEqual(ZeroLeakEngine.mask_secret(""), "****")

    def test_findings_never_expose_plaintext_in_preview_or_masked(self):
        key = "sk-1234567890abcdef1234567890abcdef1234"
        findings = ZeroLeakEngine.scan_text(f'API_KEY = "{key}"')
        self.assertTrue(findings)
        for f in findings:
            self.assertNotIn(key, f.preview)
            self.assertNotIn(key, f.masked_value)
            self.assertTrue(f.masked_value.startswith("sk-****...****"))
            self.assertTrue(f.masked_value.endswith(key[-4:]))
        res = ZeroLeakEngine.scan_files_map({"a.py": f'API_KEY = "{key}"'})
        self.assertNotIn(key, str(res))

    def test_scan_files_map_reports_confidence(self):
        key = "sk-1234567890abcdef1234567890abcdef1234"
        res = ZeroLeakEngine.scan_files_map({"a.py": f'API_KEY = "{key}"'})
        self.assertTrue(res["violations"])
        self.assertIn("confidence", res["violations"][0])
        self.assertGreater(res["violations"][0]["confidence"], 0.9)

    def test_inline_tzero_ignore_allowlist(self):
        key = "sk-1234567890abcdef1234567890abcdef1234"
        plain = f'API_KEY = "{key}"'
        ignored_py = f'API_KEY = "{key}"  # tzero:ignore'
        ignored_js = f'const apiKey = "{key}"; // tzero:ignore'
        ignored_block = f'const apiKey = "{key}"; /* tzero:ignore legacy test key */'
        self.assertTrue(ZeroLeakEngine.scan_text(plain))
        self.assertEqual(ZeroLeakEngine.scan_text(ignored_py), [])
        self.assertEqual(ZeroLeakEngine.scan_text(ignored_js), [])
        self.assertEqual(ZeroLeakEngine.scan_text(ignored_block), [])

    def test_inline_ignore_only_affects_its_own_line(self):
        key = "sk-1234567890abcdef1234567890abcdef1234"
        text = f'A = "{key}"  # tzero:ignore\nB = "{key}"\n'
        findings = ZeroLeakEngine.scan_text(text)
        self.assertTrue(findings)
        self.assertTrue(all(f.line_no == 2 for f in findings))

    def test_extended_provider_rules(self):
        samples = {
            "GitLab": 'GITLAB = "glpat-AbCdEfGhIjKlMnOpQrStUvWx"',
            "GitHub": 'GH = "ghs_1234567890abcdefghijklmnopqrstuvwxyz"',
            "AWS": 'AWS = "ASIA1234567890ABCDEF"',
            "Google": 'GOOG = "ya29.a0AfH6SMBxYz1234567890abcdefghijklmnop"',
            "Stripe": 'STRIPE = "sk_test_1234567890abcdefghijklmnop"',
            "SendGrid": 'SG = "SG.' + "a" * 22 + "." + "Q" * 43 + '"',
            "Twilio": 'TW = "SK' + '0123456789abcdef0123456789abcdef"',
            "Docker": 'DOCKER = "dckr_pat_AbCdEfGhIjKlMnOpQrStUvWx"',
            "PyPI": 'PYPI = "pypi-AgEIcHlwaS5vcmcAbCdEfGhIjKlMnOpQrStUvWxYz012345"',
            "DigitalOcean": 'DO = "dop_v1_' + "a" * 64 + '"',
            "Linear": 'LIN = "lin_api_' + "a" * 40 + '"',
            "Supabase": 'SUPA = "sbp_' + "a" * 40 + '"',
            "Webhook": 'SLACK = "https://hooks.slack.com/services/' + 'T00000000/B00000000/XXXXXXXXXXXXXXXXXXXXXXXX"',
        }
        for provider, sample in samples.items():
            findings = ZeroLeakEngine.scan_text(sample, check_entropy=False)
            self.assertIn(provider, [f.provider for f in findings], provider)

    def test_discord_webhook_requires_snowflake_id(self):
        real = 'DISCORD = "https://discord.com/api/webhooks/123456789012345678/abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789ab"'
        fake = 'DISCORD = "https://discord.com/api/webhooks/123/abc"'
        self.assertIn("Webhook", [f.provider for f in ZeroLeakEngine.scan_text(real, check_entropy=False)])
        self.assertNotIn("Webhook", [f.provider for f in ZeroLeakEngine.scan_text(fake, check_entropy=False)])


if __name__ == "__main__":
    unittest.main()
