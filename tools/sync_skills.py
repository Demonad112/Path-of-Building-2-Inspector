#!/usr/bin/env python3
"""Vendor ``src/pob2_workbench`` into each skill so every skill folder is self-contained.

Skills are installed by copying a single folder into an AI skill environment, so they
cannot import from the repository. This script copies the (shared) package into
``skills/<skill>/scripts/pob2_workbench/``.

    python tools/sync_skills.py          # update the vendored copies
    python tools/sync_skills.py --check  # exit 1 if any copy is out of date (used by tests/CI)
"""

from __future__ import annotations

import argparse
import filecmp
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "src" / "pob2_workbench"

DECODE_MODULES = ["__init__.py", "codec.py", "formatting.py", "render_decode.py", "xmlparse.py"]
FULL_EXCLUDE = {"mcp_server.py", "__pycache__"}

SKILLS = {
    "pob2-decoder": DECODE_MODULES,  # pure stdlib, no engine
    "pob2-inspector": None,  # full package (engine + Lua runners)
    "pob2-workbench": None,
}


def wanted_files(only):
    if only is not None:
        return [PKG / name for name in only]
    files = []
    for path in sorted(PKG.rglob("*")):
        if path.is_dir() or any(part in FULL_EXCLUDE for part in path.relative_to(PKG).parts):
            continue
        if path.suffix in (".pyc",):
            continue
        files.append(path)
    return files


def vendored_dir(skill: str) -> Path:
    return ROOT / "skills" / skill / "scripts" / "pob2_workbench"


def sync(check: bool) -> int:
    stale = []
    for skill, only in SKILLS.items():
        dest = vendored_dir(skill)
        wanted = {p.relative_to(PKG): p for p in wanted_files(only)}
        present = (
            {p.relative_to(dest) for p in dest.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
            if dest.exists()
            else set()
        )
        for rel, src in wanted.items():
            target = dest / rel
            if not target.exists() or not filecmp.cmp(src, target, shallow=False):
                stale.append(str(target.relative_to(ROOT)))
                if not check:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, target)
        for rel in present - set(wanted):
            stale.append(str((dest / rel).relative_to(ROOT)) + " (extra)")
            if not check:
                (dest / rel).unlink()
    if check:
        if stale:
            print("Vendored skill copies are out of date; run `python tools/sync_skills.py`:")
            print("\n".join("  " + s for s in stale))
            return 1
        print("Vendored skill copies are up to date.")
        return 0
    print(f"Synced {len(stale)} file(s)." if stale else "Already up to date.")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="Only verify; do not write.")
    sys.exit(sync(ap.parse_args().check))
