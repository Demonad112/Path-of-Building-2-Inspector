"""PoB2 XML parsing: tolerant section recovery, item text parsing and build data extraction.

Pasted PoB2 codes are sometimes truncated. When the XML no longer parses as a
whole, ``parse_xml_tolerant`` recovers every complete top-level section
(``Build``, ``Skills``, ``Items``, ``Tree``, ``Config``, ``Notes``, ``Calcs``) and, for
``Items`` / ``Skills``, every complete child element.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

# Equipment grouping order (modeled after pob-redux and pob2-mcp).
# Equipment grouping order modeled after pob-redux and pob2-mcp
EQUIPMENT_GROUPS: List[Tuple[str, List[str]]] = [
    ("Weapons & Offhand", ["Weapon 1", "Weapon 2"]),
    ("Weapon Swap", ["Weapon 1 Swap", "Weapon 2 Swap"]),
    ("Armour", ["Helmet", "Body Armour", "Gloves", "Boots"]),
    ("Jewellery & Belt", ["Amulet", "Ring 1", "Ring 2", "Ring 3", "Belt"]),
    ("Flasks", ["Flask 1", "Flask 2", "Flask 3", "Flask 4", "Flask 5"]),
    ("Charms", ["Charm 1", "Charm 2", "Charm 3"]),
]


def parse_xml_tolerant(xml_text: str) -> Tuple[ET.Element, Optional[str]]:
    """Parse XML, falling back to section-level recovery if truncated."""
    try:
        return ET.fromstring(xml_text), None
    except ET.ParseError as exc:
        root = ET.Element("PathOfBuilding2")
        for tag in ("Build", "Config", "Notes", "Skills", "Items", "Tree", "Calcs"):
            m = re.search(rf"(<{tag}\b[^>]*/>|<{tag}\b.*?</{tag}>)", xml_text, re.S)
            if m:
                try:
                    root.append(ET.fromstring(m.group(1)))
                    continue
                except ET.ParseError:
                    pass
            if tag == "Items":
                m_open = re.search(r"<Items\b([^>]*)>(.*)", xml_text, re.S)
                if m_open:
                    items_el = ET.Element("Items")
                    for attr_m in re.finditer(r'(\w+)="([^"]*)"', m_open.group(1)):
                        items_el.set(attr_m.group(1), attr_m.group(2))
                    for item_m in re.finditer(r"(<Item\b.*?</Item>)", m_open.group(2), re.S):
                        try:
                            items_el.append(ET.fromstring(item_m.group(1)))
                        except ET.ParseError:
                            pass
                    root.append(items_el)
            elif tag == "Tree":
                m_spec = re.search(r"<Tree\b([^>]*)>.*?<Spec\b([^>]*?)/?>", xml_text, re.S)
                if m_spec:
                    tree_el = ET.Element("Tree")
                    for attr_m in re.finditer(r'(\w+)="([^"]*)"', m_spec.group(1)):
                        tree_el.set(attr_m.group(1), attr_m.group(2))
                    spec_el = ET.SubElement(tree_el, "Spec")
                    for attr_m in re.finditer(r'(\w+)="([^"]*)"', m_spec.group(2)):
                        spec_el.set(attr_m.group(1), attr_m.group(2))
                    root.append(tree_el)
            elif tag == "Skills":
                m_open = re.search(r"<Skills\b([^>]*)>(.*)", xml_text, re.S)
                if m_open:
                    skills_el = ET.Element("Skills")
                    for attr_m in re.finditer(r'(\w+)="([^"]*)"', m_open.group(1)):
                        skills_el.set(attr_m.group(1), attr_m.group(2))
                    ss_el = ET.SubElement(skills_el, "SkillSet", {"id": "1"})
                    for sk_m in re.finditer(r"(<Skill\b.*?</Skill>)", m_open.group(2), re.S):
                        try:
                            ss_el.append(ET.fromstring(sk_m.group(1)))
                        except ET.ParseError:
                            pass
                    root.append(skills_el)
        return root, f"XML was truncated/malformed ({exc}); decoded all recoverable sections."


def parse_item_text(raw_text: str) -> Dict[str, Any]:
    """Parse raw PoB2 item text block into structured fields."""
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    info: Dict[str, Any] = {
        "rarity": "",
        "name": "",
        "base": "",
        "item_level": "",
        "level_req": "",
        "quality": "",
        "sockets": "",
        "radius": "",
        "corrupted": False,
        "defences": [],
        "runes": [],
        "implicits": [],
        "mods": [],
    }
    if not lines:
        return info

    idx = 0
    if lines[idx].startswith("Rarity:"):
        info["rarity"] = lines[idx].split(":", 1)[1].strip()
        idx += 1

    meta_prefixes = (
        "Unique ID:",
        "Item Level:",
        "LevelReq:",
        "Quality:",
        "Sockets:",
        "Radius:",
        "Limited to:",
        "Implicits:",
        "Armour:",
        "Evasion:",
        "Energy Shield:",
        "Spirit:",
        "Crafted:",
        "Prefix:",
        "Suffix:",
        "Variant:",
        "Selected Variant:",
        "League:",
        "Talisman Tier:",
        "Rune:",
        "Charm:",
        "Physical Damage:",
        "Elemental Damage:",
        "Critical Hit Chance:",
        "Attacks per Second:",
    )
    header_lines: List[str] = []
    while idx < len(lines) and not lines[idx].startswith(meta_prefixes):
        header_lines.append(lines[idx])
        idx += 1

    if len(header_lines) >= 2:
        info["name"] = header_lines[0]
        info["base"] = header_lines[1]
    elif len(header_lines) == 1:
        info["name"] = header_lines[0]
        info["base"] = header_lines[0]

    skip_prefixes = ("Unique ID:", "Variant:", "Selected Variant:", "Prefix:", "Suffix:", "Crafted:")
    implicit_remaining = 0
    for ln in lines[idx:]:
        if ln.startswith(skip_prefixes):
            continue
        if ln.startswith("Item Level:"):
            info["item_level"] = ln.split(":", 1)[1].strip()
        elif ln.startswith("LevelReq:"):
            info["level_req"] = ln.split(":", 1)[1].strip()
        elif ln.startswith("Quality:"):
            info["quality"] = ln.split(":", 1)[1].strip()
        elif ln.startswith("Sockets:"):
            info["sockets"] = ln.split(":", 1)[1].strip()
        elif ln.startswith("Radius:"):
            info["radius"] = ln.split(":", 1)[1].strip()
        elif ln.startswith("Rune:"):
            info["runes"].append(ln.split(":", 1)[1].strip())
        elif ln.startswith(("Armour:", "Evasion:", "Energy Shield:", "Spirit:", "Physical Damage:", "Elemental Damage:", "Critical Hit Chance:", "Attacks per Second:")):
            info["defences"].append(ln)
        elif ln == "Corrupted":
            info["corrupted"] = True
        elif ln.startswith("Implicits:"):
            try:
                implicit_remaining = int(ln.split(":", 1)[1].strip())
            except ValueError:
                implicit_remaining = 0
        else:
            clean_mod = re.sub(r"\{[^}]*\}", "", ln).strip()
            if not clean_mod:
                continue
            if implicit_remaining > 0:
                info["implicits"].append(clean_mod)
                implicit_remaining -= 1
            else:
                info["mods"].append(clean_mod)

    return info


def extract_xml_data(xml_text: str) -> Dict[str, Any]:
    """Extract all available structured sections from PoB2 XML."""
    root, xml_warning = parse_xml_tolerant(xml_text)

    data: Dict[str, Any] = {
        "warnings": [xml_warning] if xml_warning else [],
        "character": {},
        "stats": {},
        "full_dps_skills": [],
        "buffs": {},
        "skills": [],
        "skill_sets": [],
        "equipment_grouped": {},
        "items": [],
        "tree": {},
        "config": {
            "combat_conditions": [],
            "multipliers": [],
            "quest_rewards": [],
            "other": [],
        },
        "notes": "",
    }

    build_el = root.find("Build")
    if build_el is not None:
        data["character"] = {
            "class": build_el.attrib.get("className", ""),
            "ascendancy": build_el.attrib.get("ascendClassName", ""),
            "level": build_el.attrib.get("level", ""),
            "target_version": build_el.attrib.get("targetVersion", ""),
            "main_socket_group": build_el.attrib.get("mainSocketGroup", ""),
        }
        for ps in build_el.findall("PlayerStat"):
            sname = ps.attrib.get("stat", "")
            sval = ps.attrib.get("value", "")
            if sname:
                data["stats"][sname] = sval

        for fd in build_el.findall("FullDPSSkill"):
            data["full_dps_skills"].append(
                {
                    "skill": fd.attrib.get("stat", ""),
                    "source": fd.attrib.get("source", ""),
                    "part": fd.attrib.get("skillPart", ""),
                    "dps": fd.attrib.get("value", ""),
                }
            )

        buffs_el = build_el.find("Buffs")
        if buffs_el is not None:
            data["buffs"] = {
                "curses": buffs_el.attrib.get("curseList", ""),
                "buffs": buffs_el.attrib.get("buffList", ""),
                "combat": buffs_el.attrib.get("combatList", ""),
            }

    # Skills
    skills_el = root.find("Skills")
    if skills_el is not None:
        active_ss = skills_el.attrib.get("activeSkillSet", "1")
        skill_sets = skills_el.findall("SkillSet")
        for ss in skill_sets:
            data["skill_sets"].append(
                {
                    "id": ss.attrib.get("id", ""),
                    "title": ss.attrib.get("title", "") or f"Set {ss.attrib.get('id', '?')}",
                    "active": ss.attrib.get("id", "") == active_ss,
                    "group_count": len(ss.findall("Skill")),
                }
            )
        target_sets = [ss for ss in skill_sets if ss.attrib.get("id") == active_ss] or skill_sets
        if not target_sets:
            target_sets = [skills_el]

        main_group_idx = int(data["character"].get("main_socket_group") or 0)
        for ss in target_sets[:1]:
            for idx, sk in enumerate(ss.findall("Skill"), start=1):
                gems = []
                for g in sk.findall("Gem"):
                    gems.append(
                        {
                            "name": g.attrib.get("nameSpec") or g.attrib.get("skillId", ""),
                            "level": g.attrib.get("level", ""),
                            "quality": g.attrib.get("quality", "0"),
                            "enabled": g.attrib.get("enabled", "true") == "true",
                            "is_support": "Support" in (g.attrib.get("gemId", "") + g.attrib.get("skillId", "")),
                        }
                    )
                active_gems = [g for g in gems if not g["is_support"]]
                main_act_raw = sk.attrib.get("mainActiveSkill", "1")
                try:
                    main_act_i = int(main_act_raw) - 1
                except ValueError:
                    main_act_i = 0
                if active_gems and 0 <= main_act_i < len(active_gems):
                    active_name = active_gems[main_act_i]["name"]
                elif active_gems:
                    active_name = active_gems[0]["name"]
                elif gems:
                    active_name = gems[0]["name"]
                else:
                    active_name = sk.attrib.get("label") or "(empty)"

                data["skills"].append(
                    {
                        "group": idx,
                        "active_skill": active_name,
                        "is_main": idx == main_group_idx,
                        "enabled": sk.attrib.get("enabled", "true") == "true",
                        "include_in_full_dps": sk.attrib.get("includeInFullDPS", "false") == "true",
                        "slot": sk.attrib.get("slot", ""),
                        "label": sk.attrib.get("label", ""),
                        "source": sk.attrib.get("source", ""),
                        "gems": gems,
                    }
                )

    # Tree & Jewel Sockets
    jewel_sockets_by_item_id: Dict[str, List[str]] = {}
    tree_el = root.find("Tree")
    if tree_el is not None:
        active_spec = tree_el.attrib.get("activeSpec", "1")
        specs = tree_el.findall("Spec")
        target_specs = [sp for sp in specs if sp.attrib.get("id", "1") == active_spec] or specs
        if target_specs:
            sp = target_specs[0]
            nodes_raw = sp.attrib.get("nodes", "")
            nodes_list = [n for n in nodes_raw.split(",") if n.strip()]
            overrides_el = sp.find("Overrides")
            override_count = len(list(overrides_el)) if overrides_el is not None else 0
            sockets_el = sp.find("Sockets")
            socket_list = []
            if sockets_el is not None:
                for sock in sockets_el.findall("Socket"):
                    iid = sock.attrib.get("itemId", "")
                    nid = sock.attrib.get("nodeId", "")
                    if iid and iid != "0":
                        jewel_sockets_by_item_id.setdefault(iid, []).append(f"Jewel Socket {nid}")
                        socket_list.append({"node_id": nid, "item_id": iid})
            data["tree"] = {
                "tree_version": sp.attrib.get("treeVersion", ""),
                "spec_title": sp.attrib.get("title", "") or "Default",
                "spec_count": len(specs),
                "allocated_node_count": len(nodes_list),
                "socketed_jewels": len(socket_list),
                "overrides": override_count,
            }

    # Items & Grouped Equipment
    items_el = root.find("Items")
    if items_el is not None:
        active_item_set = items_el.attrib.get("activeItemSet", "1")
        item_sets = items_el.findall("ItemSet")
        target_is = [iset for iset in item_sets if iset.attrib.get("id") == active_item_set] or item_sets
        slot_by_item_id: Dict[str, List[Dict[str, Any]]] = {}
        if target_is:
            for sl in target_is[0].findall("Slot"):
                iid = sl.attrib.get("itemId", "")
                sname = sl.attrib.get("name", "")
                active_flag = sl.attrib.get("active")
                if iid and iid != "0" and sname:
                    slot_by_item_id.setdefault(iid, []).append(
                        {"slot": sname, "active": active_flag == "true" if active_flag is not None else None}
                    )

        for item_el in items_el.findall("Item"):
            iid = item_el.attrib.get("id", "")
            parsed = parse_item_text(item_el.text or "")
            parsed["id"] = iid
            slot_entries = slot_by_item_id.get(iid, [])
            parsed["slots"] = [s["slot"] for s in slot_entries]
            parsed["slot_active"] = {s["slot"]: s["active"] for s in slot_entries if s["active"] is not None}
            if iid in jewel_sockets_by_item_id:
                parsed["slots"].extend(jewel_sockets_by_item_id[iid])
            data["items"].append(parsed)

        # Group equipment cleanly
        grouped: Dict[str, List[Dict[str, Any]]] = {gname: [] for gname, _ in EQUIPMENT_GROUPS}
        grouped["Socketed Jewels"] = []
        grouped["Unequipped / Other"] = []

        placed_ids = set()
        for gname, slots in EQUIPMENT_GROUPS:
            for sname in slots:
                for it in data["items"]:
                    if sname in it["slots"]:
                        entry = dict(it)
                        entry["display_slot"] = sname
                        entry["active"] = it["slot_active"].get(sname)
                        grouped[gname].append(entry)
                        placed_ids.add(it["id"])

        for it in data["items"]:
            jewel_slots = [s for s in it["slots"] if s.startswith("Jewel Socket")]
            if jewel_slots:
                entry = dict(it)
                entry["display_slot"] = ", ".join(jewel_slots)
                grouped["Socketed Jewels"].append(entry)
                placed_ids.add(it["id"])

        for it in data["items"]:
            if it["id"] not in placed_ids:
                entry = dict(it)
                entry["display_slot"] = ", ".join(it["slots"]) if it["slots"] else "Unequipped"
                grouped["Unequipped / Other"].append(entry)

        data["equipment_grouped"] = {k: v for k, v in grouped.items() if v}

    # Config & Quest Rewards
    cfg_el = root.find("Config")
    if cfg_el is not None:
        active_cs = cfg_el.attrib.get("activeConfigSet", "1")
        csets = cfg_el.findall("ConfigSet")
        target_cs = [cs for cs in csets if cs.attrib.get("id") == active_cs] or csets
        if target_cs:
            for inp in target_cs[0].findall("Input"):
                name = inp.attrib.get("name", "")
                val = inp.attrib.get("boolean") or inp.attrib.get("number") or inp.attrib.get("string") or ""
                if name.startswith("quest"):
                    label = re.sub(r"^quest", "", name)
                    label = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", label).strip()
                    data["config"]["quest_rewards"].append({"quest": label, "reward": val})
                elif name.startswith("multiplier"):
                    data["config"]["multipliers"].append({"name": name, "value": val})
                elif name.startswith(("condition", "use")):
                    data["config"]["combat_conditions"].append({"name": name, "value": val})
                else:
                    data["config"]["other"].append({"name": name, "value": val})

    notes_el = root.find("Notes")
    if notes_el is not None and notes_el.text:
        data["notes"] = notes_el.text.strip()

    return data
