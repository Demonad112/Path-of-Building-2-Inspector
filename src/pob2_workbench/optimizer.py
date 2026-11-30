"""Live DPS / EHP optimization on top of PoB2's headless calculator.

The heavy lifting happens in ``lua/optimize.lua``; this module prepares its options,
post-processes the JSON (diagnostics, share-code export) and renders Markdown tables.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Optional

from .codec import encode_pob_code
from .engine import run_lua
from .formatting import fmt_num, fmt_signed_pct

PASSES = ("gems", "uniques", "affixes", "passives")
GOALS = ("dps", "ehp", "balanced")
DPS_STATS = ("auto", "combined", "total", "full")

# Heuristic diagnostic thresholds (tuned for endgame builds; edit to taste).
RES_TARGET = 75
CHAOS_RES_MIN = 0
CHAOS_RES_ENDGAME = 50
HIT_CHANCE_MIN = 95
SPIRIT_FREE_FLAG = 30
LOW_PHYS_MAX_HIT = 5000
LOW_CHAOS_MAX_HIT = 3000


def optimize_xml(
    xml_text: str,
    goal: str = "balanced",
    passes: Optional[Iterable[str]] = None,
    top: int = 10,
    dps_stat: str = "auto",
    group: Optional[int] = None,
    apply_best: bool = False,
    apply_rounds: int = 3,
    allow_res_drop: bool = False,
    node_max_path: int = 5,
    support_slots: int = 5,
    max_seconds: int = 240,
    probes: Optional[List[Dict[str, str]]] = None,
    engine_dir: Optional[str] = None,
    auto_install: bool = False,
) -> Dict[str, Any]:
    """Run the optimizer passes against ``xml_text`` and return the enriched result dict."""
    if goal not in GOALS:
        raise ValueError(f"goal must be one of {GOALS}")
    if dps_stat not in DPS_STATS:
        raise ValueError(f"dps_stat must be one of {DPS_STATS}")
    chosen = list(passes) if passes else list(PASSES)
    bad = [p for p in chosen if p not in PASSES]
    if bad:
        raise ValueError(f"unknown optimization pass(es) {bad}; choose from {PASSES}")

    config: Dict[str, Any] = {
        "goal": goal,
        "passes": chosen,
        "top": top,
        "dpsStat": dps_stat,
        "apply": apply_best,
        "applyRounds": apply_rounds,
        "allowResDrop": allow_res_drop,
        "nodeMaxPath": node_max_path,
        "supportSlots": support_slots,
        "maxSeconds": max_seconds,
    }
    if group:
        config["group"] = group
    if probes:
        config["probes"] = probes

    result = run_lua(
        "optimize.lua",
        xml_text,
        config,
        engine_dir=engine_dir,
        auto_install=auto_install,
        timeout=max(600, max_seconds * 4 + 120),
    )
    for name in PASSES:  # stable shape: a pass that did not run is None
        result.setdefault(name, None)
    result.setdefault("applied", None)
    result["diagnostics"] = diagnose(result.get("baseOutput", {}))
    xml_out = result.pop("exportedXml", None)
    if xml_out:
        result["exportedCode"] = encode_pob_code(xml_out)
    return result


def diagnose(out: Dict[str, Any]) -> List[Dict[str, str]]:
    """Flag defensive / offensive bottlenecks from the live baseline output."""
    found: List[Dict[str, str]] = []

    def add(severity: str, text: str) -> None:
        found.append({"severity": severity, "text": text})

    def val(key: str) -> Optional[float]:
        v = out.get(key)
        return float(v) if isinstance(v, (int, float)) else None

    for label, key in (("Fire", "FireResist"), ("Cold", "ColdResist"), ("Lightning", "LightningResist")):
        v = val(key)
        if v is not None and v < RES_TARGET:
            add("warn", f"{label} resistance {v:.0f}% is below the {RES_TARGET}% cap ({RES_TARGET - v:.0f}% short).")
    chaos = val("ChaosResist")
    if chaos is not None:
        if chaos < CHAOS_RES_MIN:
            add("warn", f"Chaos resistance is negative ({chaos:.0f}%).")
        elif chaos < CHAOS_RES_ENDGAME:
            add("info", f"Chaos resistance {chaos:.0f}% is below the endgame target of {CHAOS_RES_ENDGAME}%.")
    for attr in ("Str", "Dex", "Int"):
        have, need = val(attr), val("Req" + attr)
        if have is not None and need is not None and have < need:
            add("warn", f"{attr} {have:.0f} is below the gear/gem requirement {need:.0f} ({need - have:.0f} short).")
    hit = val("HitChance")
    if hit is not None and 0 < hit < HIT_CHANCE_MIN:
        add("warn", f"Hit chance {hit:.0f}% is below {HIT_CHANCE_MIN}%.")
    spirit = val("SpiritUnreserved")
    if spirit is not None and spirit >= SPIRIT_FREE_FLAG:
        add("info", f"{spirit:.0f} Spirit is unreserved - room for another persistent buff or minion.")
    phys = val("PhysicalMaximumHitTaken")
    if phys is not None and 0 < phys < LOW_PHYS_MAX_HIT:
        add("warn", f"Physical max hit taken is only {phys:,.0f}.")
    chaos_hit = val("ChaosMaximumHitTaken")
    if chaos_hit is not None and 0 < chaos_hit < LOW_CHAOS_MAX_HIT:
        add("warn", f"Chaos max hit taken is only {chaos_hit:,.0f}.")
    return found


# --------------------------------------------------------------------------- rendering


def _delta(v: Any) -> str:
    return fmt_signed_pct(v)


def _mana(v: Any) -> str:
    try:
        n = float(v)
    except (TypeError, ValueError):
        return "-"
    return "0" if abs(n) < 0.5 else f"{n:+.0f}"


def _table(header: List[str], rows: List[List[str]], align: Optional[List[str]] = None) -> List[str]:
    if not rows:
        return []
    align = align or ["---"] * len(header)
    out = ["| " + " | ".join(header) + " |", "|" + "|".join(align) + "|"]
    out.extend("| " + " | ".join(r) + " |" for r in rows)
    out.append("")
    return out


def _dps_label(opt: Dict[str, Any]) -> str:
    return opt.get("rankedOn") or "CombinedDPS"


def render_optimizer_markdown(opt: Dict[str, Any], top: int = 10) -> str:
    """Render the optimizer result as the "Live Optimizer Results" Markdown section."""
    lines: List[str] = ["## Live Optimizer Results", ""]
    base = opt.get("baseline", {})
    goal = opt.get("goal", "balanced")
    engine = opt.get("engineVersion")
    per_use = " *(per use)*" if opt.get("showAverage") else ""
    lines.append(
        f"*Engine: PathOfBuilding-PoE2{' v' + engine if engine else ''} (headless LuaJIT, `GetMiscCalculator`). "
        f"Goal: **{goal}**. Ranked on **{_dps_label(opt)}**. Run time: {opt.get('totalSeconds', 0):.1f}s.*"
    )
    lines.append("")
    lines.append("| Baseline | Value |")
    lines.append("|---|---:|")
    lines.append(f"| TotalDPS (Sustained) | {fmt_num(base.get('totalDPS'))} |")
    lines.append(f"| CombinedDPS (Per Use / Combined) | {fmt_num(base.get('combinedDPS'))}{per_use} |")
    lines.append(f"| Total EHP | {fmt_num(base.get('ehp'))} |")
    lines.append(f"| Mana cost | {fmt_num(base.get('mana'))} |")
    lines.append("")
    if opt.get("showAverage"):
        lines.append(
            "*This skill sets PoB2's `showAverage`, so `CombinedDPS` is Average Damage per use. "
            "Rankings use sustained `TotalDPS` unless `--dps-stat` says otherwise.*"
        )
        lines.append("")
    integ = opt.get("integrity") or {}
    if integ and not integ.get("ok", True):
        lines.append(
            "> **Warning:** the calculator did not return to its baseline after the what-if passes "
            f"(DPS {fmt_num(integ.get('baselineDps'))} -> {fmt_num(integ.get('afterDps'))}). Treat results with care."
        )
        lines.append("")

    # Diagnostics
    lines.append("### Diagnostics")
    diag = opt.get("diagnostics") or []
    if diag:
        for d in diag:
            mark = "⚠" if d["severity"] == "warn" else "ℹ"
            lines.append(f"- {mark} {d['text']}")
    else:
        lines.append("- No bottlenecks flagged.")
    lines.append("")

    gems = opt.get("gems")
    if gems:
        lines.extend(_render_gems(gems, top))
    uniq = opt.get("uniques")
    if uniq:
        lines.extend(_render_uniques(uniq, top))
    aff = opt.get("affixes")
    if aff:
        lines.extend(_render_affixes(aff, top))
    pas = opt.get("passives")
    if pas:
        lines.extend(_render_passives(pas, top))
    lines.extend(_render_applied(opt))
    return "\n".join(lines).rstrip() + "\n"


def _render_gems(g: Dict[str, Any], top: int) -> List[str]:
    out = ["### Support Gem Optimizer"]
    if g.get("error"):
        return out + [f"*Pass failed: {g['error']}*", ""]
    if g.get("skipped"):
        return out + [f"*Skipped: {g['skipped']}.*", ""]
    out.append(
        f"*Socket group {g.get('group')} (**{g.get('activeSkill')}**), "
        f"{g.get('supportCount', 0)} support(s) now; {g.get('candidatesTested', 0)} compatible support gems tested"
        f"{' (time budget hit)' if g.get('truncated') else ''}.*"
    )
    out.append("")
    rem = g.get("removals") or []
    if rem:
        out.append("**Current supports - DPS lost if removed**")
        out.append("")
        out.extend(
            _table(
                ["Support", "DPS", "EHP", "Mana"],
                [[f"{r['name']}", _delta(r["dpsPct"]), _delta(r["ehpPct"]), _mana(r["manaDelta"])] for r in rem],
                ["---", "---:", "---:", "---:"],
            )
        )
    adds = (g.get("adds") or [])[:top]
    if adds:
        out.append("**Additions (extra support)**")
        out.append("")
        out.extend(
            _table(
                ["Gem", "DPS", "EHP", "Mana", "Score", "Note"],
                [
                    [
                        a["name"],
                        _delta(a["dpsPct"]),
                        _delta(a["ehpPct"]),
                        _mana(a["manaDelta"]),
                        _delta(a["score"]),
                        _gem_note(a),
                    ]
                    for a in adds
                ],
                ["---", "---:", "---:", "---:", "---:", "---"],
            )
        )
    swaps = (g.get("swaps") or [])[:top]
    if swaps:
        out.append("**1-for-1 swaps**")
        out.append("")
        out.extend(
            _table(
                ["Gem", "Replaces", "DPS", "EHP", "Mana", "Score", "Note"],
                [
                    [
                        s["name"],
                        s.get("replaces", "-"),
                        _delta(s["dpsPct"]),
                        _delta(s["ehpPct"]),
                        _mana(s["manaDelta"]),
                        _delta(s["score"]),
                        _gem_note(s),
                    ]
                    for s in swaps
                ],
                ["---", "---", "---:", "---:", "---:", "---:", "---"],
            )
        )
    if not adds and not swaps and not rem:
        out.append("*No compatible support gems found.*")
        out.append("")
    return out


def _gem_note(entry: Dict[str, Any]) -> str:
    notes = []
    if entry.get("requiresOpenSocket"):
        notes.append("needs open socket")
    if entry.get("lineage"):
        notes.append("lineage")
    return ", ".join(notes) or "-"


def _render_uniques(u: Dict[str, Any], top: int) -> List[str]:
    out = ["### Unique Gear Optimizer"]
    if u.get("error"):
        return out + [f"*Pass failed: {u['error']}*", ""]
    out.append(
        f"*{u.get('candidatesTested', 0)} slot-compatible uniques evaluated"
        f"{' (time budget hit)' if u.get('truncated') else ''}. "
        "Resistance warnings fire when an elemental resistance ends below 75% (or below its current value).*"
    )
    out.append("")

    def rows(items: List[Dict[str, Any]]) -> List[List[str]]:
        return [
            [
                c["slot"],
                c["name"],
                c.get("replaces") or "*(empty slot)*",
                _delta(c["dpsPct"]),
                _delta(c["ehpPct"]),
                _delta(c["score"]),
                f"⚠ {c['resDetail']}" if c.get("resDropWarning") else "-",
            ]
            for c in items[:top]
        ]

    header = ["Slot", "Unique", "Replaces", "DPS", "EHP", "Score", "Resistance"]
    align = ["---", "---", "---", "---:", "---:", "---:", "---"]
    for title, key in (("Best overall", "top"), ("Best for DPS", "topDps"), ("Best for EHP", "topEhp")):
        items = u.get(key) or []
        if items:
            out.append(f"**{title}**")
            out.append("")
            out.extend(_table(header, rows(items), align))
    return out


def _render_affixes(a: Dict[str, Any], top: int) -> List[str]:
    out = ["### Rare Affix Priority"]
    if a.get("error"):
        return out + [f"*Pass failed: {a['error']}*", ""]
    slots = a.get("slotsTested") or []
    if not slots:
        return out + ["*No equipped rare/magic armour or jewellery to probe.*", ""]
    out.append(
        f"*Each row adds ONE synthetic high-tier mod to a clone of an equipped item "
        f"({', '.join(slots)}) and reports the best slot for it.*"
    )
    out.append("")
    out.extend(
        _table(
            ["Affix", "Best slot", "DPS", "EHP", "Score"],
            [
                [
                    p["label"],
                    p["best"]["slot"],
                    _delta(p["dpsPct"]),
                    _delta(p["ehpPct"]),
                    _delta(p["score"]),
                ]
                for p in (a.get("probes") or [])[: max(top, 15)]
            ],
            ["---", "---", "---:", "---:", "---:"],
        )
    )
    if a.get("unparsed"):
        out.append("*Skipped (PoB2 could not parse the line): " + "; ".join(a["unparsed"]) + "*")
        out.append("")
    return out


def _render_passives(p: Dict[str, Any], top: int) -> List[str]:
    out = ["### Passive Notable Quick Wins"]
    if p.get("error"):
        return out + [f"*Pass failed: {p['error']}*", ""]
    out.append(
        f"*{p.get('candidatesTested', 0)} nodes evaluated. Additions include every node on the path and are scored per point spent.*"
    )
    out.append("")
    adds = (p.get("adds") or [])[:top]
    if adds:
        out.append("**Unallocated notables / keystones (within reach)**")
        out.append("")
        out.extend(
            _table(
                ["Node", "Type", "Points", "DPS", "EHP", "Score / point"],
                [
                    [
                        a["name"],
                        a["type"],
                        str(a["points"]),
                        _delta(a["dpsPct"]),
                        _delta(a["ehpPct"]),
                        _delta(a["scorePerPoint"]),
                    ]
                    for a in adds
                ],
                ["---", "---", "---:", "---:", "---:", "---:"],
            )
        )
    rem = (p.get("removals") or [])[:top]
    if rem:
        out.append("**Lowest-impact allocated notables (cheapest to respec)**")
        out.append("")
        out.extend(
            _table(
                ["Node", "Type", "Points freed", "DPS", "EHP"],
                [
                    [r["name"], r["type"], str(r["points"]), _delta(r["dpsPct"]), _delta(r["ehpPct"])]
                    for r in rem
                ],
                ["---", "---", "---:", "---:", "---:"],
            )
        )
    swaps = (p.get("swaps") or [])[:5]
    if swaps:
        out.append("**Best respec swaps (evaluated together)**")
        out.append("")
        out.extend(
            _table(
                ["Add", "Remove", "Points", "DPS", "EHP", "Score"],
                [
                    [
                        s["name"],
                        s["replaces"],
                        f"+{s['points']} / -{s['freedPoints']}",
                        _delta(s["dpsPct"]),
                        _delta(s["ehpPct"]),
                        _delta(s["score"]),
                    ]
                    for s in swaps
                ],
                ["---", "---", "---:", "---:", "---:", "---:"],
            )
        )
    if not adds and not rem:
        out.append("*No eligible notable nodes found.*")
        out.append("")
    return out


def _render_applied(opt: Dict[str, Any]) -> List[str]:
    applied = opt.get("applied")
    if not applied:
        return []
    out = ["### Applied Changes & Exported PoB2 Code"]
    rounds = applied.get("rounds") or []
    if not rounds:
        out.append("*No change improved the build under the chosen goal and safety rules.*")
        out.append("")
        return out
    out.extend(
        _table(
            ["#", "Type", "Change", "DPS", "EHP"],
            [
                [str(r["round"]), r["kind"], r["change"], _delta(r["dpsPct"]), _delta(r["ehpPct"])]
                for r in rounds
            ],
            ["---:", "---", "---", "---:", "---:"],
        )
    )
    before, after = applied.get("before", {}), applied.get("after", {})
    out.append(
        f"**Net result:** DPS {fmt_num(before.get('dps'))} → {fmt_num(after.get('dps'))} "
        f"({_delta(applied.get('dpsPct'))}), EHP {fmt_num(before.get('ehp'))} → {fmt_num(after.get('ehp'))} "
        f"({_delta(applied.get('ehpPct'))})."
    )
    out.append("")
    code = opt.get("exportedCode")
    if code:
        out.append("Importable PoB2 share code (paste into PoB2 → Import/Export Build → Import from code):")
        out.append("")
        out.append("```")
        out.append(code)
        out.append("```")
        out.append("")
    return out


def optimization_json(opt: Dict[str, Any]) -> str:
    """JSON text for machine consumption (drops the bulky raw baseline output)."""
    slim = {k: v for k, v in opt.items() if k != "baseOutput"}
    return json.dumps(slim, indent=2)
