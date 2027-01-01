# -*- coding: utf-8 -*-
"""T-Zero Autonomous AST Mutation Testing & Test Quality Engine.

Evaluates test suite robustness and detects phantom/tautological tests
by injecting subtle AST mutations into code and validating if existing tests fail (kill the mutant).

Features:
- Pure AST mutation: Comparison, boolean, arithmetic, and constant operators.
- 100% Offline & Zero-Dependency: Uses Python standard library (ast, unittest, subprocess).
- In-memory & isolated tempfile execution without modifying git working tree.
- Calculates Mutation Score (0-100%) and recommends precise assertion patches.

Author: Toprak Ahmet Aydoğmuş (Siber Akademi)
Part of T-Zero Context Architect v10.8.0 Master Edition.
"""

import ast
import copy
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any
from tzero.tzero_paths import path_within

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


@dataclass
class Mutant:
    mutant_id: str
    line_no: int
    operator: str
    original_snippet: str
    mutated_snippet: str
    mutated_code: str
    status: str = "PENDING"  # KILLED, SURVIVED, TIMEOUT, ERROR
    killed_by: Optional[str] = None
    output_snippet: Optional[str] = None


@dataclass
class MutationReport:
    file_path: str
    total_mutants: int
    killed: int
    survived: int
    timeouts: int
    errors: int
    mutation_score: float  # (killed / total) * 100
    duration_seconds: float
    mutants: List[Mutant] = field(default_factory=list)


class ASTMutationTransformer(ast.NodeTransformer):
    """Generates targeted single-point mutations in an AST tree."""

    COMP_SWAPS = {
        ast.Eq: ast.NotEq,
        ast.NotEq: ast.Eq,
        ast.Lt: ast.GtE,
        ast.LtE: ast.Gt,
        ast.Gt: ast.LtE,
        ast.GtE: ast.Lt,
        ast.Is: ast.IsNot,
        ast.IsNot: ast.Is,
        ast.In: ast.NotIn,
        ast.NotIn: ast.In
    }

    BOOL_SWAPS = {
        ast.And: ast.Or,
        ast.Or: ast.And
    }

    BIN_SWAPS = {
        ast.Add: ast.Sub,
        ast.Sub: ast.Add,
        ast.Mult: ast.Div,
        ast.Div: ast.Mult
    }

    def __init__(self, target_mutation_index: int):
        super().__init__()
        self.target_index = target_mutation_index
        self.current_index = 0
        self.applied_mutation: Optional[Tuple[int, str, str, str]] = None  # (line, op, orig, mut)

    def visit_Compare(self, node: ast.Compare) -> ast.AST:
        self.generic_visit(node)
        for i, op in enumerate(node.ops):
            op_type = type(op)
            if op_type in self.COMP_SWAPS:
                if self.current_index == self.target_index:
                    new_op_class = self.COMP_SWAPS[op_type]
                    orig_name = op_type.__name__
                    new_name = new_op_class.__name__
                    node.ops[i] = new_op_class()
                    self.applied_mutation = (
                        getattr(node, "lineno", 1),
                        "ComparisonSwap",
                        orig_name,
                        new_name
                    )
                self.current_index += 1
        return node

    def visit_BoolOp(self, node: ast.BoolOp) -> ast.AST:
        self.generic_visit(node)
        op_type = type(node.op)
        if op_type in self.BOOL_SWAPS:
            if self.current_index == self.target_index:
                new_op_class = self.BOOL_SWAPS[op_type]
                orig_name = op_type.__name__
                new_name = new_op_class.__name__
                node.op = new_op_class()
                self.applied_mutation = (
                    getattr(node, "lineno", 1),
                    "BooleanOperatorSwap",
                    orig_name,
                    new_name
                )
            self.current_index += 1
        return node

    def visit_BinOp(self, node: ast.BinOp) -> ast.AST:
        self.generic_visit(node)
        op_type = type(node.op)
        if op_type in self.BIN_SWAPS:
            if self.current_index == self.target_index:
                new_op_class = self.BIN_SWAPS[op_type]
                orig_name = op_type.__name__
                new_name = new_op_class.__name__
                node.op = new_op_class()
                self.applied_mutation = (
                    getattr(node, "lineno", 1),
                    "ArithmeticOperatorSwap",
                    orig_name,
                    new_name
                )
            self.current_index += 1
        return node

    def visit_Constant(self, node: ast.Constant) -> ast.AST:
        if isinstance(node.value, bool):
            if self.current_index == self.target_index:
                orig_val = str(node.value)
                node.value = not node.value
                self.applied_mutation = (
                    getattr(node, "lineno", 1),
                    "BooleanConstantInversion",
                    orig_val,
                    str(node.value)
                )
            self.current_index += 1
        return node


class ASTMutationEngine:
    """Orchestrates mutation generation, test execution, and mutation score computation."""

    @classmethod
    def count_mutation_points(cls, code: str) -> int:
        """Counts total possible mutation opportunities in code."""
        try:
            tree = ast.parse(code)
        except Exception:
            return 0
        transformer = ASTMutationTransformer(target_mutation_index=-1)
        transformer.visit(tree)
        return transformer.current_index

    @classmethod
    def generate_mutants(cls, code: str, max_mutants: int = 15) -> List[Mutant]:
        """Generates up to max_mutants distinct AST mutations."""
        total_points = cls.count_mutation_points(code)
        if total_points == 0:
            return []

        # Sample or iterate mutation indices
        step = max(1, total_points // max_mutants)
        indices = list(range(0, total_points, step))[:max_mutants]

        mutants: List[Mutant] = []
        for idx in indices:
            try:
                tree = ast.parse(code)
                transformer = ASTMutationTransformer(target_mutation_index=idx)
                mutated_tree = transformer.visit(tree)
                ast.fix_missing_locations(mutated_tree)

                if transformer.applied_mutation:
                    line, op_name, orig_str, mut_str = transformer.applied_mutation
                    mutated_code = ast.unparse(mutated_tree)
                    m = Mutant(
                        mutant_id=f"MUT_{idx+1:03d}",
                        line_no=line,
                        operator=op_name,
                        original_snippet=orig_str,
                        mutated_snippet=mut_str,
                        mutated_code=mutated_code
                    )
                    mutants.append(m)
            except Exception:
                continue

        return mutants

    _ALLOWED_TEST_ARGS = {
        tok: tok
        for tok in ("-m", "unittest", "discover", "pytest", "-v", "-q", "--verbose", "-s", "-p", "-x", "--tb=short", "test_*.py")
    }

    @classmethod
    def _build_allowed_test_entries(cls, roots: List[str]) -> Dict[str, str]:
        """Builds an allowlist mapping real filesystem paths to verified on-disk paths."""
        allowed: Dict[str, str] = {}
        for root in roots:
            if not os.path.isdir(root):
                continue
            real_root = os.path.realpath(root)
            for walk_root, dirnames, files in os.walk(real_root):
                dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "__pycache__"]
                real_dir = os.path.realpath(walk_root)
                rel_dir = os.path.relpath(real_dir, real_root)
                if rel_dir != ".." and not rel_dir.startswith(".." + os.sep) and not os.path.isabs(rel_dir):
                    allowed[real_dir] = real_dir
                for fname in files:
                    if not fname.endswith(".py"):
                        continue
                    real_entry = os.path.realpath(os.path.join(walk_root, fname))
                    rel_entry = os.path.relpath(real_entry, real_root)
                    if rel_entry != ".." and not rel_entry.startswith(".." + os.sep) and not os.path.isabs(rel_entry):
                        allowed[real_entry] = real_entry
        return allowed

    @staticmethod
    def _sanitize_target_path(target_path: str) -> str:
        if not target_path or "\x00" in target_path:
            raise ValueError("Invalid target path.")
        ws_root = os.path.realpath(".")
        tmp_root = os.path.realpath(tempfile.gettempdir())
        resolved = os.path.realpath(os.path.abspath(target_path))
        base_root = tmp_root if (resolved == tmp_root or resolved.startswith(tmp_root + os.sep)) else ws_root
        rel = os.path.relpath(resolved, base_root)
        if rel == ".." or rel.startswith(".." + os.sep) or os.path.isabs(rel):
            raise ValueError(f"Path outside allowed workspace or temp scope: {target_path}")
        real_target = os.path.realpath(os.path.normpath(os.path.join(base_root, rel)))
        if not path_within(real_target, base_root):
            raise ValueError(f"Path outside allowed workspace or temp scope: {target_path}")
        return real_target

    @classmethod
    def run_mutation_analysis(
        cls,
        target_file: str,
        test_command: Optional[str] = None,
        max_mutants: int = 10,
        timeout_seconds: float = 6.0
    ) -> MutationReport:
        """Executes full mutation testing on target_file against test_command."""
        start_time = time.time()
        ws_root = os.path.realpath(".")
        tmp_root = os.path.realpath(tempfile.gettempdir())
        resolved_t = os.path.realpath(os.path.abspath(cls._sanitize_target_path(target_file)))
        base_root = tmp_root if (resolved_t == tmp_root or resolved_t.startswith(tmp_root + os.sep)) else ws_root
        rel_t = os.path.relpath(resolved_t, base_root)
        if rel_t == ".." or rel_t.startswith(".." + os.sep) or os.path.isabs(rel_t):
            raise ValueError(f"Target path outside allowed root: {target_file}")
        abs_target = os.path.realpath(os.path.normpath(os.path.join(base_root, rel_t)))
        if not path_within(abs_target, base_root):
            raise ValueError(f"Target path outside allowed root: {target_file}")
        if not os.path.isfile(abs_target):
            raise FileNotFoundError(f"Target file not found: {target_file}")

        with open(abs_target, "r", encoding="utf-8", errors="replace") as f:
            original_code = f.read()

        mutants = cls.generate_mutants(original_code, max_mutants=max_mutants)
        if not mutants:
            return MutationReport(
                file_path=target_file,
                total_mutants=0,
                killed=0,
                survived=0,
                timeouts=0,
                errors=0,
                mutation_score=100.0,
                duration_seconds=round(time.time() - start_time, 2),
                mutants=[]
            )

        target_dir = os.path.dirname(abs_target)
        expected_test_name = f"test_{os.path.splitext(os.path.basename(abs_target))[0]}.py"

        # Discover untainted test files from workspace root, validated target_dir, and tzero_* temp dirs
        discover_roots = [ws_root]
        if base_root == tmp_root and target_dir not in discover_roots:
            discover_roots.append(target_dir)
        try:
            for d_entry in os.scandir(tmp_root):
                if d_entry.is_dir() and d_entry.name.startswith("tzero_"):
                    entry_real = os.path.realpath(d_entry.path)
                    if entry_real not in discover_roots:
                        discover_roots.append(entry_real)
        except OSError:
            pass

        # Build argv strictly from fixed flags and untainted on-disk entries without shell=True
        if not test_command:
            ws_tests_map: Dict[str, str] = {}
            ws_tests_root = os.path.join(ws_root, "tests")
            if os.path.isdir(ws_tests_root):
                for fn in os.listdir(ws_tests_root):
                    if fn.startswith("test_") and fn.endswith(".py"):
                        ws_tests_map[fn] = os.path.join(ws_tests_root, fn)
            matched_test = ws_tests_map.get(expected_test_name)
            if matched_test:
                test_cmd_args = [sys.executable, "-m", "unittest", matched_test]
            else:
                test_cmd_args = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"]
        else:
            if any(tok in test_command for tok in (";", "&&", "||", "|", "`", "$(", ">", "<", "\n", "\r")):
                raise ValueError("Unsafe shell metacharacters detected in test_command.")
            parsed_args = [
                tok.strip('"').strip("'")
                for tok in shlex.split(test_command, posix=(os.name != "nt"))
                if tok.strip()
            ]
            if not parsed_args:
                raise ValueError("Empty test_command.")
            bin_name = os.path.basename(parsed_args[0]).lower()
            if bin_name.startswith("python"):
                runner_prefix = [sys.executable]
            elif bin_name in ("pytest", "pytest.exe"):
                runner_prefix = [sys.executable, "-m", "pytest"]
            else:
                raise ValueError(f"Unsupported test runner executable: {parsed_args[0]}")

            allowed_entries = cls._build_allowed_test_entries(discover_roots)
            safe_tail: List[str] = []
            for tok in parsed_args[1:]:
                if tok in cls._ALLOWED_TEST_ARGS:
                    safe_tail.append(cls._ALLOWED_TEST_ARGS[tok])
                else:
                    cand_primary = os.path.realpath(os.path.abspath(tok))
                    cand_rel = os.path.realpath(os.path.join(target_dir, tok))
                    matched_rel = allowed_entries.get(cand_primary) or allowed_entries.get(cand_rel)
                    if not matched_rel:
                        raise ValueError(f"Unsupported or missing test argument: {tok}")
                    safe_tail.append(matched_rel)
            test_cmd_args = runner_prefix + safe_tail

        killed = 0
        survived = 0
        timeouts = 0
        errors = 0

        copy_src_root = target_dir if base_root == tmp_root else ws_root
        shadow_ignore = shutil.ignore_patterns(
            ".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
            "dist", "build", "target", "installers", "extensions", "benchmark-site",
            "huggingface-space", "*.exe", "*.zip", "*.whl", "*.pyc", "*.tzero_mut_bak",
        )

        with tempfile.TemporaryDirectory(prefix="tzero_mut_shadow_", ignore_cleanup_errors=True) as raw_shadow_root:
            shadow_root = os.path.realpath(raw_shadow_root)
            shutil.copytree(copy_src_root, shadow_root, dirs_exist_ok=True, ignore=shadow_ignore)
            rel_target = os.path.relpath(abs_target, copy_src_root)
            shadow_target = os.path.realpath(os.path.normpath(os.path.join(shadow_root, rel_target)))
            rel_target_dir = os.path.relpath(target_dir, copy_src_root)
            shadow_target_dir = os.path.realpath(os.path.normpath(os.path.join(shadow_root, rel_target_dir)))

            def _map_to_shadow(arg: str) -> str:
                real_arg = os.path.realpath(os.path.abspath(arg)) if os.path.exists(arg) else None
                if real_arg and path_within(real_arg, copy_src_root):
                    return os.path.realpath(os.path.join(shadow_root, os.path.relpath(real_arg, copy_src_root)))
                return arg

            shadow_cmd_args = [_map_to_shadow(a) for a in test_cmd_args]
            _allowed_runners = {
                "python", "python3", "python.exe", "python3.exe",
                "pytest", "pytest.exe", "node", "node.exe",
                "npm", "npm.cmd", "cargo", "cargo.exe", "go", "go.exe",
                os.path.basename(sys.executable).lower(),
            }
            if not shadow_cmd_args or os.path.basename(str(shadow_cmd_args[0])).lower() not in _allowed_runners:
                raise ValueError(f"Disallowed test runner executable: {shadow_cmd_args[:1]}")

            env = os.environ.copy()
            existing_pythonpath = env.get("PYTHONPATH", "")
            shadow_paths = [shadow_target_dir]
            if shadow_root not in shadow_paths:
                shadow_paths.append(shadow_root)
            prefix_pp = os.pathsep.join(shadow_paths)
            env["PYTHONPATH"] = f"{prefix_pp}{os.pathsep}{existing_pythonpath}" if existing_pythonpath else prefix_pp

            for m in mutants:
                if not path_within(shadow_target, shadow_root):
                    raise ValueError("Shadow target escaped temporary sandbox.")
                with open(shadow_target, "w", encoding="utf-8") as f:
                    f.write(m.mutated_code)

                try:
                    proc = subprocess.run(
                        shadow_cmd_args,
                        shell=False,
                        capture_output=True,
                        text=True,
                        timeout=timeout_seconds,
                        env=env,
                        cwd=shadow_root
                    )
                    if proc.returncode != 0:
                        m.status = "KILLED"
                        killed += 1
                        m.output_snippet = (proc.stderr or proc.stdout).strip().splitlines()[-1] if (proc.stderr or proc.stdout) else "AssertionError"
                    else:
                        m.status = "SURVIVED"
                        survived += 1
                except subprocess.TimeoutExpired:
                    m.status = "TIMEOUT"
                    timeouts += 1
                    killed += 1  # Infinite loop is considered caught
                except Exception as ex:
                    m.status = "ERROR"
                    errors += 1
                    m.output_snippet = str(ex)

        total = len(mutants)
        score = round((killed / total) * 100.0, 1) if total > 0 else 100.0
        duration = round(time.time() - start_time, 2)

        return MutationReport(
            file_path=target_file,
            total_mutants=total,
            killed=killed,
            survived=survived,
            timeouts=timeouts,
            errors=errors,
            mutation_score=score,
            duration_seconds=duration,
            mutants=mutants
        )

    @classmethod
    def format_markdown_report(cls, report: MutationReport) -> str:
        """Formats the mutation analysis into clean GitHub-style Markdown."""
        score_badge = "🟢" if report.mutation_score >= 80 else ("🟡" if report.mutation_score >= 50 else "🔴")
        lines = [
            f"## 🧬 T-Zero AST Mutation & Test Quality Report",
            f"**Target File:** `{report.file_path}`",
            f"**Mutation Score:** {score_badge} **{report.mutation_score}%** ({report.killed}/{report.total_mutants} mutants killed)",
            f"**Duration:** `{report.duration_seconds}s` | **Surviving Mutants:** `{report.survived}` | **Timeouts:** `{report.timeouts}`",
            "",
            "| ID | Line | Operator | Mutation | Result |",
            "| :--- | :---: | :--- | :--- | :--- |"
        ]

        for m in report.mutants:
            res_icon = "🗡️ KILLED" if m.status in ("KILLED", "TIMEOUT") else "⚠️ SURVIVED"
            lines.append(
                f"| `{m.mutant_id}` | L{m.line_no} | {m.operator} | `{m.original_snippet}` -> `{m.mutated_snippet}` | {res_icon} |"
            )

        if report.survived > 0:
            lines.extend([
                "",
                "### ⚠️ Recommendation for Surviving Mutants",
                "Surviving mutants indicate code branches that lack assertions or are tautological.",
                "Review the surviving lines above and add unit tests specifically asserting those conditions."
            ])

        return "\n".join(lines)
