# -*- coding: utf-8 -*-
"""T-Zero Context Architect V4 - Startup Wrapper.

Developer: Toprak Ahmet Aydoğmuş (Siber Akademi)
LinkedIn: https://linkedin.com/in/toprak-ahmet-aydo%C4%9Fmu%C5%9F-60462534b/
Bio & Socials: https://hopp.bio/siberegitim
GitHub: https://github.com/toprakahmetaydogmus/TZeroAlgorithm

Points to unified single-file layout: tzero_v3.py
"""

import os
import sys
import multiprocessing


def _setup_windows_streams():
    """Ensure standard streams are connected or safely redirected on Windows."""
    if sys.platform.startswith("win"):
        if len(sys.argv) > 1:
            try:
                import ctypes
                if ctypes.windll.kernel32.AttachConsole(-1):
                    try:
                        sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")
                    except Exception:
                        pass
                    try:
                        sys.stderr = open("CONOUT$", "w", encoding="utf-8", errors="replace")
                    except Exception:
                        pass
                    try:
                        sys.stdin = open("CONIN$", "r", encoding="utf-8", errors="replace")
                    except Exception:
                        pass
            except Exception:
                pass
        if sys.stdout is None:
            try:
                sys.stdout = open(os.devnull, "w", encoding="utf-8", errors="replace")
            except Exception:
                import io
                sys.stdout = io.StringIO()
        if sys.stderr is None:
            try:
                import os
                sys.stderr = open(os.devnull, "w", encoding="utf-8", errors="replace")
            except Exception:
                import io
                sys.stderr = io.StringIO()


try:
    from tzero.tzero_terminal import init_terminal
    init_terminal()
except Exception:
    pass

_setup_windows_streams()

from tzero.tzero_v3 import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    if sys.platform == "win32" and getattr(sys, "frozen", False) and len(sys.argv) == 2 and sys.argv[1] == "--skip-startup-update":
        sys.argv.pop()
        main()
        sys.exit(0)
    if sys.platform == "win32" and getattr(sys, "frozen", False) and len(sys.argv) == 1:
        try:
            from tzero.desktop_updater import check_on_startup
            if check_on_startup():
                sys.exit(0)
        except Exception:
            pass  # An updater failure must not prevent normal startup.
    main()

