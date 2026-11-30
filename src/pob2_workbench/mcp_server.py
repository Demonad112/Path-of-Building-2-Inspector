"""Optional local MCP server exposing decode / inspect / optimize tools.

Install with ``pip install -e ".[mcp]"`` and run ``pob2-workbench-mcp`` (stdio transport).
Claude Desktop / Cursor config::

    {"mcpServers": {"pob2-workbench": {"command": "pob2-workbench-mcp"}}}

Set ``POB2_ENGINE_DIR`` to reuse an existing PathOfBuilding-PoE2 checkout (for example the
one ``juddisjudd/pob-mcp`` uses via ``POB_MCP_SOURCE_DIR``).
"""

from __future__ import annotations

import json
import os
from typing import Any, List, Optional

from .api import (
    decode_build as _decode_build,
    inspect_build as _inspect_build,
    optimize_build as _optimize_build,
    render_decode_markdown,
    render_report,
)
from .optimizer import DPS_STATS, GOALS, PASSES, optimization_json

MAX_FILE_BYTES = 5 * 1024 * 1024


def _load(code: Optional[str], file_path: Optional[str]) -> str:
    if code and code.strip():
        return code
    if file_path:
        path = os.path.expanduser(file_path)
        if os.path.getsize(path) > MAX_FILE_BYTES:
            raise ValueError("file is larger than 5 MB; not a PoB2 code")
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()
    raise ValueError("Provide either `code` (PoB2 share code or XML) or `file_path`.")


def _engine_dir() -> Optional[str]:
    return os.environ.get("POB2_ENGINE_DIR") or None


def decode_build(code: str = "", file_path: str = "", format: str = "markdown") -> str:
    """Decode a Path of Building 2 share code (or XML) into stats, skills and items.

    Uses only the values cached in the build XML (no calculation). Truncated codes are
    recovered section by section and flagged with a warning. ``format``: markdown | json.
    """
    source = _load(code, file_path)
    if format == "json":
        return json.dumps(_decode_build(source), indent=2)
    return render_decode_markdown(_decode_build(source))


def inspect_build(code: str = "", file_path: str = "", live: bool = True, format: str = "markdown") -> str:
    """Inspect a build: live per-skill and sub-skill TotalDPS (sustained) vs CombinedDPS (per use).

    Runs PathOfBuilding-PoE2's headless LuaJIT engine over every socket group (first run
    bootstraps the engine, ~1 minute; later runs take ~5-15 s). Also returns grouped gear,
    passive keystones/notables, config and live-vs-XML deltas above 1%.
    """
    data = _inspect_build(_load(code, file_path), live=live, engine_dir=_engine_dir())
    if format == "json":
        return json.dumps(data, indent=2)
    return render_report(data, None)


def optimize_build(
    code: str = "",
    file_path: str = "",
    goal: str = "balanced",
    passes: Optional[List[str]] = None,
    top: int = 10,
    dps_stat: str = "auto",
    group: int = 0,
    apply_best: bool = False,
    format: str = "markdown",
) -> str:
    """Live DPS/EHP optimization using PoB2's own calculator.

    ``goal``: dps | ehp | balanced. ``passes``: any of gems, uniques, affixes, passives
    (default all). With ``apply_best`` the winning changes are applied and a fresh importable
    PoB2 share code is returned. ``dps_stat``: auto | combined | total | full.
    """
    if goal not in GOALS:
        raise ValueError(f"goal must be one of {GOALS}")
    if dps_stat not in DPS_STATS:
        raise ValueError(f"dps_stat must be one of {DPS_STATS}")
    source = _load(code, file_path)
    chosen = passes or list(PASSES)
    opt = _optimize_build(
        source,
        engine_dir=_engine_dir(),
        goal=goal,
        passes=chosen,
        top=top,
        dps_stat=dps_stat,
        group=group or None,
        apply_best=apply_best,
    )
    if format == "json":
        return optimization_json(opt)
    from .optimizer import render_optimizer_markdown

    return render_optimizer_markdown(opt, top=top)


def build_server() -> Any:
    """Create the MCP server (supports the mcp 1.x FastMCP and 2.x MCPServer APIs)."""
    try:
        from mcp.server.fastmcp import FastMCP as Server  # mcp 1.x
    except ImportError:
        try:
            from mcp.server.mcpserver import MCPServer as Server  # mcp 2.x
        except ImportError as exc:  # pragma: no cover
            raise SystemExit(
                "The MCP server needs the optional dependency: pip install 'pob2-workbench[mcp]'"
            ) from exc
    server = Server("pob2-workbench")
    for fn in (decode_build, inspect_build, optimize_build):
        server.tool()(fn)
    return server


def main() -> None:
    build_server().run()


if __name__ == "__main__":  # pragma: no cover
    main()
