# -*- coding: utf-8 -*-
"""PyInstaller runtime hook: configure TCL_LIBRARY / TK_LIBRARY dynamically on frozen builds.

Prevents Windows GUI startup crash:
    _tkinter.TclError: Can't find a usable init.tcl in the following directories
Never hardcodes drive letters or build-machine paths.
"""

import os
import sys

if getattr(sys, "frozen", False):
    _base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    for _env_key, _candidates in (
        ("TCL_LIBRARY", ("_tcl_data", "tcl/tcl8.6", "tcl8.6")),
        ("TK_LIBRARY", ("_tk_data", "tcl/tk8.6", "tk8.6")),
    ):
        for _rel in _candidates:
            _path = os.path.join(_base, _rel)
            if os.path.isdir(_path):
                os.environ[_env_key] = _path
                break
