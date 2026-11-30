# pob2-workbench

Decode, inspect and **live-optimize Path of Building 2 (PoE2) builds** using PoB2's own headless LuaJIT calculation engine — as drop-in AI skills (Gemini tasks, Claude Code, Cursor), a standalone terminal CLI, or a local MCP server.

Every number comes from the same calculator PoB2's UI uses (`GetMiscCalculator`), not from an LLM's guess.

| You want to… | Use |
|---|---|
| Paste a code into an AI agent and get a decode / audit / upgrade list | the three **skills** in [`skills/`](skills/) |
| Run it yourself in a terminal or CI | the **`pob2-workbench` CLI** |
| Call it from Claude Desktop / Cursor as tools | the optional **MCP server** |

```
pob2-workbench --file code.txt --optimize all --goal balanced --out-md report.md --apply-best
```

## What you get

* **`pob2-decoder`** – base64url + zlib share code → character stats, skills/gem links, items. Pure Python stdlib; recovers truncated pastes.
* **`pob2-inspector`** – live per-skill **and sub-skill** `TotalDPS` (sustained) vs `CombinedDPS` (per use / combined), live-vs-XML deltas, grouped equipment, passive keystones/notables, config and quest rewards.
* **`pob2-workbench`** – everything above plus four live what-if optimizer passes and an optional re-exported PoB2 share code:
  1. **Support gems** – additions and 1-for-1 swaps (exact DPS %, EHP %, mana-cost deltas)
  2. **Unique gear** – every slot-compatible unique, with resistance-drop warnings
  3. **Rare affix priority** – which single high-tier mod is worth the most on your gear
  4. **Passive quick wins** – unallocated notables/keystones within 5 points (scored per point) and the cheapest allocated notables to respec

## Prerequisites

| Tool | Needed for |
|---|---|
| `python3` ≥ 3.9 | everything |
| `luajit` (2.1) | live calculation (inspector `--groups`, optimizer). Not needed for plain decoding. |
| `git` | one-time clone of `PathOfBuildingCommunity/PathOfBuilding-PoE2` |

```bash
sudo apt-get install luajit git      # Debian/Ubuntu
brew install luajit git              # macOS
```

The first live run clones the engine into `/tmp/pob2-engine` and patches it (about a minute, needs network). Later runs reuse it and take ~5–15 s. Use `--engine-dir` or `POB2_ENGINE_DIR` to put it elsewhere.

## Quick start

### A. Skills users (Gemini tasks · Claude Code · Cursor)

Each folder in [`skills/`](skills/) is **self-contained** (it vendors the shared Python package under `scripts/pob2_workbench/`), so installing one is a plain copy.

| Environment | Install |
|---|---|
| **Claude Code** | `cp -r skills/pob2-* ~/.claude/skills/` (all projects) or `.claude/skills/` (one project) |
| **Cursor** | `cp -r skills/pob2-* ~/.cursor/skills/` or `.cursor/skills/` in the project (Agent Skills). No skills support in your build? Use the CLI or MCP server below. |
| **Gemini tasks** | `python tools/package_skills.py`, then import `dist/skills/<skill>.zip` through the skills UI (or upload the folder) |

Install `pob2-workbench` if you only want one; `pob2-decoder` and `pob2-inspector` are subsets. Then paste a PoB2 code, or attach the exported `.txt`, and ask the agent to "decode / inspect / optimize this build". Inside a sandbox where the agent may install packages, it can add `--auto-install` so the script runs `apt-get install luajit` itself (otherwise install LuaJIT yourself).

> The `allowed-tools: execute_bash` front-matter line is the Gemini tool name; other environments ignore or map it according to their own permission prompts.

### B. CLI users

```bash
git clone https://github.com/Demonad112/Path-of-Building-2-Inspector.git
cd Path-of-Building-2-Inspector
pip install -e .                      # or: pipx install .

# put your PoB2 share code (or exported XML) in a file – never on the command line
pob2-workbench --file code.txt                                   # decode + live per-skill DPS
pob2-workbench --file code.txt --optimize all --goal balanced --out-md report.md
pob2-workbench --file code.txt --optimize all --apply-best --out-md report.md --out-code better.txt
cat code.txt | pob2-workbench --file - --optimize gems,passives --goal dps
```

Key flags (`pob2-workbench --help` for all):

| Flag | Meaning |
|---|---|
| `--optimize all\|gems,uniques,affixes,passives\|none` | which passes to run (default `none` = inspect only) |
| `--goal dps\|ehp\|balanced` | ranking objective; `balanced` is the geometric mean of the DPS and EHP multipliers |
| `--dps-stat auto\|combined\|total\|full` | DPS stat to optimize (`auto`: `TotalDPS` if the skill uses `showAverage`, else `CombinedDPS`) |
| `--apply-best` | greedily apply winning changes (re-scored every round, resistance-safe) and export a fresh share code |
| `--group N` | optimize socket group N instead of the main group |
| `--no-calc` | XML-only, no LuaJIT |
| `--engine-dir`, `--auto-install`, `--update-engine` | engine location / `apt-get install luajit` / re-clone the engine |
| `--format json`, `--raw-xml PATH`, `--out-code PATH`, `--probes-file JSON` | machine-readable output, save XML, save exported code, custom affix probes |

### C. MCP server (optional)

```bash
pip install -e ".[mcp]"
```

```json
{ "mcpServers": { "pob2-workbench": { "command": "pob2-workbench-mcp" } } }
```

Tools: `decode_build`, `inspect_build`, `optimize_build` (each takes `code` or `file_path`). Works with both the `mcp` 1.x (`FastMCP`) and 2.x (`MCPServer`) SDKs. Set `POB2_ENGINE_DIR` to share an engine checkout.

## Example output

From a small synthetic test build (`tests/fixtures/synthetic_build.xml`, not a real character), `--optimize all --apply-best`:

```
## Live Optimizer Results
*Engine: PathOfBuilding-PoE2 v0.23.1 (headless LuaJIT, `GetMiscCalculator`). Goal: balanced. Ranked on CombinedDPS.*

### Support Gem Optimizer
**Additions (extra support)**
| Gem                 |    DPS | EHP | Mana |  Score | Note    |
|---------------------|-------:|----:|-----:|-------:|---------|
| Rakiata's Flow      | +199.8%|  0% |  +20 | +73.1% | lineage |
| Fire Penetration II |  +99.9%|  0% |  +20 | +41.4% | -       |
| Extraction          |  +69.8%|  0% |    0 | +30.3% | -       |

### Unique Gear Optimizer
| Slot   | Unique                    | Replaces       |   DPS |    EHP | Resistance                       |
|--------|---------------------------|----------------|------:|-------:|----------------------------------|
| Ring 1 | Original Sin, Amethyst Ring | Doom Loop     | +99.8%|  -6.6% | ⚠ Fire -35% -> -50%, Cold -25% -> -50% |
| Body   | Kaom's Heart              | Gale Robe      |    0% | +130.5%| -                                |

### Rare Affix Priority
| Affix                          | Best slot   |   DPS |  EHP |
|--------------------------------|-------------|------:|-----:|
| 40% Increased Spell Damage     | Body Armour | +31.8%|   0% |
| +2 Level of all Skill Gems     | Body Armour | +27.7%|   0% |
| +30% All Elemental Resistances | Body Armour |    0% |+18.8%|

### Passive Notable Quick Wins
| Node            | Points |   DPS | Score / point |
|-----------------|-------:|------:|--------------:|
| Practiced Signs |      2 | +9.0% |         +2.2% |
| Pure Energy     |      4 |+12.0% |         +1.6% |

### Applied Changes & Exported PoB2 Code
| # | Type        | Change                              |   DPS |    EHP |
|--:|-------------|-------------------------------------|------:|-------:|
| 1 | support add | Rakiata's Flow                      |+199.8%|     0% |
| 2 | unique gear | Kaom's Heart … in Body Armour       |    0% |+130.5% |
```

The exported code is a normal PoB2 share code; the test suite re-imports it and checks that PoB2 reproduces the predicted DPS/EHP.

## How & Why It Works

```
 share code ──► codec ──► XML ──► xmlparse ──► decode report         (pure Python, ~instant)
 (base64url     │                                   │
  + zlib)       │                                   ▼
                │             ┌──────────── engine bootstrap (once) ────────────┐
                │             │ git clone PathOfBuilding-PoE2 → /tmp/pob2-engine│
                │             │ + lua-utf8.lua shim  + Lua syntax patches       │
                │             └──────────────────────┬──────────────────────────┘
                ▼                                    ▼
          luajit  lua/inspect.lua  /  lua/optimize.lua   (HeadlessWrapper.lua → PoB2's real Calcs)
                │                                    │
                ▼                                    ▼
   per-skill / sub-skill DPS             GetMiscCalculator what-ifs → ranked tables
                └──────────────► Markdown / JSON report  ──►  (--apply-best) SaveDB → new share code
```

**Tolerant base64url + zlib decoding.** PoB2 share codes are base64url-encoded, zlib-compressed XML. Pasted codes are often truncated, and a plain `zlib.decompress()` then dies with `Error -5`. `codec.decode_pob_code` falls back to `zlib.decompressobj()` (also dropping a dangling base64 character), and `xmlparse.parse_xml_tolerant` recovers every complete section (`Build`, `Skills`, `Items`, `Tree`, `Config`, `Notes`) and every complete `<Item>`/`<Skill>` of a cut-off section. Truncation is always reported as a warning.

**Why headless LuaJIT is necessary.** A PoB2 XML export only caches `<PlayerStat>` values for the single active `mainSocketGroup`. Accurate per-skill and sub-skill DPS across *every* socket group — and real DPS/EHP what-if simulations — need the calculation engine itself. `lua/inspect.lua` runs `PathOfBuildingCommunity/PathOfBuilding-PoE2`'s `HeadlessWrapper.lua`, then iterates `build.mainSocketGroup` and each group's `sg.displaySkillList`.

**Linux LuaJIT 2.1 compatibility layer.** Stock LuaJIT cannot run PathOfBuilding-PoE2 as-is. The bootstrap (`engine.py`, `luapatch.py`) adds:
1. a pure-Lua `lua-utf8.lua` shim in `runtime/lua/`, and
2. source patches for PoB2's non-standard syntax — `+=` `-=` `..=`, `|x| -> …` lambdas, optional chaining `?.`, and `continue` — string/comment-aware, precedence-safe, and verified by compiling every engine file with LuaJIT afterwards.

The result lives in `/tmp/pob2-engine` (or `--engine-dir`), so later runs finish in ~5–15 s. The patcher only deletes a directory it created itself (marker file), never an arbitrary `--engine-dir`.

**Fast native what-if engine.** The optimizer never reloads the build per candidate; it uses PoB2's own cached calculator:

```lua
local calcFunc, calcBase = build.calcsTab:GetMiscCalculator(build)
```

| Pass | Mechanism |
|---|---|
| Support gems | filter `build.data.gems` with `calcLib.canGrantedEffectSupportActiveSkill(ge, activeSkill)`, mutate `sg.gemList`, `build.skillsTab:ProcessSocketGroup(sg)`, `calcFunc()`, restore — for open-socket additions and 1-for-1 swaps (plus "what do I lose if I drop this support"). |
| Unique gear | iterate slot-compatible `data.uniques` lists (`helmet`, `body`, `gloves`, `boots`, `amulet`, `ring`, `belt`, and the base-type list matching the equipped weapon/offhand), `calcFunc({ repSlotName = slot, repItem = item })`; `resDropWarning` when an elemental resistance ends below 75% (or below its current value). Uniques above your character level are skipped. |
| Rare affix priority | clone an equipped item's `item.raw`, append **one** synthetic high-tier mod, `calcFunc({ repSlotName, repItem })`. Lines PoB2 can't parse are reported as skipped instead of scoring a misleading 0. |
| Passive quick wins | `calcFunc({ addNodes = { [node] = true, … } })` for the unallocated notables/keystones ≤ 5 path points away (the whole path is added, scored per point); `calcFunc({ removeNodes = … })` for allocated notables (the node plus its dependents). The best adds are also paired with the cheapest removals and evaluated together. |
| `--apply-best` | applies the best change per round (gem / unique / respec), `build.buildFlag = true; runCallback("OnFrame")`, re-scores, and finally `build:SaveDB("code")` → zlib + base64url → importable code. |

After every pass the calculator is re-run and compared to the baseline (`integrity.ok`) to prove the mutate/restore cycles left no residue.

**PoB2 gotchas respected**

* **Item constructor.** PathOfBuilding-PoE2 needs `new("Item"):Item(rawText)`; `new("Item", rawText)` throws an extra-argument error in `Modules/Common.lua`.
* **`TotalDPS` vs `CombinedDPS`.** `TotalDPS` is sustained hit DPS; `CombinedDPS` adds DoTs/ailments, or is Average Damage *per use* when `skillData.showAverage` is set. Tables keep the `*(per use)*` tag, and `--dps-stat auto` ranks on `TotalDPS` for such skills.
* **Live vs XML.** If the build came from an older PoB2 than the local checkout, every live-vs-XML delta over 1% is surfaced in the defence table.

## Heuristics & limits

* Diagnostics thresholds (75% resistances, chaos ≥ 0 / 50, hit chance 95%, spirit ≥ 30 free, max-hit floors) are rules of thumb in [`optimizer.py`](src/pob2_workbench/optimizer.py) — edit them to taste.
* Support "additions" assume 5 support sockets (`--support-slots`); rows are tagged *needs open socket* when the skill is already full. Lineage supports are tagged.
* Unique tests use each unique's default variant and ignore trade-off context beyond resistances (e.g. life-for-spirit effects are in the numbers, but availability/price is not).
* Weapon/offhand slots are only tested when something is equipped (the base type is taken from it). Jewels, flasks and charms are not optimized.
* Results describe PoB2's model with your configured enemy/config; verify in PoB2 before spending currency.

## Repository layout

```
README.md  LICENSE  pyproject.toml
skills/                      three self-contained, ready-to-import skills
  pob2-decoder/  pob2-inspector/  pob2-workbench/   (SKILL.md + scripts/)
src/pob2_workbench/          the installable package / CLI
  codec.py xmlparse.py       decode + tolerant XML recovery
  engine.py luapatch.py      engine bootstrap + Linux LuaJIT compatibility
  lua/                       inspect.lua  optimize.lua  common.lua  probes.lua
  optimizer.py render_*.py   orchestration + Markdown reports
  cli.py mcp_server.py       entry points
tests/                       pytest suite (+ live integration tests)
tools/sync_skills.py         re-vendors the package into each skill (CI checks it)
tools/package_skills.py      builds dist/skills/*.zip
```

## Development

```bash
pip install -e ".[dev,mcp]"
pytest -m "not integration"      # fast, no LuaJIT needed
pytest                           # + live engine tests (skipped automatically without luajit/git/network)
python tools/sync_skills.py      # after editing src/ — keeps skills/*/scripts/pob2_workbench in sync
```

## Related Projects & Optional Extensions

* **[juddisjudd/pob-mcp](https://github.com/juddisjudd/pob-mcp)** – a full Path of Building MCP server with a live mutation bridge. Point its `POB_MCP_SOURCE_DIR` at the same `/tmp/pob2-engine` checkout this tool bootstraps to avoid cloning twice.
* **[HivemindOverlord/poe2-mcp](https://github.com/HivemindOverlord/poe2-mcp)** – adds PoE2 game-data lookup and ladder comparisons (`compare_to_top_players`, `find_stat_sources`, `explain_mechanic`) that complement the numbers computed here.

## Attribution

All calculations are performed by **[PathOfBuildingCommunity/PathOfBuilding-PoE2](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2)** (see its LICENSE). This project only drives that engine headlessly and does not redistribute it; the checkout is cloned at run time. Path of Exile is a trademark of Grinding Gear Games; this project is unofficial and not affiliated with GGG or the Path of Building Community.

## License

[MIT](LICENSE)
