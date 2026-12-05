# -*- coding: utf-8 -*-
"""T-Zero dependency bootstrap and environment doctor (standard library only).

* ``ensure_dependencies()`` checks installed package versions and prints a manual
  installation command when something is missing.
* ``run_doctor()`` reports the state of Python, packages, tkinter, Git and keyring.

Developer: Toprak Ahmet Aydoğmuş (Siber Akademi)
"""

import importlib
import importlib.util
import os
import re
import shlex
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path
from typing import List, NamedTuple, Optional, Tuple

OPT_OUT_ENV = "TZERO_NO_AUTO_INSTALL"
MIN_PYTHON = (3, 9)


class Dependency(NamedTuple):
    import_name: str   # name used in `import x`
    dist_name: str     # name on PyPI / importlib.metadata
    min_version: str   # minimum acceptable version
    purpose: str

    @property
    def spec(self) -> str:
        return f"{self.dist_name}>={self.min_version}"


REQUIRED: List[Dependency] = [
    Dependency("requests", "requests", "2.28.0", "AI provider HTTP calls"),
    Dependency("cryptography", "cryptography", "44", "Authenticated credential backups"),
    Dependency("keyring", "keyring", "23.13.1", "OS credential storage"),
    Dependency("darkdetect", "darkdetect", "0.8.0", "OS theme detection"),
    Dependency("pygments", "pygments", "2.14.0", "syntax highlighting"),
    Dependency("PIL", "Pillow", "9.0.0", "icon and image generation"),
    Dependency("tree_sitter", "tree-sitter", "0.25", "C# syntax-tree parsing"),
    Dependency("tree_sitter_c_sharp", "tree-sitter-c-sharp", "0.23", "C# grammar"),
]
MCP_DEPENDENCY = Dependency("mcp", "mcp", "1.0.0", "Model Context Protocol server")


def _version_tuple(version: str) -> Tuple[int, ...]:
    parts: List[int] = []
    for token in re.split(r"[.\-+]", version):
        match = re.match(r"\d+", token)
        if not match:
            break
        parts.append(int(match.group()))
    return tuple(parts)


def installed_version(dep: Dependency) -> Optional[str]:
    """Returns the installed version string, or None when the distribution is unknown."""
    try:
        from importlib import metadata
        return metadata.version(dep.dist_name)
    except Exception:
        return None


def check_dependency(dep: Dependency) -> Tuple[str, Optional[str]]:
    """Returns (status, version) where status is 'ok', 'outdated' or 'missing'."""
    try:
        found = importlib.util.find_spec(dep.import_name) is not None
    except (ImportError, ValueError):
        found = False
    if not found:
        return "missing", None
    version = installed_version(dep)
    if version and _version_tuple(version) < _version_tuple(dep.min_version):
        return "outdated", version
    return "ok", version


def _err(message: str) -> None:
    if sys.stderr is not None and hasattr(sys.stderr, "write"):
        try:
            sys.stderr.write(message + "\n")
            sys.stderr.flush()
        except Exception:
            pass


def ensure_dependencies(include_mcp: bool = False, *, install: bool = False) -> bool:
    """Check dependencies, with installation available to explicit callers.

    Returns True when everything needed is available afterwards.
    """
    if sys.version_info < MIN_PYTHON:
        _err(f"[T-Zero] Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ is required "
             f"(found {sys.version_info.major}.{sys.version_info.minor}).")
        return False
    if getattr(sys, "frozen", False):  # PyInstaller build: dependencies are bundled
        return True

    deps = list(REQUIRED) + ([MCP_DEPENDENCY] if include_mcp else [])
    problems = [d for d in deps if check_dependency(d)[0] != "ok"]
    if not problems:
        return True

    specs = [d.spec for d in problems]
    manual = f'"{sys.executable}" -m pip install ' + " ".join(f'"{s}"' for s in specs)
    if not install or os.environ.get(OPT_OUT_ENV) == "1":
        _err("[T-Zero] Missing or outdated packages: " + ", ".join(specs))
        _err(f"[T-Zero] Install manually:\n  {manual}")
        return False

    _err("[T-Zero] Installing missing or outdated packages: " + ", ".join(specs))
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--quiet", *specs],
            capture_output=True, text=True, timeout=900,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        _err(f"[T-Zero] Could not run pip: {exc}\n  Install manually:\n  {manual}")
        return False

    importlib.invalidate_caches()
    if proc.returncode != 0:
        output = (proc.stderr or proc.stdout or "").strip()
        _err("[T-Zero] pip failed:\n" + "\n".join(output.splitlines()[-8:]))
        if "externally-managed-environment" in output:
            _err("[T-Zero] This Python is managed by your OS. Use a virtual environment:\n"
                 "  python -m venv .venv && .venv/bin/pip install -r requirements.txt")
        else:
            _err(f"  Install manually:\n  {manual}")
        return False

    still_bad = [d.spec for d in problems if check_dependency(d)[0] != "ok"]
    if still_bad:
        _err("[T-Zero] Still unavailable after install: " + ", ".join(still_bad))
        return False
    _err("[T-Zero] Dependencies ready.")
    return True


def _line(level: str, text: str) -> str:
    return f"  [{level:^4}] {text}"


def _tzero_scripts_directory() -> Path:
    executable = "tzero.exe" if os.name == "nt" else "tzero"
    for scheme in (sysconfig.get_default_scheme(), sysconfig.get_preferred_scheme("user")):
        scripts = Path(sysconfig.get_path("scripts", scheme)).resolve()
        if (scripts / executable).is_file():
            return scripts
    raise ValueError("No T-Zero executable was found for this Python installation.")


def _append_windows_user_path(scripts: Path) -> bool:
    import ntpath
    import winreg

    directory = str(scripts)

    def normalize(value: str) -> str:
        return ntpath.normcase(ntpath.normpath(winreg.ExpandEnvironmentStrings(value)))

    access = winreg.KEY_READ | winreg.KEY_SET_VALUE
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, "Environment", 0, access) as key:
        try:
            current, kind = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            current, kind = "", winreg.REG_EXPAND_SZ
        if kind not in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
            raise ValueError("The Windows user PATH is not a string.")
        if any(normalize(entry) == normalize(directory) for entry in current.split(";") if entry):
            return False
        separator = ";" if current and not current.endswith(";") else ""
        winreg.SetValueEx(key, "Path", 0, kind, current + separator + directory)
    return True


def _append_shell_path(scripts: Path, config: Path) -> bool:
    import fcntl

    directory = shlex.quote(str(scripts))
    entry = f'case ":$PATH:" in *:{directory}:*) ;; *) export PATH="${{PATH:+$PATH:}}"{directory} ;; esac'
    with config.open("a+", encoding="utf-8", errors="surrogateescape", newline="") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        handle.seek(0)
        current = handle.read()
        if entry in current.splitlines():
            return False
        if current and not current.endswith("\n"):
            handle.write("\n")
        handle.write(f"# Added by T-Zero\n{entry}\n")
    return True


def add_to_user_path(shell: Optional[str] = None) -> int:
    """Add an installed T-Zero launcher to the user's PATH on explicit request."""
    try:
        scripts = _tzero_scripts_directory()
        separator = ";" if os.name == "nt" else ":"
        if any(char in str(scripts) for char in (separator, "\r", "\n")):
            raise ValueError("The T-Zero executable directory contains a PATH separator or newline.")
        if os.name == "nt":
            if shell:
                raise ValueError("--shell applies to Bash and Zsh on Unix.")
            changed = _append_windows_user_path(scripts)
            target = "the Windows user PATH"
        else:
            shell = shell or Path(os.environ.get("SHELL", "")).name
            if shell not in ("bash", "zsh"):
                raise ValueError("Select Bash or Zsh with --shell bash or --shell zsh.")
            config_dir = Path.home()
            if shell == "zsh" and os.environ.get("ZDOTDIR"):
                config_dir = Path(os.environ["ZDOTDIR"]).expanduser()
            config = config_dir / f".{shell}rc"
            changed = _append_shell_path(scripts, config)
            target = str(config)
    except (OSError, ValueError) as exc:
        _err(f"[T-Zero] Could not update PATH: {exc}")
        return 1

    if changed:
        print(f"Added {scripts} to {target}. Open a new shell to use the updated PATH.")
    else:
        print(f"{scripts} is already configured in {target}.")
    return 0


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Check Python dependencies and configure T-Zero's user PATH.")
    parser.add_argument(
        "--add-to-path", action="store_true", help="Persist T-Zero's executable directory in your user PATH."
    )
    parser.add_argument("--shell", choices=("bash", "zsh"), help="Select the shell configuration file to update on Unix.")
    args = parser.parse_args()
    if args.add_to_path:
        return add_to_user_path(args.shell)
    if args.shell:
        parser.error("--shell requires --add-to-path")
    return run_doctor()


def _run_deep_subsystem_check() -> int:
    """Exercise all 9 v11 offline subsystems and report pass/fail. Returns failure count."""
    import tempfile
    from pathlib import Path

    print("\nDeep Offline Subsystem Self-Check:")
    checks = []

    with tempfile.TemporaryDirectory() as tmpdir:
        # 1. BPE Tokenizer
        try:
            from tzero.tzero_polyglot import count_bpe_tokens
            tok = count_bpe_tokens("def hello(): pass\n")
            if not (isinstance(tok, int) and tok > 0):
                raise ValueError("unexpected diagnostic result")
            checks.append(("BPE Tokenizer", True, ""))
        except Exception as exc:
            checks.append(("BPE Tokenizer", False, str(exc)))

        # 2. Polyglot AST Reducer
        try:
            from tzero.tzero_polyglot import PolyglotTokenReducer
            r = PolyglotTokenReducer()
            out = r.reduce_code("def foo(x: int) -> int:\n    return x + 1\n", filename="foo.py")
            if not ("def foo" in out):
                raise ValueError("unexpected diagnostic result")
            ts = r.reduce_code("export function greet(name: string): string { return name; }", filename="sample.ts")
            if not ("greet" in ts):
                raise ValueError("unexpected diagnostic result")
            checks.append(("Polyglot AST Reducer", True, ""))
        except Exception as exc:
            checks.append(("Polyglot AST Reducer", False, str(exc)))

        # 3. Zero-Leak Engine
        try:
            from tzero.tzero_security import ZeroLeakEngine
            fake_key = "sk" + "-" + "a" * 32
            result = ZeroLeakEngine.scan_text(fake_key)
            if not (isinstance(result, list) and len(result) > 0):
                raise ValueError("unexpected diagnostic result")
            checks.append(("Zero-Leak Engine", True, ""))
        except Exception as exc:
            checks.append(("Zero-Leak Engine", False, str(exc)))

        # 4. LSP Server
        try:
            from tzero.tzero_lsp import TZeroLSPServer
            lsp = TZeroLSPServer(workspace_dir=tmpdir)
            py_path = os.path.join(tmpdir, "sample.py")
            code = f'SERVICE_KEY = "{fake_key}"\n' + "def greet(name: str) -> str:\n    return name\n"
            Path(py_path).write_text(code, encoding="utf-8")
            uri = Path(py_path).as_uri()
            opened = lsp.handle_message({
                "jsonrpc": "2.0",
                "method": "textDocument/didOpen",
                "params": {"textDocument": {"uri": uri, "text": code}},
            })
            hover = lsp.compute_hover(uri, code, line=1, character=4)
            if hover is None:
                raise ValueError("unexpected diagnostic result")
            diagnostics = opened[0]["params"]["diagnostics"]
            if not (lsp.compute_code_actions(uri, code, diagnostics)):
                raise ValueError("unexpected diagnostic result")
            checks.append(("LSP Server", True, ""))
        except Exception as exc:
            checks.append(("LSP Server", False, str(exc)))

        # 5. Lifecycle Hooks
        try:
            from tzero.tzero_hooks import evaluate_pre_tool_use, evaluate_post_tool_use
            blocked = evaluate_pre_tool_use(
                {"tool_name": "Read", "tool_input": {"file_path": ".env"}},
                workspace_dir=tmpdir,
            )
            if not (blocked["decision"] == "block"):
                raise ValueError("unexpected diagnostic result")
            big = "def x(): pass\n" * 20
            pruned = evaluate_post_tool_use(
                {"tool_name": "Read", "tool_input": {"file_path": "f.py"}, "tool_response": big},
                workspace_dir=tmpdir,
                max_chars=50,
            )
            if not (pruned["decision"] == "prune"):
                raise ValueError("unexpected diagnostic result")
            checks.append(("Lifecycle Hooks", True, ""))
        except Exception as exc:
            checks.append(("Lifecycle Hooks", False, str(exc)))

        # 6. Federation Sync
        try:
            from tzero.tzero_federation import FederationSyncEngine
            peer_ws = os.path.join(tmpdir, "peer")
            os.mkdir(peer_ws)
            peer_py = os.path.join(peer_ws, "ledger.py")
            with open(peer_py, "w", encoding="utf-8") as fh:
                fh.write("class Ledger:\n    pass\n")
            manifest_file = os.path.join(peer_ws, "manifest.json")
            exported = FederationSyncEngine.export_manifest(peer_ws, repo_name="deep-peer", out_file=manifest_file)
            if not (FederationSyncEngine.verify_manifest(exported)):
                raise ValueError("unexpected diagnostic result")
            imp = FederationSyncEngine.import_manifest(tmpdir, manifest_file)
            if not (imp["verified"]):
                raise ValueError("unexpected diagnostic result")
            checks.append(("Federation Sync", True, ""))
        except Exception as exc:
            checks.append(("Federation Sync", False, str(exc)))

        # 7. SCIP Importer
        try:
            from tzero.tzero_scip import ScipIndexImporter
            sample = {"documents": [{"relative_path": "a.py", "occurrences": [
                {"range": [0, 0, 0, 5], "symbol": "MyClass", "symbol_roles": 1},
            ]}]}
            graph = ScipIndexImporter.from_scip_dict(sample)
            if not (graph.format_name in ("scip", "scip-dict")):
                raise ValueError("unexpected diagnostic result")
            checks.append(("SCIP Importer", True, ""))
        except Exception as exc:
            checks.append(("SCIP Importer", False, str(exc)))

        # 8. Contracts & SARIF
        try:
            from tzero.tzero_contracts import ASTContractComparator
            old = "def foo(x: int) -> int:\n    return x\n"
            new = "def foo(x: int, y: int) -> int:\n    return x + y\n"
            diff_rep = ASTContractComparator.compare_code(old, new, file_path="f.py")
            if not (diff_rep.is_breaking):
                raise ValueError("unexpected diagnostic result")
            sarif = ASTContractComparator.format_sarif_report([diff_rep])
            if not (sarif.get("version") == "2.1.0"):
                raise ValueError("unexpected diagnostic result")
            checks.append(("Contracts & SARIF", True, ""))
        except Exception as exc:
            checks.append(("Contracts & SARIF", False, str(exc)))

        # 9. Agent Kernel & Snapshot
        try:
            from tzero.tzero_rust_bridge import AgentKernelSandbox
            from tzero.tzero_snapshot import SnapshotEngine
            kernel = AgentKernelSandbox(workspace_dir=tmpdir)
            if not (kernel.validate_execution_plan({"allow_network": False, "read_paths": [tmpdir]})["allowed"]):
                raise ValueError("unexpected diagnostic result")
            if kernel.validate_execution_plan({"allow_network": True, "read_paths": [tmpdir]})["allowed"]:
                raise ValueError("unexpected diagnostic result")
            snap_py = os.path.join(tmpdir, "snap_test.py")
            with open(snap_py, "w", encoding="utf-8") as fh:
                fh.write("def snap_fn(): pass\n")
            snap = SnapshotEngine.create_snapshot(tmpdir)
            if not (snap.file_count >= 1):
                raise ValueError("unexpected diagnostic result")
            checks.append(("Agent Kernel & Snapshot", True, ""))
        except Exception as exc:
            checks.append(("Agent Kernel & Snapshot", False, str(exc)))

    failures = 0
    for name, passed, msg in checks:
        if passed:
            print(_line("OK", name))
        else:
            failures += 1
            print(_line("FAIL", f"{name}: {msg}"))
    return failures


def run_doctor(deep: bool = False) -> int:
    """Checks the environment and returns a process exit code."""
    print("T-Zero Doctor: environment check\n")
    failures = 0

    py = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    if sys.version_info >= MIN_PYTHON:
        print(_line("OK", f"Python {py}"))
    else:
        failures += 1
        print(_line("FAIL", f"Python {py}: version {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ is required"))

    if not deep:
        ensure_dependencies(include_mcp=True)
    for dep in REQUIRED + [MCP_DEPENDENCY]:
        status, version = check_dependency(dep)
        label = f"{dep.dist_name} {version or ''}".strip()
        if status == "ok":
            print(_line("OK", f"{label} ({dep.purpose})"))
        else:
            failures += 1
            print(_line("FAIL", f"{dep.dist_name}>={dep.min_version} is {status} ({dep.purpose})"))

    if importlib.util.find_spec("mcp") is not None:
        try:
            if importlib.util.find_spec("mcp.server.mcpserver") is not None:
                print(_line("OK", "MCP SDK flavor: MCPServer (mcp 2.x)"))
            else:
                print(_line("OK", "MCP SDK flavor: FastMCP (mcp 1.x)"))
        except (ImportError, ValueError):
            print(_line("OK", "MCP SDK flavor: FastMCP (mcp 1.x)"))

    if importlib.util.find_spec("tkinter") is not None:
        print(_line("OK", "tkinter (desktop GUI available)"))
    else:
        print(_line("WARN", "tkinter missing: the GUI is unavailable, the CLI and MCP server still work "
                            "(Debian/Ubuntu: sudo apt install python3-tk)"))

    if shutil.which("git"):
        print(_line("OK", "git found (commit history and diff features)"))
    else:
        print(_line("WARN", "git not found: git features are disabled"))

    try:
        import keyring
        backend = keyring.get_keyring()
        name = f"{type(backend).__module__}.{type(backend).__name__}"
        if "fail" in name.lower() or "null" in name.lower():
            print(_line("WARN", "no usable OS keyring backend: saving API keys in the app will not work; "
                                "set NVIDIA_API_KEY / OPENAI_API_KEY / GEMINI_API_KEY / OPENROUTER_API_KEY / "
                                "ANTHROPIC_API_KEY instead"))
        else:
            print(_line("OK", f"keyring backend: {name}"))
    except Exception as exc:
        print(_line("WARN", f"keyring could not be checked: {exc}"))

    if deep:
        from tzero.tzero_polyglot import _ALLOW_BPE_DOWNLOAD

        token = _ALLOW_BPE_DOWNLOAD.set(False)
        try:
            failures += _run_deep_subsystem_check()
        finally:
            _ALLOW_BPE_DOWNLOAD.reset(token)

    print()
    if failures:
        print(f"{failures} problem(s) found. See the FAIL lines above.")
        return 1
    print("All required checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
