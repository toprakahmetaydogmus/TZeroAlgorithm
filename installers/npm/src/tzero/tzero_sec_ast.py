# -*- coding: utf-8 -*-
"""Security-aware AST helpers for signature extraction.

Preserves security-critical structure while pruning function bodies:

* decorator/attribute recognition (``@login_required``, ``@require_role``, ...)
* early-return guard clauses and validation calls in the first body statements
* one-line ``[SEC-HINT: ...]`` markers for risky calls found in pruned bodies
"""

from __future__ import annotations

import ast
import re
from typing import List, Sequence, Tuple

SECURITY_DECORATOR_KEYWORDS: Tuple[str, ...] = (
    "auth", "login_required", "require_role", "permission", "csrf", "rate_limit",
    "route", "pre_authorize", "roles_allowed", "token_required", "jwt", "oauth",
    "security", "require_login", "depends", "roles_required", "verified",
)

SECURITY_CALL_PREFIXES: Tuple[str, ...] = (
    "validate_", "verify_", "check_auth", "sanitize_", "assert_", "authorize", "authenticate", "ensure_",
)

SECURITY_CALL_NAMES = {"assert", "abort"}

# (pattern, hint label) checked against pruned body lines. Order defines marker order.
HINT_RULES: Tuple[Tuple[re.Pattern, str], ...] = (
    (re.compile(r"\bos\.getenv\b|\bos\.environ\b|\bprocess\.env\b|\bDeno\.env\b|\bstd::env::var\b|\benv::var\b"), "env access"),
    (re.compile(r"\beval\s*\("), "eval call"),
    (re.compile(r"\bexec\s*\("), "exec call"),
    (re.compile(r"\bsubprocess\.|os\.system\s*\(|child_process"), "subprocess call"),
    (re.compile(r"""f['"][^'"]*\b(?:SELECT|INSERT|UPDATE|DELETE)\b""", re.IGNORECASE), "sql string formatting"),
    (re.compile(r"\b(?:hashlib|hmac\.|bcrypt|jwt\.|Fernet|cryptography|ssl\.|secrets\.)\b"), "crypto call"),
)


def is_security_decorator(decorator_text: str) -> bool:
    """True when a decorator/attribute line looks security relevant."""
    low = (decorator_text or "").lower()
    return any(keyword in low for keyword in SECURITY_DECORATOR_KEYWORDS)


def _call_name(call: ast.Call) -> str:
    func = call.func
    if isinstance(func, ast.Name):
        return func.id.lower()
    if isinstance(func, ast.Attribute):
        return func.attr.lower()
    return ""


def _is_security_call(call: ast.Call) -> bool:
    name = _call_name(call)
    if not name:
        return False
    return name in SECURITY_CALL_NAMES or name.startswith(SECURITY_CALL_PREFIXES)


def _has_security_call(node: ast.AST) -> bool:
    return any(isinstance(n, ast.Call) and _is_security_call(n) for n in ast.walk(node))


def _is_docstring_expr(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Expr)
        and isinstance(getattr(node, "value", None), ast.Constant)
        and isinstance(node.value.value, str)
    )


def python_guard_line_numbers(node: ast.AST, max_checks: int = 5) -> List[int]:
    """Line numbers of early guard clauses / validation statements to preserve.

    Scans the first ``max_checks`` non-docstring statements of a function body:
    ``if ...: return/raise/...`` blocks, ``assert`` statements and statements
    calling ``validate_*`` / ``verify_*`` / ``check_auth`` / ``sanitize_*``.
    """
    body = list(getattr(node, "body", []) or [])
    preserved: List[int] = []
    checked = 0
    for stmt in body:
        if _is_docstring_expr(stmt):
            continue
        checked += 1
        if checked > max_checks:
            break
        start = getattr(stmt, "lineno", None)
        if not start:
            continue
        end = getattr(stmt, "end_lineno", start) or start
        if isinstance(stmt, ast.If):
            has_exit = any(isinstance(n, (ast.Return, ast.Raise)) for n in ast.walk(stmt))
            if has_exit or _has_security_call(stmt):
                preserved.extend(range(start, min(end, start + 8) + 1))
        elif isinstance(stmt, ast.Assert) or _has_security_call(stmt):
            preserved.extend(range(start, min(end, start + 4) + 1))
    return sorted(set(preserved))


def security_hints(lines: Sequence[str]) -> List[str]:
    """Return one-line ``[SEC-HINT: label]`` markers for risky calls in body lines."""
    blob = "\n".join(lines)
    hints: List[str] = []
    for pattern, label in HINT_RULES:
        if pattern.search(blob):
            hints.append(f"[SEC-HINT: {label}]")
    return hints


def format_hint_comments(hints: Sequence[str], indent: str = "", prefix: str = "#") -> List[str]:
    """Render hint markers as comment lines for the target language."""
    return [f"{indent}{prefix} {hint}" for hint in hints]
