import re

from pob2_workbench.api import render_report
from pob2_workbench.optimizer import diagnose, render_optimizer_markdown
from pob2_workbench.render_decode import render_decode_markdown
from pob2_workbench.render_inspect import render_inspect_markdown
from pob2_workbench.xmlparse import extract_xml_data


def _live(show_average=False):
    group = {
        "group": 1, "activeIdx": 1, "activeSkill": "Fireball", "label": "", "slot": "", "source": "",
        "enabled": True, "includeInFullDPS": False, "isMain": True,
        "totalDPS": 1000.0, "combinedDPS": 400.0 if show_average else 1100.0, "totalDotDPS": 100.0,
        "averageDamage": 400.0, "speed": 2.5, "critChance": 30.0, "critMultiplier": 2.0, "manaCost": 30.0,
        "cooldown": 0.0, "minionTotalDPS": 0, "minionCombinedDPS": 0, "showAverage": show_average,
        "gems": [{"name": "Fireball", "isSupport": False, "enabled": True},
                 {"name": "Controlled Destruction", "isSupport": True, "enabled": True}],
        "subSkills": [{"activeIdx": 2, "name": "Explosion", "totalDPS": 50.0, "combinedDPS": 50.0,
                       "totalDotDPS": 0, "averageDamage": 50.0, "speed": 1.0, "critChance": 0,
                       "critMultiplier": 0, "manaCost": 0, "cooldown": 0, "minionTotalDPS": 0,
                       "minionCombinedDPS": 0, "showAverage": False}],
    }
    return {"engineVersion": "9.9.9", "groups": [group], "tree": {"keystones": ["Chaos Inoculation"], "notables": ["Pure Energy"]},
            "mainOutput": {"TotalDPS": 1000.0, "CombinedDPS": group["combinedDPS"], "TotalEHP": 2000.0, "Life": 1000.0}}


def _data(synthetic_xml, **live_kwargs):
    data = extract_xml_data(synthetic_xml)
    data["live"] = _live(**live_kwargs)
    return data


def _assert_tables_are_rectangular(markdown):
    block = []
    for line in markdown.splitlines() + [""]:
        if line.startswith("|"):
            block.append(line)
            continue
        if block:
            widths = {len(re.findall(r"(?<!\\)\|", row)) for row in block}
            assert len(widths) == 1, f"ragged table:\n" + "\n".join(block)
            block = []


def test_inspect_tables_are_well_formed(synthetic_xml):
    md = render_inspect_markdown(_data(synthetic_xml))
    _assert_tables_are_rectangular(md)
    assert "Fireball → Explosion" in md and "Sub-skill" in md


def test_show_average_is_tagged_per_use(synthetic_xml):
    assert "*(per use)*" in render_inspect_markdown(_data(synthetic_xml, show_average=True))
    assert "*(per use)*" not in render_inspect_markdown(_data(synthetic_xml, show_average=False))


def test_live_vs_xml_delta_over_one_percent_is_surfaced(synthetic_xml):
    md = render_inspect_markdown(_data(synthetic_xml))
    assert "**+150.0%**" in md  # TotalEHP: XML snapshot 800 vs live 2000
    assert "| **Life** | 1,000 | 1,000 | match |" in md  # no delta -> no flag
    assert "vs saved XML snapshot" in md


def test_xml_only_mode_explains_limitation(synthetic_xml):
    md = render_inspect_markdown(extract_xml_data(synthetic_xml))
    assert "XML-only mode" in md and "mainSocketGroup" in md


def test_decode_markdown(synthetic_xml):
    md = render_decode_markdown(extract_xml_data(synthetic_xml))
    assert "# Level 80 Witch" in md
    assert "Doom Loop" in md and "(implicit)" in md
    assert "## Skills & Gem Links" in md


def test_diagnostics_thresholds():
    texts = " ".join(
        d["text"]
        for d in diagnose({
            "FireResist": 60, "ColdResist": 75, "LightningResist": 75, "ChaosResist": -20,
            "Str": 50, "ReqStr": 80, "HitChance": 90, "SpiritUnreserved": 35,
            "PhysicalMaximumHitTaken": 3000, "ChaosMaximumHitTaken": 2000,
        })
    )
    for needle in ("Fire resistance 60%", "Chaos resistance is negative", "Str 50", "Hit chance 90%",
                   "35 Spirit", "Physical max hit", "Chaos max hit"):
        assert needle in texts
    assert "Cold resistance" not in texts
    assert diagnose({"FireResist": 75, "ColdResist": 75, "LightningResist": 75, "ChaosResist": 60}) == []


def test_optimizer_render_and_report_order(synthetic_xml):
    opt = {
        "goal": "balanced", "rankedOn": "CombinedDPS", "showAverage": False, "engineVersion": "9.9.9",
        "totalSeconds": 1.0, "baseline": {"totalDPS": 10, "combinedDPS": 12, "ehp": 100, "mana": 5},
        "diagnostics": [{"severity": "warn", "text": "Fire resistance 0% is below the 75% cap."}],
        "gems": {"group": 1, "activeSkill": "Fireball", "supportCount": 1, "candidatesTested": 1,
                 "removals": [{"name": "Controlled Destruction", "dpsPct": -14.0, "ehpPct": 0, "manaDelta": 0}],
                 "adds": [{"name": "Elemental Focus", "dpsPct": 25.0, "ehpPct": 0, "manaDelta": 0, "score": 11.8,
                           "requiresOpenSocket": True}],
                 "swaps": [{"name": "Unleash", "replaces": "Controlled Destruction", "dpsPct": 5.0, "ehpPct": 0,
                            "manaDelta": 52, "score": 2.6}]},
        "uniques": {"candidatesTested": 1, "top": [{"slot": "Helmet", "name": "Veil", "replaces": None, "dpsPct": 0,
                    "ehpPct": 89.0, "score": 37.5, "resDropWarning": True, "resDetail": "Fire 75% -> 20%"}],
                    "topDps": [], "topEhp": []},
        "affixes": {"slotsTested": ["Ring 1"], "unparsed": ["bad line"], "probes": [
            {"label": "+100 Maximum Life", "best": {"slot": "Ring 1"}, "dpsPct": 0, "ehpPct": 9.0, "score": 4.4}]},
        "passives": {"candidatesTested": 2,
                     "adds": [{"name": "Pure Energy", "type": "Notable", "points": 4, "dpsPct": 12, "ehpPct": 1,
                               "scorePerPoint": 1.6}],
                     "removals": [{"name": "Raw Destruction", "type": "Notable", "points": 1, "dpsPct": -12, "ehpPct": 0}],
                     "swaps": []},
        "applied": {"rounds": [{"round": 1, "kind": "support add", "change": "Elemental Focus", "dpsPct": 25.0,
                                "ehpPct": 0}], "before": {"dps": 12, "ehp": 100}, "after": {"dps": 15, "ehp": 100},
                    "dpsPct": 25.0, "ehpPct": 0.0},
        "exportedCode": "eNpTCGZh",
    }
    md = render_optimizer_markdown(opt)
    _assert_tables_are_rectangular(md)
    for needle in ("Support Gem Optimizer", "needs open socket", "Unique Gear Optimizer", "⚠ Fire 75% -> 20%",
                   "Rare Affix Priority", "bad line", "Passive Notable Quick Wins", "eNpTCGZh"):
        assert needle in md
    report = render_report(_data(synthetic_xml), opt)
    order = [report.index(h) for h in ("## Character Overview", "## Per-Skill", "## Defences", "## Live Optimizer",
                                       "## Equipment", "## Passive Tree", "## Build Notes")]
    assert order == sorted(order)
