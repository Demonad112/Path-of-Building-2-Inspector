"""``pob2-workbench`` command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import __version__
from .api import (
    inspect_build,
    optimize_build,
    read_source,
    render_report,
    to_xml,
)
from .engine import DEFAULT_ENGINE_DIR, EngineError, ensure_engine
from .optimizer import DPS_STATS, GOALS, PASSES, optimization_json


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="pob2-workbench",
        description=(
            "Decode, inspect and live-optimize Path of Building 2 builds with PoB2's own headless "
            "LuaJIT calculation engine."
        ),
        epilog="Example: pob2-workbench --file code.txt --optimize all --goal balanced "
        "--out-md report.md --apply-best",
    )
    src = p.add_mutually_exclusive_group()
    src.add_argument("--file", help="File with a PoB2 share code or XML export ('-' reads stdin).")
    src.add_argument("--code", help="Inline PoB2 share code (long codes: prefer --file or stdin).")

    p.add_argument(
        "--optimize",
        metavar="PASSES",
        default="none",
        help="Comma list of passes: all, none, " + ", ".join(PASSES) + " (default: none = inspect only).",
    )
    p.add_argument("--goal", choices=GOALS, default="balanced", help="What to rank upgrades by (default: balanced).")
    p.add_argument(
        "--dps-stat",
        choices=DPS_STATS,
        default="auto",
        help="DPS stat to optimize: auto (TotalDPS if the skill uses showAverage, else CombinedDPS), "
        "combined, total or full (FullDPS).",
    )
    p.add_argument("--top", type=int, default=10, help="Rows per ranking table (default: 10).")
    p.add_argument("--group", type=int, help="Socket group to optimize (default: the build's main group).")
    p.add_argument("--support-slots", type=int, default=5, help="Support sockets per skill used to flag additions (default: 5).")
    p.add_argument("--max-path", type=int, default=5, help="Max passive path length for notable quick wins (default: 5).")
    p.add_argument("--max-seconds", type=int, default=240, help="Time budget per optimizer pass (default: 240).")
    p.add_argument("--probes-file", help="JSON list of {id,label,line} objects replacing the default affix probes.")
    p.add_argument(
        "--apply-best",
        action="store_true",
        help="Apply the winning changes (re-verified each round) and export a fresh PoB2 share code.",
    )
    p.add_argument("--apply-rounds", type=int, default=3, help="Max greedy apply rounds (default: 3).")
    p.add_argument(
        "--allow-res-drop",
        action="store_true",
        help="Let --apply-best equip uniques that push an elemental resistance below the cap.",
    )

    p.add_argument("--no-calc", action="store_true", help="XML-only: skip the headless LuaJIT engine entirely.")
    p.add_argument("--format", choices=("markdown", "json"), default="markdown", help="Output format.")
    p.add_argument("--out-md", metavar="PATH", help="Write the report here (e.g. pob2_decoded_report.md).")
    p.add_argument("--out-code", metavar="PATH", help="Write the exported PoB2 share code here (with --apply-best).")
    p.add_argument("--raw-xml", metavar="PATH", help="Save the decompressed build XML.")

    p.add_argument(
        "--engine-dir",
        default=DEFAULT_ENGINE_DIR,
        help=f"PathOfBuilding-PoE2 checkout (default: {DEFAULT_ENGINE_DIR}; env POB2_ENGINE_DIR).",
    )
    p.add_argument("--auto-install", action="store_true", help="Try `apt-get install luajit` when LuaJIT is missing.")
    p.add_argument("--update-engine", action="store_true", help="Delete and re-clone the engine checkout, then exit.")
    p.add_argument("--version", action="version", version=f"pob2-workbench {__version__}")
    return p


def _parse_passes(spec: str, apply_best: bool) -> List[str]:
    names = [s.strip().lower() for s in spec.split(",") if s.strip()]
    if not names or names == ["none"]:
        return list(PASSES) if apply_best else []
    if "all" in names:
        return list(PASSES)
    bad = [n for n in names if n not in PASSES]
    if bad:
        raise ValueError(f"unknown --optimize value(s): {', '.join(bad)}")
    return names


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.update_engine:
        try:
            root = ensure_engine(args.engine_dir, auto_install=args.auto_install, update=True)
        except EngineError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(f"PathOfBuilding-PoE2 engine re-bootstrapped at {root}")
        return 0

    if not args.file and args.code is None:
        parser.error("one of --file or --code is required")

    try:
        passes = _parse_passes(args.optimize, args.apply_best)
        source = read_source(args.file, args.code)
        xml_text, warn = to_xml(source)
        if args.raw_xml:
            Path(args.raw_xml).write_text(xml_text, encoding="utf-8")

        data = inspect_build(
            source,
            live=not args.no_calc,
            engine_dir=args.engine_dir,
            auto_install=args.auto_install,
        )

        opt: Optional[Dict[str, Any]] = None
        if passes:
            if args.no_calc:
                raise ValueError("--optimize needs the headless engine; remove --no-calc.")
            probes = None
            if args.probes_file:
                probes = json.loads(Path(args.probes_file).read_text(encoding="utf-8"))
            opt = optimize_build(
                source,
                engine_dir=args.engine_dir,
                auto_install=args.auto_install,
                goal=args.goal,
                passes=passes,
                top=args.top,
                dps_stat=args.dps_stat,
                group=args.group,
                apply_best=args.apply_best,
                apply_rounds=args.apply_rounds,
                allow_res_drop=args.allow_res_drop,
                node_max_path=args.max_path,
                support_slots=args.support_slots,
                max_seconds=args.max_seconds,
                probes=probes,
            )
    except (EngineError, ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        payload: Dict[str, Any] = {"build": data}
        if opt:
            payload["optimization"] = json.loads(optimization_json(opt))
        text = json.dumps(payload, indent=2)
    else:
        text = render_report(data, opt, top=args.top)

    if args.out_code:
        if not (opt and opt.get("exportedCode")):
            print("Warning: --out-code needs --apply-best; nothing written.", file=sys.stderr)
        else:
            Path(args.out_code).write_text(opt["exportedCode"] + "\n", encoding="utf-8")

    if args.out_md:
        Path(args.out_md).write_text(text, encoding="utf-8")
        print(f"Report written to {args.out_md}")
        if opt and opt.get("applied"):
            ap = opt["applied"]
            print(
                f"Applied {len(ap.get('rounds', []))} change(s): "
                f"DPS {ap.get('dpsPct', 0):+.1f}%, EHP {ap.get('ehpPct', 0):+.1f}%"
            )
    else:
        print(text)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
