---
name: pob2-inspector
description: Decode and deeply inspect Path of Building 2 (PoB2) share codes or exported .txt files with live per-skill and sub-skill TotalDPS (sustained) vs CombinedDPS (per use / combined) tables (--groups), showAverage per-use tagging, live-vs-XML defence deltas, grouped equipment (weapons, swap, armour, jewellery, flasks, charms, jewels), defences, passive tree keystones/notables, configuration, and campaign quest rewards. Use whenever the user pastes a PoB2 code, asks for --groups per-skill DPS, wants sustained vs combined DPS per skill, or asks to inspect a PoB2 build in full detail.
allowed-tools: execute_bash
---
# PoB2 Inspector

Decode Path of Building 2 (PoB2) base64url+zlib share codes and evaluate every socket group and damaging sub-skill live using PathOfBuilding-PoE2's headless LuaJIT calculation engine, producing a complete per-skill DPS table (`TotalDPS` sustained vs `CombinedDPS` per use / combined, with `showAverage` tagging), live-vs-XML defence deltas, grouped equipment breakdown, passive tree keystones/notables, configuration, and campaign quest rewards.

## When to Use

- The user pastes a Path of Building 2 share code or attaches a `.txt` build export and wants a full breakdown.
- The user asks for `--groups` or a per-skill DPS table showing both `TotalDPS` ("sustained") and `CombinedDPS` ("per use / combined").
- The user wants all equipment grouped by category (Weapons, Weapon Swap, Armour, Jewellery & Belt, Flasks, Charms, Socketed Jewels, Unequipped) plus passive tree keystones/notables and campaign quest rewards.

## Workflow

1. Obtain the PoB2 code from either the attached file path or the pasted string in the prompt. For inline pasted codes, pipe via stdin (`--file -`) or write to a temporary file rather than passing a long string on the command line.
2. Run the bundled inspector script `scripts/pob2_inspect.py` with `--groups` via `execute_bash`:

   - From stdin (live per-skill calculation): `python3 <skill_dir>/scripts/pob2_inspect.py --file - --groups << 'EOF'`
   - From a file: `python3 <skill_dir>/scripts/pob2_inspect.py --file "<path_to_code.txt>" --groups`
   - Fast XML-only mode (skipping headless LuaJIT): add `--no-calc`
   - Structured JSON output (for comparisons or downstream analysis): add `--format json`

3. Check for any `Warning` banner in the output (such as a truncated code or a fallback to XML-only mode) and surface it clearly to the user.
4. Present the full output cleanly in Markdown tables and sections without omitting skill groups, damaging sub-skills, or equipment slots:

   - **Character Overview:** Level, Class/Ascendancy, Str/Dex/Int vs requirements, Spirit (total/unreserved), Movement Speed, Charges, Rage, Active Buffs/Curses.
   - **Per-Skill & Sub-Skill DPS Table (`--groups`):** Every socket group plus all damaging sub-skills from `displaySkillList` (such as `Charged Staff -> Charged Shockwave` or `Staggering Palm -> Projectile`), with both `TotalDPS` labelled **Sustained** and `CombinedDPS` labelled **Per Use / Combined** (annotated `(per use)` whenever PoB2 sets `showAverage`), plus DoT DPS, Avg Hit, Speed, Crit % / Multi, Mana Cost, Cooldown, and Support Links. Note any delta between the live PoB2 engine and the saved XML snapshot.
   - **Defences & Survivability:** Total EHP, Life/ES/Mana pools and recovery, Evasion/Deflection, Armour/Block, Resistances with OverCap, and Max Hit Taken per damage type - explicitly noting live-vs-XML deltas whenever EHP or Max Hit differs by more than 1%.
   - **Equipment (Grouped):** Weapons & Offhand, Weapon Swap, Armour, Jewellery & Belt, Flasks (with active state), Charms (with active state), Socketed Jewels (with tree node IDs), and Unequipped items.
   - **Passive Tree & Config:** Tree version, node/ascendancy/socket counts, resolved Keystones and Notables, Combat/Charge toggles, Multipliers, Campaign Quest Rewards, and Build Notes.

## Gotchas

- **Why `--groups` requires the headless engine:** PoB2 XML exports only store pre-computed `<PlayerStat>` values for the single active `mainSocketGroup`. Computing `TotalDPS` and `CombinedDPS` for every skill group and sub-skill requires running `PathOfBuilding-PoE2`'s `HeadlessWrapper.lua` via LuaJIT and iterating `build.mainSocketGroup` and `sg.displaySkillList`.
- **First-run bootstrap:** On first run, `pob2_inspect.py --groups` shallow-clones `PathOfBuildingCommunity/PathOfBuilding-PoE2` into `/tmp/pob2-engine` (override with `--engine-dir` or `POB2_ENGINE_DIR`), drops a pure-Lua `lua-utf8.lua` shim into `runtime/lua/`, and patches PoB2's non-standard Lua syntax (`+=`, `-=`, `..=`, `|x| -> ...` lambdas, `?.` optional chaining, `continue`) so it runs on stock Linux LuaJIT 2.1. Subsequent runs reuse the checkout in ~5-15 seconds. `luajit` and `git` must be installed; in a sandbox where you may install packages, add `--auto-install` to let the script run `apt-get install luajit`.
- **TotalDPS vs CombinedDPS & `showAverage` semantics:** In PoB2 (`CalcOffence.lua`), `TotalDPS` reflects sustained hit DPS (`AverageDamage * Speed * DpsMultiplier * quantityMultiplier`), whereas `CombinedDPS` incorporates ailments/DoTs, impale, mirage, culling strike, and burst/per-use or cooldown adjustments. When a skill sets `skillData.showAverage`, PoB2 outputs **Average Damage per use** in `CombinedDPS` (which can be lower than `TotalDPS` when speed > 1/s); always keep the `(per use)` annotation visible.
- **XML vs live engine delta:** If the user exported their code from an older PoB2 release than `PathOfBuilding-PoE2`'s `dev` branch, live calculated DPS, EHP, and Max Hit numbers may differ from the XML snapshot. Always report both when a delta exceeds 1%.
