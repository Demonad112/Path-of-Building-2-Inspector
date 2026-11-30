"""High-level, dependency-free API used by the CLI, the MCP server and the skill launchers."""

from __future__ import annotations

import re
import sys
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .codec import decode_pob_code
from .engine import DEFAULT_ENGINE_DIR, EngineError, run_lua
from .optimizer import optimize_xml, render_optimizer_markdown
from .render_decode import render_decode_markdown
from .render_inspect import render_inspect_markdown
from .xmlparse import extract_xml_data


def read_source(file: Optional[str] = None, code: Optional[str] = None) -> str:
    """Read a PoB2 code (or raw XML) from a file path, ``-`` for stdin, or an inline string."""
    if file == "-":
        return sys.stdin.read()
    if file:
        with open(file, "r", encoding="utf-8") as fh:
            return fh.read()
    if code is not None:
        return code
    raise ValueError("Provide a file path (or '-') or an inline code.")


def to_xml(source: str) -> Tuple[str, Optional[str]]:
    """Return ``(xml_text, warning)`` for a share code; raw PoB2 XML passes straight through."""
    stripped = source.lstrip("﻿ \t\r\n")
    if stripped.startswith("<"):
        return stripped, None
    return decode_pob_code(source)


def decode_build(source: str) -> Dict[str, Any]:
    """Decode a share code into structured data (stats cached in the XML, items, skills...)."""
    xml_text, warn = to_xml(source)
    data = extract_xml_data(xml_text)
    if warn:
        data["warnings"].insert(0, warn)
    data["xml_length"] = len(xml_text)
    return data


def inspect_build(
    source: str,
    live: bool = True,
    engine_dir: Optional[str] = None,
    auto_install: bool = False,
) -> Dict[str, Any]:
    """Decode a build and, when ``live``, evaluate every socket group and sub-skill headlessly."""
    xml_text, warn = to_xml(source)
    data = extract_xml_data(xml_text)
    if warn:
        data["warnings"].insert(0, warn)
    if live:
        try:
            data["live"] = run_lua(
                "inspect.lua", xml_text, {}, engine_dir=engine_dir, auto_install=auto_install, timeout=300
            )
        except EngineError as exc:
            data["warnings"].append(
                f"Live per-skill calculation unavailable ({exc}); showing XML snapshot only."
            )
    return data


def optimize_build(
    source: str,
    engine_dir: Optional[str] = None,
    auto_install: bool = False,
    **options: Any,
) -> Dict[str, Any]:
    """Run the live optimizer; ``options`` are forwarded to :func:`optimizer.optimize_xml`."""
    xml_text, _ = to_xml(source)
    return optimize_xml(xml_text, engine_dir=engine_dir, auto_install=auto_install, **options)


_SECTION_SPLIT = re.compile(r"(?m)^## ")


def _split_sections(markdown: str) -> Tuple[str, Dict[str, str]]:
    parts = _SECTION_SPLIT.split(markdown)
    preamble, sections = parts[0], {}
    for part in parts[1:]:
        title, _, body = part.partition("\n")
        sections[title.strip()] = f"## {title}\n{body}".rstrip() + "\n"
    return preamble, sections


def render_report(
    data: Dict[str, Any],
    opt: Optional[Dict[str, Any]] = None,
    top: int = 10,
) -> str:
    """Compose the full decoded report: inspection sections with the optimizer results spliced in."""
    preamble, sections = _split_sections(render_inspect_markdown(data, show_groups=True))
    out: List[str] = [preamble.rstrip() + "\n"]

    def take(prefix: str) -> Optional[str]:
        for name in list(sections):
            if name.startswith(prefix):
                return sections.pop(name)
        return None

    for prefix in ("Character Overview", "Per-Skill", "Defences"):
        sec = take(prefix)
        if sec:
            out.append(sec)
    if opt:
        out.append(render_optimizer_markdown(opt, top=top))
    for prefix in ("Equipment", "Passive Tree", "Configuration"):
        sec = take(prefix)
        if sec:
            out.append(sec)
    out.extend(sections.values())  # Build Notes and anything else
    return "\n".join(s.rstrip() + "\n" for s in out)


__all__ = [
    "DEFAULT_ENGINE_DIR",
    "decode_build",
    "inspect_build",
    "optimize_build",
    "read_source",
    "render_decode_markdown",
    "render_inspect_markdown",
    "render_optimizer_markdown",
    "render_report",
    "to_xml",
]
