"""Live tests against the real PathOfBuilding-PoE2 headless engine (skipped without luajit/git/network)."""
import pytest

from pob2_workbench.api import inspect_build, optimize_build, render_report
from pob2_workbench.optimizer import render_optimizer_markdown

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def inspected(synthetic_code, engine_dir):
    return inspect_build(synthetic_code, live=True, engine_dir=engine_dir)


@pytest.fixture(scope="module")
def optimized(synthetic_code, engine_dir):
    return optimize_build(synthetic_code, engine_dir=engine_dir, goal="balanced", apply_best=True)


def test_live_inspection_covers_every_socket_group(inspected):
    assert not [w for w in inspected["warnings"] if "unavailable" in w], inspected["warnings"]
    (group,) = inspected["live"]["groups"]
    assert group["activeSkill"] == "Fireball" and group["isMain"]
    assert group["totalDPS"] > 0 and group["combinedDPS"] >= group["totalDPS"]
    assert [g["isSupport"] for g in group["gems"]] == [False, True]
    # the synthetic XML only caches fake PlayerStat values: the live engine must differ and be reported
    md = render_report(inspected)
    assert "vs saved XML snapshot" in md and "Fireball" in md


def test_optimizer_passes_produce_results(optimized):
    assert optimized["integrity"]["ok"], optimized["integrity"]
    assert optimized["errors"] == 0
    gems, uniques, affixes, passives = (optimized[k] for k in ("gems", "uniques", "affixes", "passives"))
    assert gems["adds"] and gems["swaps"] and gems["removals"]
    assert gems["adds"][0]["dpsPct"] > 0
    assert uniques["candidatesTested"] > 50 and uniques["top"]
    assert {s["slot"] for s in uniques["slots"]} >= {"Helmet", "Body Armour", "Ring 1"}
    assert affixes["probes"] and affixes["slotsTested"] == ["Body Armour", "Ring 1"]
    assert passives["adds"] and passives["removals"]
    assert all(a["points"] <= 5 for a in passives["adds"])
    md = render_optimizer_markdown(optimized)
    assert "Support Gem Optimizer" in md and "Unique Gear Optimizer" in md


def test_resistance_drop_warning_is_flagged(optimized):
    flagged = [c for c in optimized["uniques"]["top"] + optimized["uniques"]["topDps"] if c.get("resDropWarning")]
    assert flagged and all(c["resDetail"] for c in flagged)


def test_apply_best_exports_a_valid_share_code(optimized, engine_dir):
    applied = optimized["applied"]
    assert applied["rounds"] and applied["dpsPct"] > 0
    code = optimized["exportedCode"]
    assert code.startswith("eN")
    # round trip: the exported code loads back into PoB2 and reproduces the predicted numbers
    again = inspect_build(code, live=True, engine_dir=engine_dir)
    live = again["live"]
    assert not [w for w in again["warnings"] if "unavailable" in w]
    assert live["groups"][0]["combinedDPS"] == pytest.approx(applied["after"]["combinedDPS"], rel=1e-6)
    assert live["mainOutput"]["TotalEHP"] == pytest.approx(applied["after"]["ehp"], rel=1e-6)
    assert [g["name"] for g in live["groups"][0]["gems"]][0] == "Fireball"


def test_single_pass_selection(synthetic_code, engine_dir):
    opt = optimize_build(synthetic_code, engine_dir=engine_dir, passes=["passives"], goal="dps")
    assert opt["passives"] and opt["gems"] is None and opt["uniques"] is None
