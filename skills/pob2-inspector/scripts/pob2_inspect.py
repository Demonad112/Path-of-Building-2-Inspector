#!/usr/bin/env python3
"""Path of Building 2 (PoB2) build inspector (self-contained skill launcher).

Decodes PoB2 share codes, groups all equipment, extracts defences/config/quest/tree/notes
data and (with --groups) runs PathOfBuilding-PoE2 headlessly via LuaJIT to calculate
per-skill and sub-skill TotalDPS (sustained) and CombinedDPS (per use / combined) for every
socket group, flagging showAverage skills and live-vs-XML deltas.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pob2_workbench.api import inspect_build, read_source, to_xml  # noqa: E402
from pob2_workbench.engine import DEFAULT_ENGINE_DIR  # noqa: E402
from pob2_workbench.render_inspect import render_inspect_markdown  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Decode and inspect a Path of Building 2 (PoB2) build code with per-skill and "
        "sub-skill DPS and grouped equipment."
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--file", help="Path to a text file containing the PoB2 build code (or '-' for stdin).")
    src.add_argument("--code", help="Raw PoB2 build code string.")
    parser.add_argument(
        "--groups",
        action="store_true",
        help="Run PathOfBuilding-PoE2 headlessly via LuaJIT for per-skill and sub-skill TotalDPS "
        "(sustained) and CombinedDPS (per use / combined) of every socket group.",
    )
    parser.add_argument("--no-calc", action="store_true", help="Skip the headless LuaJIT calculation (XML-only).")
    parser.add_argument(
        "--engine-dir",
        default=DEFAULT_ENGINE_DIR,
        help=f"PathOfBuilding-PoE2 checkout (default: {DEFAULT_ENGINE_DIR}).",
    )
    parser.add_argument("--auto-install", action="store_true", help="Try `apt-get install luajit` when missing.")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown", help="Output format.")
    parser.add_argument("--raw-xml", help="Optional path to save the raw decompressed XML.")
    args = parser.parse_args()

    try:
        raw_code = read_source(args.file, args.code)
        if args.raw_xml:
            xml_text, _ = to_xml(raw_code)
            with open(args.raw_xml, "w", encoding="utf-8") as out_fh:
                out_fh.write(xml_text)
        data = inspect_build(
            raw_code,
            live=args.groups and not args.no_calc,
            engine_dir=args.engine_dir,
            auto_install=args.auto_install,
        )
        if args.format == "json":
            print(json.dumps(data, indent=2))
        else:
            print(render_inspect_markdown(data, show_groups=args.groups))
        return 0
    except Exception as exc:  # noqa: BLE001 - report any problem to the agent
        print(f"Error inspecting PoB2 code: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
