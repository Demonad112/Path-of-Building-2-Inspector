"""Bootstrap and drive the headless PathOfBuilding-PoE2 LuaJIT engine.

One-time bootstrap (into ``/tmp/pob2-engine`` by default, or ``--engine-dir`` /
``$POB2_ENGINE_DIR``):

1. shallow-clone ``PathOfBuildingCommunity/PathOfBuilding-PoE2``
2. drop a pure-Lua ``lua-utf8.lua`` shim into ``runtime/lua/``
3. patch PoB2's non-standard Lua syntax (see :mod:`pob2_workbench.luapatch`)

Subsequent runs reuse the checkout and finish in roughly 5-15 seconds.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .luapatch import PATCH_VERSION, needs_patch, patch_lua_source

POB2_REPO_URL = "https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2.git"
ENGINE_MARKER = ".pob2_workbench_engine"
LUA_DIR = Path(__file__).resolve().parent / "lua"


def default_engine_dir() -> str:
    env = os.environ.get("POB2_ENGINE_DIR")
    if env:
        return env
    if os.name == "posix":
        return "/tmp/pob2-engine"
    return os.path.join(tempfile.gettempdir(), "pob2-engine")


DEFAULT_ENGINE_DIR = default_engine_dir()

LUA_UTF8_SHIM = """-- Pure-Lua stand-in for the native `lua-utf8` module PoB2 requires.
-- Byte-oriented (PoB2 only uses find/gsub/match/next/reverse/sub on ASCII-heavy text).
local M = {}
for k, v in pairs(string) do M[k] = v end
M.next = function(s, i, step)
    i = i or 1
    step = step or 1
    local p = i + step
    if p < 1 or p > #s + 1 then return nil end
    return p
end
M.insert = function(s, idx, sub)
    if sub == nil then return s .. idx end
    return s:sub(1, idx - 1) .. sub .. s:sub(idx)
end
M.remove = function(s, start, stop)
    stop = stop or start
    return s:sub(1, start - 1) .. s:sub(stop + 1)
end
return M
"""

_CHECK_SYNTAX_LUA = """
local bad = 0
for line in io.lines() do
  local f, err = loadfile(line)
  if not f then bad = bad + 1 io.write(err, "\\n") end
end
os.exit(bad == 0 and 0 or 1)
"""


class EngineError(RuntimeError):
    """Raised when the headless engine cannot be prepared or run."""


def luajit_available() -> bool:
    return shutil.which("luajit") is not None


def _try_install_luajit() -> None:
    """Best-effort ``apt-get install luajit`` (only used with ``auto_install=True``)."""
    sudo = [] if (hasattr(os, "geteuid") and os.geteuid() == 0) else ["sudo"]
    for cmd in (["apt-get", "update", "-qq"], ["apt-get", "install", "-y", "-qq", "luajit"]):
        try:
            subprocess.run(
                sudo + cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=180,
                check=False,
            )
        except Exception:
            return


def _patch_engine_sources(engine_dir: Path) -> List[str]:
    """Patch every Lua file that needs it; return the paths that were rewritten."""
    changed: List[str] = []
    for dp, _, fns in os.walk(engine_dir / "src"):
        for fn in fns:
            if not fn.endswith(".lua"):
                continue
            fp = Path(dp) / fn
            text = fp.read_text(encoding="utf-8", errors="replace")
            if not needs_patch(text):
                continue
            new_text = patch_lua_source(text)
            if new_text != text:
                fp.write_text(new_text, encoding="utf-8")
                changed.append(str(fp))
    return changed


def _unparseable_files(engine_dir: Path) -> List[str]:
    """Ask LuaJIT to compile every engine source file; return syntax errors found."""
    files = [
        os.path.join(dp, fn)
        for dp, _, fns in os.walk(engine_dir / "src")
        for fn in fns
        if fn.endswith(".lua")
    ]
    proc = subprocess.run(
        ["luajit", "-e", _CHECK_SYNTAX_LUA],
        input="\n".join(files),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=120,
    )
    return [] if proc.returncode == 0 else proc.stdout.strip().splitlines()


def ensure_engine(
    engine_dir: Optional[str] = None,
    auto_install: bool = False,
    update: bool = False,
) -> Path:
    """Make sure LuaJIT and a patched PathOfBuilding-PoE2 checkout exist; return the engine dir.

    ``auto_install`` permits an ``apt-get install luajit`` attempt when LuaJIT is missing.
    ``update`` discards a previous bootstrap (only if it carries our marker) and re-clones.
    """
    root = Path(engine_dir or DEFAULT_ENGINE_DIR)

    if not luajit_available() and auto_install:
        _try_install_luajit()
    if not luajit_available():
        raise EngineError(
            "luajit is not installed. Install it (e.g. `sudo apt-get install luajit` or "
            "`brew install luajit`) or re-run with --auto-install."
        )

    marker = root / ENGINE_MARKER
    if update and root.exists():
        if not marker.exists():
            raise EngineError(
                f"Refusing to delete {root}: it was not created by pob2-workbench (missing {ENGINE_MARKER})."
            )
        shutil.rmtree(root)

    wrapper = root / "src" / "HeadlessWrapper.lua"
    if not wrapper.exists():
        if not shutil.which("git"):
            raise EngineError("git is not installed; cannot clone PathOfBuilding-PoE2.")
        if root.exists() and any(root.iterdir()):
            raise EngineError(
                f"{root} exists, is not empty and is not a PathOfBuilding-PoE2 checkout. "
                "Pick another --engine-dir."
            )
        root.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            ["git", "clone", "--depth", "1", "--single-branch", POB2_REPO_URL, str(root)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            timeout=300,
        )
        if proc.returncode != 0:
            raise EngineError(f"Failed to clone PathOfBuilding-PoE2: {proc.stderr.strip()[-300:]}")

    shim = root / "runtime" / "lua" / "lua-utf8.lua"
    if not shim.exists():
        shim.parent.mkdir(parents=True, exist_ok=True)
        shim.write_text(LUA_UTF8_SHIM, encoding="utf-8")

    if not marker.exists() or marker.read_text(encoding="utf-8").strip() != PATCH_VERSION:
        _patch_engine_sources(root)
        broken = _unparseable_files(root)
        if broken:
            raise EngineError(
                "PathOfBuilding-PoE2 still contains Lua syntax LuaJIT rejects after patching:\n  "
                + "\n  ".join(broken[:8])
            )
        marker.write_text(PATCH_VERSION, encoding="utf-8")
    return root


def engine_version(engine_dir: Path) -> str:
    """Best-effort PoB2 version string (from manifest.xml) for report headers."""
    try:
        text = (engine_dir / "manifest.xml").read_text(encoding="utf-8", errors="replace")
        import re

        m = re.search(r'<Version\s+number="([^"]+)"', text)
        return m.group(1) if m else ""
    except OSError:
        return ""


def run_lua(
    script: str,
    xml_text: str,
    config: Optional[Dict[str, Any]] = None,
    engine_dir: Optional[str] = None,
    auto_install: bool = False,
    timeout: int = 600,
) -> Dict[str, Any]:
    """Run ``lua/<script>`` inside the headless engine and return its JSON payload.

    The script receives the build XML path in ``POB2_XML_PATH``, a JSON options file in
    ``POB2_CONFIG`` and must write its result to ``POB2_OUT_JSON``.
    """
    root = ensure_engine(engine_dir, auto_install=auto_install)
    script_path = LUA_DIR / script
    if not script_path.exists():  # pragma: no cover - packaging error
        raise EngineError(f"Missing bundled Lua runner: {script_path}")

    with tempfile.TemporaryDirectory(prefix="pob2_calc_") as tmp:
        xml_path = os.path.join(tmp, "build.xml")
        cfg_path = os.path.join(tmp, "config.json")
        out_path = os.path.join(tmp, "out.json")
        Path(xml_path).write_text(xml_text, encoding="utf-8")
        Path(cfg_path).write_text(json.dumps(config or {}), encoding="utf-8")

        env = os.environ.copy()
        runtime_lua = root / "runtime" / "lua"
        env["LUA_PATH"] = f"{runtime_lua}/?.lua;{runtime_lua}/?/init.lua;;"
        env["POB2_XML_PATH"] = xml_path
        env["POB2_CONFIG"] = cfg_path
        env["POB2_OUT_JSON"] = out_path
        env["POB2_LUA_DIR"] = str(LUA_DIR)
        env["POB2_ENGINE_VERSION"] = engine_version(root)

        try:
            proc = subprocess.run(
                ["luajit", str(script_path)],
                cwd=str(root / "src"),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout,
                text=True,
                errors="replace",
            )
        except subprocess.TimeoutExpired as exc:
            raise EngineError(f"Headless PoB2 run timed out after {timeout}s.") from exc

        if proc.returncode != 0 or not os.path.exists(out_path):
            tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-10:]
            raise EngineError("Headless PoB2 engine failed: " + " | ".join(tail))
        with open(out_path, "r", encoding="utf-8") as fh:
            return json.load(fh)
