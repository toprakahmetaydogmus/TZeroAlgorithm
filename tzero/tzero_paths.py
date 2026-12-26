# -*- coding: utf-8 -*-
"""Cross-platform path helpers for T-Zero."""

from __future__ import annotations

import os


def path_within(path: str, root: str) -> bool:
    """Return True when ``path`` is ``root`` itself or nested inside ``root``.

    Windows-safe: ``os.path.commonpath`` raises ``ValueError`` when the two
    paths are on different drives (for example a pytest ``tmp_path`` on ``F:``
    and a workspace on ``C:``). Such a path is simply not within the root.
    Both paths are normalised with ``realpath`` + ``normcase`` first so that
    symlinks, ``..`` segments and drive-letter casing cannot spoof containment.
    """
    if not path or not root:
        return False
    try:
        p = os.path.normcase(os.path.realpath(os.path.abspath(str(path))))
        r = os.path.normcase(os.path.realpath(os.path.abspath(str(root))))
        return os.path.commonpath([p, r]) == r
    except ValueError:
        return False
