# -*- coding: utf-8 -*-
"""Security-aware signature extraction tests (decorators, guards, SEC-HINTs)."""

import ast
import unittest

from tzero.tzero_polyglot import PolyglotTokenReducer
from tzero.tzero_sec_ast import is_security_decorator, python_guard_line_numbers, security_hints
from tzero.tzero_v3 import TokenReducer

PY_SAMPLE = '''import os

@login_required
@require_role("admin")
def admin_view(request):
    """Admin dashboard."""
    if not request.user.is_authenticated:
        return 401
    validate_permissions(request.user)
    key = os.getenv("SECRET_KEY")
    result = eval(request.data)
    subprocess.run(["ls"])
    return result


def no_guards(a, b):
    return a + b
'''


class TestSecurityAwareSignatures(unittest.TestCase):
    def test_polyglot_python_keeps_decorators_guards_and_hints(self):
        out = PolyglotTokenReducer.reduce_code(PY_SAMPLE, "views.py", mode="ultra")
        self.assertIn("@login_required", out)
        self.assertIn('@require_role("admin")', out)
        self.assertIn("if not request.user.is_authenticated:", out)
        self.assertIn("return 401", out)
        self.assertIn("validate_permissions(request.user)", out)
        self.assertIn("# [SEC-HINT: env access]", out)
        self.assertIn("# [SEC-HINT: eval call]", out)
        self.assertIn("# [SEC-HINT: subprocess call]", out)
        self.assertNotIn("result = eval", out)
        ast.parse(out)  # output remains valid Python

    def test_polyglot_python_can_disable_security_guards(self):
        out = PolyglotTokenReducer.reduce_code(PY_SAMPLE, "views.py", mode="ultra", include_security_guards=False)
        self.assertIn("@login_required", out)
        self.assertIn("def admin_view(request): ...", out)
        self.assertNotIn("return 401", out)
        self.assertNotIn("SEC-HINT", out)

    def test_token_reducer_keeps_decorators_guards_and_hints(self):
        out = TokenReducer.reduce(PY_SAMPLE, "views.py", mode="ultra")
        self.assertIn("@login_required", out)
        self.assertIn("if not request.user.is_authenticated:", out)
        self.assertIn("return 401", out)
        self.assertIn("# [SEC-HINT: eval call]", out)
        self.assertIn("# [SEC-HINT: subprocess call]", out)
        self.assertNotIn("result = eval(request.data)", out)

    def test_token_reducer_guards_can_be_disabled(self):
        out = TokenReducer.reduce(PY_SAMPLE, "views.py", mode="ultra", include_security_guards=False)
        self.assertNotIn("return 401", out)
        self.assertNotIn("SEC-HINT", out)

    def test_guard_detection_only_checks_first_five_statements(self):
        code = (
            "def late_guard(x):\n"
            "    a = 1\n    b = 2\n    c = 3\n    d = 4\n    e = 5\n"
            "    if not x:\n        return None\n"
        )
        tree = ast.parse(code)
        fn = tree.body[0]
        guard_lines = python_guard_line_numbers(fn)
        self.assertNotIn(7, guard_lines)

    def test_security_hints_cover_ts_process_env(self):
        ts_code = "export function handler(req: any) {\n  const k = process.env.SECRET;\n  return eval(req.body);\n}\n"
        out = PolyglotTokenReducer.reduce_code(ts_code, "handler.ts", mode="ultra")
        self.assertIn("// [SEC-HINT: env access]", out)
        self.assertIn("// [SEC-HINT: eval call]", out)

    def test_ts_and_rust_decorators_and_attributes_are_preserved(self):
        ts_code = (
            "@UseGuards(AuthGuard)\n@Get('/profile')\n"
            "async getProfile(req: Request) {\n  const key = process.env.SECRET_KEY;\n  return eval(req.query.x);\n}\n"
        )
        ts_out = PolyglotTokenReducer.reduce_code(ts_code, "profile.controller.ts", mode="ultra")
        self.assertIn("@UseGuards(AuthGuard)", ts_out)
        self.assertIn("@Get('/profile')", ts_out)
        self.assertIn("// [SEC-HINT: env access]", ts_out)
        self.assertIn("// [SEC-HINT: eval call]", ts_out)

        rust_code = (
            "#[derive(Debug)]\n#[perm(auth)]\n"
            "pub async fn handle(req: Request) -> Response {\n"
            "    let key = std::env::var(\"SECRET_KEY\");\n    eval(req.body);\n}\n"
        )
        rust_out = PolyglotTokenReducer.reduce_code(rust_code, "handler.rs", mode="ultra")
        self.assertIn("#[perm(auth)]", rust_out)
        self.assertIn("// [SEC-HINT: env access]", rust_out)
        self.assertIn("// [SEC-HINT: eval call]", rust_out)

    def test_light_mode_python_keeps_security_guards(self):
        out = PolyglotTokenReducer.reduce_code(PY_SAMPLE, "views.py", mode="light")
        self.assertIn("@require_role(\"admin\")", out)
        self.assertIn("return 401", out)
        self.assertIn("# [SEC-HINT: subprocess call]", out)

    def test_security_decorator_keyword_detection(self):
        for dec in ("@login_required", "@require_role('x')", "@csrf_protect", "@app.route('/x')", "@rate_limit(5)"):
            self.assertTrue(is_security_decorator(dec), dec)
        self.assertFalse(is_security_decorator("@cached_property"))

    def test_security_hints_returns_distinct_labels_once(self):
        lines = ["a = os.getenv('X')", "b = os.environ['Y']", "c = subprocess.run(cmd)"]
        hints = security_hints(lines)
        self.assertEqual(hints, ["[SEC-HINT: env access]", "[SEC-HINT: subprocess call]"])


if __name__ == "__main__":
    unittest.main()
