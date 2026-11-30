---
name: pob2-workbench
description: Decode, deeply inspect, and live-optimize Path of Building 2 (PoB2) share codes or exported .txt files in one workflow. Produces a downloadable decoded build report file plus an in-chat overview and live PoB2 LuaJIT optimization for support gems, unique and rare gear upgrades, passive notables, and DPS/EHP bottlenecks. Use whenever the user pastes a PoB2 code, attaches a PoB2 .txt export, or asks to decode, inspect, audit, or optimize a Path of Exile 2 build for DPS or EHP.
allowed-tools: execute_bash
---
# PoB2 Workbench

Decode a Path of Building 2 (PoB2) build code, run a live per-skill and sub-skill inspection in Path of Building 2's headless LuaJIT engine, run live DPS and EHP optimization (support gems, unique gear, rare affix priorities, and passive notables), save the full decoded report as a downloadable Markdown file, and present a concise overview plus top upgrades in chat.

## When to Use

- The user pastes a Path of Building 2 share code or attaches a `.txt` build export and wants a full decode, inspection, and optimization.
- The user asks to optimize a PoE2 build's support gems, unique or rare gear, passive tree notables, DPS, or EHP / survivability.
- The user wants both a downloadable decoded build report file and an actionable in-chat summary with live PoB2-verified upgrade numbers.

## Workflow

1. **Run the bundled workbench script** (self-contained: decode + live inspection + optimizer in one call). Write inline codes to a temp file rather than passing a massive CLI argument:
   - `python3 <skill_dir>/scripts/pob2_workbench.py --file <code_file> --optimize all --goal balanced --out-md pob2_decoded_report.md --raw-xml /tmp/pob2_build.xml`
   - Add `--apply-best` (optionally `--out-code exported_code.txt`) when the user wants the winning upgrades applied and a fresh importable PoB2 share code.
   - Other useful flags: `--goal dps|ehp|balanced`, `--optimize gems,uniques,affixes,passives`, `--group N`, `--dps-stat auto|combined|total|full`, `--top N`, `--engine-dir DIR`, `--auto-install` (lets the script `apt-get install luajit` in a sandbox), `--no-calc` (XML-only), `--format json`.
   - The script decodes the build with tolerant zlib/XML truncation recovery, bootstraps `/tmp/pob2-engine` (LuaJIT + PathOfBuilding-PoE2) on first run, and captures the per-skill and sub-skill `TotalDPS` (Sustained) vs `CombinedDPS` (Per Use / Combined) baseline plus grouped equipment, passive tree, and config.
   - If the code is severely truncated and the live calculation fails, the report falls back to the XML snapshot with a warning; for a pure XML recovery you can also run `pob2-decoder`'s `scripts/decode_pob2.py`. Note the limitation clearly.

2. **What the optimizer does (live, in headless PoB2 via `luajit`):**
   - Loads the build in `HeadlessWrapper.lua` (`loadBuildFromXML`) from `/tmp/pob2-engine/src` with `LUA_PATH="../runtime/lua/?.lua;../runtime/lua/?/init.lua;;"`.
   - Uses `local calcFunc, calcBase = build.calcsTab:GetMiscCalculator(build)` for fast, exact PoB2 what-if simulations:
     - **DPS & EHP Diagnostics:** Flag elemental resistances below 75%, Chaos resistance below 0% (or below 50% for endgame), attribute shortfalls (`Str/Dex/Int < Req`), Hit Chance below 95%, unreserved Spirit >= 30, and low Physical or Chaos Max Hit.
     - **Support Gem Optimization:** Iterate `build.data.gems` for support gems not already in the target socket group where `calcLib.canGrantedEffectSupportActiveSkill(ge, activeSkill)` is true. Test both open-socket additions (appending to `sg.gemList`, calling `build.skillsTab:ProcessSocketGroup(sg)`, and evaluating `calcFunc()`) and 1-for-1 swaps against each existing support gem. Rank by DPS %, EHP %, and Mana Cost delta.
     - **Unique Gear Optimization:** Iterate slot-compatible entries in `data.uniques` (`helmet`, `body`, `gloves`, `boots`, `amulet`, `ring`, `belt`, plus the matching weapon/offhand base type key). Instantiate each candidate with `new("Item"):Item(rawText)` (PoB2 requires chained `:Item(rawText)`, not `new("Item", rawText)`), then evaluate `calcFunc({ repSlotName = slotName, repItem = candItem })`. Rank top DPS, EHP, and balanced upgrades, and flag `resDropWarning` whenever a unique drops any elemental resistance below 75% (or below baseline).
     - **Rare Gear Affix Priority:** Clone an equipped jewellery/armour item's `item.raw` and append single high-tier synthetic mod lines (`+100 to maximum Life`, `+120 to maximum Energy Shield`, `+30% to Chaos Resistance`, `+30% to all Elemental Resistances`, `+400 to Armour`, `+400 to Evasion Rating`, attack/cast speed, crit chance/bonus, flat damage, elemental/spell damage, `+2 to Level of all Skills`). Evaluate `calcFunc({ repSlotName, repItem })` to show which rare affixes give the highest DPS and EHP return. Lines PoB2 cannot parse are reported as skipped, never scored as 0.
     - **Passive Notable Quick Wins:** Evaluate unallocated notables/keystones within 5 path points using `calcFunc({ addNodes = { [node] = true, ... } })` (whole path, scored per point) and identify lowest-impact allocated notables using `calcFunc({ removeNodes = { [node] = true } })`.
     - **Optional PoB2 Share Code Export (`--apply-best`):** Applies the winning gem/item/passive changes greedily (re-scored each round), runs `build.buildFlag = true; runCallback("OnFrame")`, calls `build:SaveDB("code")` for the updated XML, and compresses + base64url-encodes it into a fresh importable PoB2 share code.

3. **Write and Deliver the Decoded Report File:**
   - Save a complete, well-structured Markdown report (`pob2_decoded_report.md`) containing: Character Overview, Per-Skill & Sub-Skill DPS Table, Defences & Survivability (including any live-vs-XML delta over 1%), Live Optimizer Results (Diagnostics, Support Gem Swaps/Additions, Unique Gear Upgrades, Rare Affix Priority, Passive Quick Wins, and any Exported PoB2 Code), Grouped Equipment, Passive Tree Keystones/Notables, Config & Quest Rewards, and Build Notes.
   - Present the file to the user with `google:show_file`.

4. **Deliver a Concise In-Chat Overview:**
   - Place the downloadable report file chip right after your opening confirmation sentence.
   - Summarize the build snapshot (Level, Ascendancy, Main Skill Sustained vs Per-Use DPS, Total EHP, Life/ES, Resistances, Max Hits), top DPS/EHP bottlenecks, and the top 3-5 gem, gear, and passive upgrade recommendations with exact live PoB2 percentages.

## Optional External MCP Integration

If the user wants ladder comparisons (`compare_to_top_players`), mechanic lookups (`explain_mechanic`), or a local MCP server for Claude Desktop or Cursor:

- **Live mutation bridge / local MCP:** Point `juddisjudd/pob-mcp` (`POB_MCP_SOURCE_DIR=/tmp/pob2-engine`) at the same PathOfBuilding-PoE2 checkout bootstrapped by `pob2-inspector`.
- **Game-data & ladder lookup:** Use `HivemindOverlord/poe2-mcp`'s maintained game-data bundle and `compare_to_top_players` / `find_stat_sources` tools.

## Gotchas

- **PoB2 Item Constructor:** Always instantiate items with `new("Item"):Item(rawText)` in PathOfBuilding-PoE2; passing `rawText` directly to `new("Item", rawText)` throws an extra-argument error.
- **TotalDPS vs CombinedDPS (`showAverage`):** `TotalDPS` is sustained hit DPS, while `CombinedDPS` includes DoTs/ailments or displays Average Damage per use when `showAverage` is set. Always keep `(per use)` visible when flagged.
- **Unique Resistance Trade-Offs:** Replacing a rare item with a unique can boost DPS while dropping elemental resistances below 75%. Always surface resistance drop warnings alongside the DPS gain.
- **Engine Reuse:** The first run bootstraps `/tmp/pob2-engine` (clone + Linux LuaJIT compatibility patches, about a minute); every later run reuses it and takes ~5-15 seconds. `pob2-inspector` uses the same default directory, so the checkout is shared.
- **Live vs XML:** If the build was exported from an older PoB2 release than the local headless checkout, report every delta above 1% between the XML snapshot and the live numbers.
