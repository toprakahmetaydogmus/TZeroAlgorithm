# -*- coding: utf-8 -*-
"""Idempotently append the T-Zero Pro upgrade/support block to all published GitHub Releases."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLOCK_PATH = ROOT / ".github" / "RELEASE_UPGRADE_BLOCK.md"
MARKER = "<!-- tzero-pro-upgrade-block -->"


def main() -> int:
    block = BLOCK_PATH.read_text(encoding="utf-8").strip()
    raw = subprocess.check_output(
        ["gh", "release", "list", "--limit", "100", "--json", "tagName,isDraft"],
        text=True,
        encoding="utf-8",
    )
    releases = json.loads(raw)
    published = [r["tagName"] for r in releases if not r.get("isDraft")]
    print(f"Found {len(published)} published releases.")

    updated = 0
    skipped = 0
    failed = 0

    for tag in published:
        body = subprocess.check_output(
            ["gh", "release", "view", tag, "--json", "body", "-q", ".body"],
            text=True,
            encoding="utf-8",
        )
        if MARKER in body:
            skipped += 1
            continue

        new_body = (body.rstrip() + "\n\n" + block + "\n") if body.strip() else (block + "\n")
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as tf:
            tf.write(new_body)
            tmp_path = Path(tf.name)
        try:
            res = subprocess.run(
                ["gh", "release", "edit", tag, "--notes-file", str(tmp_path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if res.returncode == 0:
                updated += 1
                print(f"  [OK] {tag}")
            else:
                failed += 1
                print(f"  [FAIL] {tag}: {res.stderr.strip()}", file=sys.stderr)
        finally:
            tmp_path.unlink(missing_ok=True)

    print(f"Done: updated={updated}, skipped={skipped}, failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
