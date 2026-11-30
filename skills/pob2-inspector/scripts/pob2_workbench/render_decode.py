"""Markdown rendering for the plain XML decode (no live engine needed)."""

from __future__ import annotations

from typing import Any, Dict, List

from .formatting import fmt_num as _fmt_num
from .formatting import fmt_pct_mult as _fmt_pct_mult


def render_decode_markdown(data: Dict[str, Any]) -> str:
    """Render full decoded PoB2 build as structured Markdown."""
    lines: List[str] = []
    ch = data.get("character", {})
    st = data.get("stats", {})

    for w in data.get("warnings", []):
        lines.append(f"> **Warning:** {w}")
        lines.append("")

    _asc = ch.get('ascendancy') if ch.get('ascendancy') not in ('', 'None', None) else ''
    title = f"Level {ch.get('level', '?')} {_asc or ch.get('class', 'Unknown')}"
    if _asc and ch.get("class"):
        title += f" ({ch['class']})"
    lines.append(f"# {title}")
    lines.append("")

    # Character Stats
    lines.append("## Character Stats")
    lines.append(
        f"- **Attributes:** Str {_fmt_num(st.get('Str'))} (Req {_fmt_num(st.get('ReqStr'))}) | "
        f"Dex {_fmt_num(st.get('Dex'))} (Req {_fmt_num(st.get('ReqDex'))}) | "
        f"Int {_fmt_num(st.get('Int'))} (Req {_fmt_num(st.get('ReqInt'))})"
    )
    lines.append(
        f"- **Spirit:** {_fmt_num(st.get('Spirit'))} total ({_fmt_num(st.get('SpiritUnreserved'))} unreserved)"
    )
    lines.append(
        f"- **Movement Speed:** {_fmt_pct_mult(st.get('EffectiveMovementSpeedMod'))} "
        f"(While Using Skill: {_fmt_pct_mult(st.get('MovementSpeedWhileUsingSkill'))})"
    )
    lines.append(
        f"- **Charges:** Power {_fmt_num(st.get('PowerCharges'))}/{_fmt_num(st.get('PowerChargesMax'))} | "
        f"Frenzy {_fmt_num(st.get('FrenzyCharges'))}/{_fmt_num(st.get('FrenzyChargesMax'))} | "
        f"Endurance {_fmt_num(st.get('EnduranceCharges'))}/{_fmt_num(st.get('EnduranceChargesMax'))}"
    )
    if st.get("Rage"):
        lines.append(f"- **Rage:** {_fmt_num(st.get('Rage'))} (Regen: {_fmt_num(st.get('RageRegenRecovery'))}/s)")
    buffs = data.get("buffs", {})
    if buffs.get("buffs"):
        lines.append(f"- **Active Buffs:** {buffs['buffs']}")
    if buffs.get("curses"):
        lines.append(f"- **Active Curses:** {buffs['curses']}")
    if buffs.get("combat"):
        lines.append(f"- **Combat State:** {buffs['combat']}")
    lines.append("")

    # Damage
    lines.append("## Damage & Offense")
    lines.append(f"- **Full DPS:** {_fmt_num(st.get('FullDPS'))} (DoT: {_fmt_num(st.get('FullDotDPS'))})")
    lines.append(
        f"- **Main Skill Combined DPS:** {_fmt_num(st.get('CombinedDPS'))} "
        f"(Hit DPS: {_fmt_num(st.get('TotalDPS'))}, Ignite DPS: {_fmt_num(st.get('IgniteDPS'))})"
    )
    lines.append(
        f"- **Average Hit:** {_fmt_num(st.get('AverageDamage'))} | "
        f"**Attack/Cast Speed:** {_fmt_num(st.get('Speed'), 2)}/s"
    )
    lines.append(
        f"- **Crit:** {_fmt_num(st.get('CritChance'), 2)}% chance | "
        f"{_fmt_pct_mult(st.get('CritMultiplier'), 0)} multiplier"
    )
    lines.append(
        f"- **Accuracy / Hit Chance:** {_fmt_num(st.get('HitChance'))}% "
        f"(Main Hand Accuracy: {_fmt_num(st.get('MainHandAccuracy'))})"
    )
    lines.append(
        f"- **Mana Cost:** {_fmt_num(st.get('ManaCost'))} per use ({_fmt_num(st.get('ManaPerSecondCost'))}/s) | "
        f"**AoE Radius:** {_fmt_num(st.get('AreaOfEffectRadiusMetres'))}m"
    )
    if data.get("full_dps_skills"):
        lines.append("")
        lines.append("### Full DPS Breakdown")
        lines.append("| Skill | Source | DPS |")
        lines.append("|---|---|---|")
        for fds in data["full_dps_skills"]:
            lines.append(f"| {fds['skill']} | {fds['source'] or '-'} | {_fmt_num(fds['dps'])} |")
    lines.append("")

    # Defences
    lines.append("## Defences & Survivability")
    lines.append(f"- **Total EHP:** {_fmt_num(st.get('TotalEHP'))}")
    lines.append(
        f"- **Life:** {_fmt_num(st.get('Life'))} ({_fmt_num(st.get('LifeUnreserved'))} unreserved) | "
        f"Regen: {_fmt_num(st.get('LifeRegenRecovery'))}/s | Leech: {_fmt_num(st.get('LifeLeechGainRate'))}/s"
    )
    lines.append(
        f"- **Energy Shield:** {_fmt_num(st.get('EnergyShield'))} | "
        f"Regen: {_fmt_num(st.get('EnergyShieldRegenRecovery'))}/s | Leech: {_fmt_num(st.get('EnergyShieldLeechGainRate'))}/s"
    )
    lines.append(
        f"- **Mana:** {_fmt_num(st.get('Mana'))} ({_fmt_num(st.get('ManaUnreserved'))} unreserved) | "
        f"Regen: {_fmt_num(st.get('ManaRegenRecovery'))}/s"
    )
    lines.append(
        f"- **Evasion:** {_fmt_num(st.get('Evasion'))} ({_fmt_num(st.get('EvadeChance'))}% evade) | "
        f"**Deflection:** {_fmt_num(st.get('DeflectionRating'))} ({_fmt_num(st.get('DeflectChance'))}%)"
    )
    lines.append(
        f"- **Armour:** {_fmt_num(st.get('Armour'))} ({_fmt_num(st.get('PhysicalDamageReduction'))}% Phys DR) | "
        f"**Block:** {_fmt_num(st.get('EffectiveBlockChance'))}%"
    )
    lines.append(
        f"- **Resistances:** Fire {_fmt_num(st.get('FireResist'))}% (+{_fmt_num(st.get('FireResistOverCap'))}%) | "
        f"Cold {_fmt_num(st.get('ColdResist'))}% (+{_fmt_num(st.get('ColdResistOverCap'))}%) | "
        f"Lightning {_fmt_num(st.get('LightningResist'))}% (+{_fmt_num(st.get('LightningResistOverCap'))}%) | "
        f"Chaos {_fmt_num(st.get('ChaosResist'))}%"
    )
    lines.append(
        f"- **Max Hit Taken:** Phys {_fmt_num(st.get('PhysicalMaximumHitTaken'))} | "
        f"Fire {_fmt_num(st.get('FireMaximumHitTaken'))} | "
        f"Cold {_fmt_num(st.get('ColdMaximumHitTaken'))} | "
        f"Lightning {_fmt_num(st.get('LightningMaximumHitTaken'))} | "
        f"Chaos {_fmt_num(st.get('ChaosMaximumHitTaken'))}"
    )
    lines.append("")

    # Skills
    lines.append("## Skills & Gem Links")
    for sk in data.get("skills", []):
        if not sk["gems"]:
            continue
        tags = []
        if sk["is_main"]:
            tags.append("MAIN")
        if sk["include_in_full_dps"]:
            tags.append("FullDPS")
        if not sk["enabled"]:
            tags.append("Disabled")
        if sk["slot"]:
            tags.append(sk["slot"])
        elif sk["source"]:
            tags.append(sk["source"])
        tag_str = f" [{', '.join(tags)}]" if tags else ""
        gem_parts = []
        for g in sk["gems"]:
            q_str = f" {g['quality']}q" if g["quality"] not in ("0", "", "nil") else ""
            dis_str = " (off)" if not g["enabled"] else ""
            gem_parts.append(f"{g['name']} (Lv {g['level']}{q_str}){dis_str}")
        lines.append(f"- **Group {sk['group']}{tag_str}:** " + " -> ".join(gem_parts))
    lines.append("")

    # Items
    lines.append("## Items")
    for it in data.get("items", []):
        slot_str = f" [{', '.join(it['slots'])}]" if it.get("slots") else ""
        header = f"### #{it['id']}{slot_str}: {it['name']}"
        if it["base"] and it["base"] != it["name"]:
            header += f" ({it['base']})"
        header += f" - {it['rarity']}"
        lines.append(header)
        meta = []
        if it["item_level"]:
            meta.append(f"iLvl {it['item_level']}")
        if it["level_req"]:
            meta.append(f"Req Lv {it['level_req']}")
        if it["quality"]:
            meta.append(f"Q{it['quality']}")
        if it["corrupted"]:
            meta.append("Corrupted")
        if meta:
            lines.append("*" + " | ".join(meta) + "*")
        if it.get("defences"):
            lines.append("- *Base:* " + " | ".join(it["defences"]))
        if it.get("sockets"):
            lines.append(f"- *Sockets:* {it['sockets']}")
        if it.get("runes"):
            lines.append("- *Runes:* " + ", ".join(it["runes"]))
        for mod in it.get("implicits", []):
            lines.append(f"- {mod} *(implicit)*")
        for mod in it["mods"]:
            lines.append(f"- {mod}")
        lines.append("")

    if data.get("notes"):
        lines.append("## Notes")
        lines.append(data["notes"])
        lines.append("")

    return "\n".join(lines)
