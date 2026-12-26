# -*- coding: utf-8 -*-
"""PyInstaller runtime hook: auto-repair TCL_LIBRARY / TK_LIBRARY on frozen Windows builds.

Prevents:
    _tkinter.TclError: Can't find a usable init.tcl in the following directories
Checks _MEIPASS, exe dir, and system Python Tcl/Tk dirs, verifying init.tcl / tk.tcl exist.
Never hardcodes drive letters or build-machine paths.
"""

import os
import sys


def _find_dir_with_file(candidates, marker_file):
    for path in candidates:
        if path and os.path.isfile(os.path.join(path, marker_file)):
            return path
    return None


def _auto_repair_tcltk():
    base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    exe_dir = os.path.dirname(sys.executable)
    prefixes = []
    for p in (getattr(sys, "base_prefix", ""), getattr(sys, "prefix", "")):
        if p and p not in prefixes:
            prefixes.append(p)

    tcl_candidates = [
        os.path.join(base, "_tcl_data"),
        os.path.join(base, "tcl", "tcl8.6"),
        os.path.join(base, "tcl8.6"),
        os.path.join(base, "lib", "tcl8.6"),
        os.path.join(exe_dir, "_tcl_data"),
        os.path.join(exe_dir, "tcl", "tcl8.6"),
    ]
    tk_candidates = [
        os.path.join(base, "_tk_data"),
        os.path.join(base, "tcl", "tk8.6"),
        os.path.join(base, "tk8.6"),
        os.path.join(base, "lib", "tk8.6"),
        os.path.join(exe_dir, "_tk_data"),
        os.path.join(exe_dir, "tcl", "tk8.6"),
    ]
    for pref in prefixes:
        tcl_candidates.append(os.path.join(pref, "tcl", "tcl8.6"))
        tcl_candidates.append(os.path.join(pref, "lib", "tcl8.6"))
        tk_candidates.append(os.path.join(pref, "tcl", "tk8.6"))
        tk_candidates.append(os.path.join(pref, "lib", "tk8.6"))

    # Also check common Windows user/system Python installs as a final auto-repair fallback
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA", "")
        for root_dir in (
            os.path.join(local_app, "Programs", "Python") if local_app else "",
            os.path.join(os.environ.get("ProgramFiles", "C:\\Program Files")),
            "C:\\",
        ):
            if not root_dir or not os.path.isdir(root_dir):
                continue
            try:
                for entry in os.listdir(root_dir):
                    if entry.lower().startswith("python3"):
                        tcl_candidates.append(os.path.join(root_dir, entry, "tcl", "tcl8.6"))
                        tk_candidates.append(os.path.join(root_dir, entry, "tcl", "tk8.6"))
            except OSError:
                pass

    tcl_dir = _find_dir_with_file(tcl_candidates, "init.tcl")
    if tcl_dir:
        os.environ["TCL_LIBRARY"] = tcl_dir

    tk_dir = _find_dir_with_file(tk_candidates, "tk.tcl")
    if tk_dir:
        os.environ["TK_LIBRARY"] = tk_dir


if getattr(sys, "frozen", False):
    _auto_repair_tcltk()
