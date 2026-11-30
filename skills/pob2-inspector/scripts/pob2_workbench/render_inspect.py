"""Markdown rendering for the live inspection (per-skill DPS, defences, gear, tree, config)."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from .formatting import fmt_num as _fmt_num
from .formatting import fmt_pct_mult as _fmt_pct_mult
from .formatting import pct_delta as _pct_delta


DEFENCE_ROWS: List[Tuple[str, str, str]] = [
    ("Total EHP", "TotalEHP", ""),
    ("Life", "Life", ""),
    ("Energy Shield", "EnergyShield", ""),
    ("Mana", "Mana", ""),
    ("Evasion", "Evasion", ""),
    ("Evade chance", "EvadeChance", "%"),
    ("Deflection rating", "DeflectionRating", ""),
    ("Armour", "Armour", ""),
    ("Physical damage reduction", "PhysicalDamageReduction", "%"),
    ("Block chance", "EffectiveBlockChance", "%"),
    ("Spell block chance", "EffectiveSpellBlockChance", "%"),
    ("Fire resistance", "FireResist", "%"),
    ("Cold resistance", "ColdResist", "%"),
    ("Lightning resistance", "LightningResist", "%"),
    ("Chaos resistance", "ChaosResist", "%"),
    ("Max hit: Physical", "PhysicalMaximumHitTaken", ""),
    ("Max hit: Fire", "FireMaximumHitTaken", ""),
    ("Max hit: Cold", "ColdMaximumHitTaken", ""),
    ("Max hit: Lightning", "LightningMaximumHitTaken", ""),
    ("Max hit: Chaos", "ChaosMaximumHitTaken", ""),
]


def _defence_table(st: Dict[str, Any], live_out: Dict[str, Any], engine_label: str) -> str:
    """Defence table: XML snapshot, live engine value and the delta when it exceeds 1%."""
    has_live = bool(live_out)
    rows: List[str] = []
    flagged = False
    if has_live:
        rows.append("| Metric | XML snapshot | Live engine | Delta |")
        rows.append("|---|---:|---:|---:|")
    else:
        rows.append("| Metric | Value |")
        rows.append("|---|---:|")
    for label, key, suffix in DEFENCE_ROWS:
        xml_val = st.get(key)
        if xml_val in (None, "") and not (has_live and live_out.get(key) is not None):
            continue
        xml_str = _fmt_num(xml_val) + (suffix if xml_val not in (None, "") else "")
        if not has_live:
            rows.append(f"| **{label}** | {xml_str} |")
            continue
        live_val = live_out.get(key)
        live_str = (_fmt_num(live_val) + suffix) if live_val is not None else "-"
        delta = _pct_delta(live_val, xml_val)
        if delta is not None and abs(delta) > 1.0:
            delta_str = f"**{delta:+.1f}%**"
            flagged = True
        else:
            delta_str = "match" if delta is not None else "-"
        rows.append(f"| **{label}** | {xml_str} | {live_str} | {delta_str} |")
    out = "\n".join(rows)
    if has_live and flagged:
        out += (
            f"\n\n*Deltas above 1% mean the build was exported from a different PoB2 release than the "
            f"local `{engine_label}` checkout; the live column reflects the current engine.*"
        )
    return out


def _format_dps_pair(entry: Dict[str, Any]) -> Tuple[str, str]:
    """Format TotalDPS (Sustained) and CombinedDPS (Per Use / Combined) with minion & showAverage handling."""
    tot_dps = entry.get("totalDPS", 0)
    comb_dps = entry.get("combinedDPS", 0)
    if tot_dps == 0 and comb_dps == 0 and (
        entry.get("minionTotalDPS", 0) > 0 or entry.get("minionCombinedDPS", 0) > 0
    ):
        tot_str = f"{_fmt_num(entry['minionTotalDPS'])} (Minion)"
        comb_str = f"{_fmt_num(entry['minionCombinedDPS'])} (Minion)"
    else:
        tot_str = _fmt_num(tot_dps)
        comb_str = _fmt_num(comb_dps)
        if entry.get("showAverage") and comb_dps > 0:
            comb_str += " *(per use)*"
    return tot_str, comb_str


def render_inspect_markdown(data: Dict[str, Any], show_groups: bool = True) -> str:
    """Render full PoB2 build inspection as structured Markdown."""
    lines: List[str] = []
    ch = data.get("character", {})
    st = data.get("stats", {})
    live = data.get("live")
    live_out = (live or {}).get("mainOutput", {})
    engine_ver = (live or {}).get("engineVersion", "")
    engine_label = f"PathOfBuilding-PoE2 v{engine_ver}" if engine_ver else "PathOfBuilding-PoE2 dev"

    for w in data.get("warnings", []):
        lines.append(f"> **Warning:** {w}")
        lines.append("")

    asc = ch.get("ascendancy") if ch.get("ascendancy") not in ("", "None", None) else ""
    title = f"Level {ch.get('level', '?')} {asc or ch.get('class', 'Unknown')}"
    if asc and ch.get("class"):
        title += f" ({ch['class']})"
    lines.append(f"# {title}")
    lines.append("")

    # 1. Character Overview (XML snapshot first; live engine values fill any gaps)
    ov = {k: v for k, v in live_out.items()}
    ov.update({k: v for k, v in st.items() if v not in ("", None)})
    lines.append("## Character Overview")
    lines.append(
        f"- **Attributes:** Str {_fmt_num(ov.get('Str'))} (Req {_fmt_num(ov.get('ReqStr'))}) | "
        f"Dex {_fmt_num(ov.get('Dex'))} (Req {_fmt_num(ov.get('ReqDex'))}) | "
        f"Int {_fmt_num(ov.get('Int'))} (Req {_fmt_num(ov.get('ReqInt'))})"
    )
    lines.append(
        f"- **Spirit:** {_fmt_num(ov.get('Spirit'))} total ({_fmt_num(ov.get('SpiritUnreserved'))} unreserved, "
        f"{_fmt_num(ov.get('SpiritUnreservedPercent'))}% free)"
    )
    lines.append(
        f"- **Movement Speed:** {_fmt_pct_mult(ov.get('EffectiveMovementSpeedMod'))} "
        f"(While Using Skill: {_fmt_pct_mult(ov.get('MovementSpeedWhileUsingSkill'))})"
    )
    lines.append(
        f"- **Charges:** Power {_fmt_num(ov.get('PowerCharges'))}/{_fmt_num(ov.get('PowerChargesMax'))} | "
        f"Frenzy {_fmt_num(ov.get('FrenzyCharges'))}/{_fmt_num(ov.get('FrenzyChargesMax'))} | "
        f"Endurance {_fmt_num(ov.get('EnduranceCharges'))}/{_fmt_num(ov.get('EnduranceChargesMax'))}"
    )
    if ov.get("Rage") and float(ov.get("Rage") or 0) > 0:
        lines.append(f"- **Rage:** {_fmt_num(ov.get('Rage'))} (Regen: {_fmt_num(ov.get('RageRegenRecovery'))}/s)")
    buffs = data.get("buffs", {})
    if buffs.get("buffs"):
        lines.append(f"- **Active Buffs:** {buffs['buffs']}")
    if buffs.get("curses"):
        lines.append(f"- **Active Curses:** {buffs['curses']}")
    if buffs.get("combat"):
        lines.append(f"- **Combat State:** {buffs['combat']}")
    lines.append("")

    # 2. Per-Skill & Sub-Skill Table (--groups)
    lines.append("## Per-Skill DPS Table (--groups)")
    if live and live.get("groups"):
        xml_main_total = float(st.get("TotalDPS") or 0)
        xml_main_comb = float(st.get("CombinedDPS") or 0)
        live_main_total = float(live_out.get("TotalDPS") or 0)
        live_main_comb = float(live_out.get("CombinedDPS") or 0)
        dps_delta = _pct_delta(live_main_total, xml_main_total)
        if dps_delta is not None and abs(dps_delta) > 1.0:
            lines.append(
                f"*Live engine (`{engine_label}`) vs saved XML snapshot for main skill: "
                f"Sustained {_fmt_num(live_main_total)} vs {_fmt_num(xml_main_total)} ({dps_delta:+.1f}%) | "
                f"Per Use / Combined {_fmt_num(live_main_comb)} vs {_fmt_num(xml_main_comb)}.*"
            )
            lines.append("")

        has_show_avg = False
        lines.append(
            "| Grp | Skill | Tags | TotalDPS (Sustained) | CombinedDPS (Per Use / Combined) | DoT DPS | Avg Hit | Speed | Crit % / Multi | Mana | Cooldown | Supports |"
        )
        lines.append("|---:|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|")
        for g in live["groups"]:
            tags = []
            if g.get("isMain"):
                tags.append("MAIN")
            if g.get("includeInFullDPS"):
                tags.append("FullDPS")
            if not g.get("enabled"):
                tags.append("Off")
            if g.get("slot"):
                tags.append(g["slot"])
            elif g.get("source"):
                tags.append(g["source"])
            tag_str = ", ".join(tags) if tags else "-"

            if g.get("showAverage"):
                has_show_avg = True
            tot_str, comb_str = _format_dps_pair(g)

            crit_str = (
                f"{_fmt_num(g.get('critChance'), 1)}% / {_fmt_pct_mult(g.get('critMultiplier'), 0)}"
                if g.get("critChance", 0) > 0
                else "-"
            )
            cd_str = f"{_fmt_num(g.get('cooldown'), 2)}s" if g.get("cooldown", 0) > 0 else "-"
            sup_names = []
            for gm in g.get("gems", []):
                if gm.get("isSupport"):
                    dis = " (off)" if not gm.get("enabled") else ""
                    sup_names.append(f"{gm['name']}{dis}")
            sup_str = ", ".join(sup_names) if sup_names else "-"

            lines.append(
                f"| {g['group']} | **{g['activeSkill']}** | {tag_str} | {tot_str} | {comb_str} | "
                f"{_fmt_num(g.get('totalDotDPS'))} | {_fmt_num(g.get('averageDamage'))} | "
                f"{_fmt_num(g.get('speed'), 2)}/s | {crit_str} | {_fmt_num(g.get('manaCost'))} | "
                f"{cd_str} | {sup_str} |"
            )

            # Render damaging secondary sub-skills from displaySkillList
            for sub in g.get("subSkills", []):
                has_dmg = any(
                    sub.get(k, 0) > 0
                    for k in ("totalDPS", "combinedDPS", "totalDotDPS", "averageDamage", "minionTotalDPS", "minionCombinedDPS")
                )
                if not has_dmg:
                    continue
                if sub.get("showAverage"):
                    has_show_avg = True
                s_tot, s_comb = _format_dps_pair(sub)
                s_crit = (
                    f"{_fmt_num(sub.get('critChance'), 1)}% / {_fmt_pct_mult(sub.get('critMultiplier'), 0)}"
                    if sub.get("critChance", 0) > 0
                    else "-"
                )
                s_cd = f"{_fmt_num(sub.get('cooldown'), 2)}s" if sub.get("cooldown", 0) > 0 else "-"
                lines.append(
                    f"| {g['group']}.{sub.get('activeIdx', '?')} | ↳ **{g['activeSkill']} → {sub['name']}** | Sub-skill | {s_tot} | {s_comb} | "
                    f"{_fmt_num(sub.get('totalDotDPS'))} | {_fmt_num(sub.get('averageDamage'))} | "
                    f"{_fmt_num(sub.get('speed'), 2)}/s | {s_crit} | {_fmt_num(sub.get('manaCost'))} | "
                    f"{s_cd} | *(same as Grp {g['group']})* |"
                )
        if has_show_avg:
            lines.append("")
            lines.append(
                "*Note: Skills marked `*(per use)*` have PoB2's `showAverage` flag set, so `CombinedDPS` intentionally displays Average Damage per use rather than sustained DPS.*"
            )
        lines.append("")
    else:
        lines.append(
            "*XML-only mode: PoB2 XML stores pre-computed `TotalDPS` and `CombinedDPS` only for the active main socket group (`mainSocketGroup`). Run with `--groups` (without `--no-calc`) to evaluate every group and sub-skill live.*"
        )
        lines.append("")
        lines.append("| Grp | Skill | Tags | TotalDPS (Sustained) | CombinedDPS (Per Use / Combined) | Supports |")
        lines.append("|---:|---|---|---:|---:|---|")
        for sk in data.get("skills", []):
            if not sk["gems"]:
                continue
            tags = []
            if sk["is_main"]:
                tags.append("MAIN")
            if sk["include_in_full_dps"]:
                tags.append("FullDPS")
            if not sk["enabled"]:
                tags.append("Off")
            if sk["slot"]:
                tags.append(sk["slot"])
            tot_s = _fmt_num(st.get("TotalDPS")) if sk["is_main"] else "-"
            comb_s = _fmt_num(st.get("CombinedDPS")) if sk["is_main"] else "-"
            sups = [g["name"] for g in sk["gems"] if g["is_support"]]
            lines.append(
                f"| {sk['group']} | **{sk['active_skill']}** | {', '.join(tags) or '-'} | {tot_s} | {comb_s} | {', '.join(sups) or '-'} |"
            )
        lines.append("")

    # Full DPS Breakdown from XML if present
    if data.get("full_dps_skills"):
        lines.append("### Full DPS Breakdown (XML)")
        lines.append("| Skill | Source | DPS |")
        lines.append("|---|---|---:|")
        for fds in data["full_dps_skills"]:
            lines.append(f"| {fds['skill']} | {fds['source'] or '-'} | {_fmt_num(fds['dps'])} |")
        lines.append("")

    # 3. Defences & Survivability (XML snapshot vs live engine, deltas > 1% surfaced)
    lines.append("## Defences & Survivability")
    lines.append(_defence_table(st, live_out, engine_label))
    lines.append("")

    # 4. Equipment Grouped
    lines.append("## Equipment (Grouped)")
    for group_name, items in data.get("equipment_grouped", {}).items():
        lines.append(f"### {group_name}")
        for it in items:
            active_tag = ""
            if it.get("active") is True:
                active_tag = " [Active]"
            elif it.get("active") is False:
                active_tag = " [Inactive]"
            title_str = f"**{it['display_slot']}{active_tag}:** {it['name']}"
            if it["base"] and it["base"] != it["name"]:
                title_str += f" ({it['base']})"
            title_str += f" - *{it['rarity']}*"
            meta = []
            if it["item_level"]:
                meta.append(f"iLvl {it['item_level']}")
            if it["quality"]:
                meta.append(f"Q{it['quality']}")
            if it["sockets"]:
                meta.append(f"Sockets: {it['sockets']}")
            if it["corrupted"]:
                meta.append("Corrupted")
            if meta:
                title_str += f" ({', '.join(meta)})"
            lines.append(f"- {title_str}")
            if it["defences"]:
                lines.append(f"  - *Base Stats:* {' | '.join(it['defences'])}")
            if it["runes"]:
                lines.append(f"  - *Runes:* {', '.join(it['runes'])}")
            if it["implicits"]:
                lines.append(f"  - *Implicits:* {' ; '.join(it['implicits'])}")
            if it["mods"]:
                lines.append(f"  - *Mods:* {' ; '.join(it['mods'])}")
        lines.append("")

    # 5. Passive Tree & Keystones
    tr = data.get("tree", {})
    live_tr = (live or {}).get("tree", {})
    if tr or live_tr:
        lines.append("## Passive Tree")
        lines.append(
            f"- **Tree Version:** {tr.get('tree_version') or live_tr.get('treeVersion', '-')} | "
            f"**Allocated Nodes:** {tr.get('allocated_node_count', live_tr.get('totalNodes', '-'))} "
            f"(Ascendancy: {live_tr.get('ascendancyNodes', '-')}, Jewel Sockets: {tr.get('socketed_jewels', live_tr.get('jewelSockets', '-'))}, Overrides: {tr.get('overrides', 0)})"
        )
        if live_tr.get("keystones"):
            lines.append(f"- **Keystones:** {', '.join(live_tr['keystones'])}")
        if live_tr.get("notables"):
            lines.append(f"- **Notables ({len(live_tr['notables'])}):** {', '.join(live_tr['notables'])}")
        lines.append("")

    # 6. Configuration & Quest Rewards
    cfg = data.get("config", {})
    if any(cfg.values()):
        lines.append("## Configuration & Campaign Quest Rewards")
        if cfg.get("combat_conditions"):
            conds = [f"{c['name']}={c['value']}" for c in cfg["combat_conditions"]]
            lines.append(f"- **Combat & Charge Toggles:** {', '.join(conds)}")
        if cfg.get("multipliers"):
            mults = [f"{m['name']}={m['value']}" for m in cfg["multipliers"]]
            lines.append(f"- **Multipliers:** {', '.join(mults)}")
        if cfg.get("other"):
            oth = [f"{o['name']}={o['value']}" for o in cfg["other"]]
            lines.append(f"- **Other Settings:** {', '.join(oth)}")
        if cfg.get("quest_rewards"):
            lines.append("- **Campaign Quest Rewards:**")
            for q in cfg["quest_rewards"]:
                lines.append(f"  - {q['quest']}: {q['reward']}")
        lines.append("")

    # 7. Notes
    if data.get("notes"):
        lines.append("## Build Notes")
        lines.append(data["notes"])
        lines.append("")

    return "\n".join(lines)
