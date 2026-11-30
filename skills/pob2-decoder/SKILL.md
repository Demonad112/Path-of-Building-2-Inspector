---
name: pob2-decoder
description: Decode Path of Building 2 (PoB2) build codes or exported .txt files into full character stats, items, skills/gem links, damage (DPS, crit, hit), and defences (life, ES, evasion, armour, resistances, EHP, max hits). Use whenever the user pastes a PoB2 build code, uploads a PoB2 .txt file, or asks to decode, inspect, analyze, or summarize a Path of Building 2 build.
---
# PoB2 Decoder

Decode Path of Building 2 (PoB2) base64url+zlib share codes into a complete, readable breakdown of character stats, damage, defences, skills/gem links, and items.

## When to Use

- The user pastes a Path of Building 2 share code directly in chat.
- The user attaches or references a `.txt` file containing a PoB2 code.
- The user asks to decode, inspect, compare, or summarize a PoB2 build's stats, DPS, defences, skills, or gear.

## Workflow

1. Obtain the PoB2 code from either the attached file path (in `user_uploaded_files/`) or the pasted string in the prompt. If pasted inline, write it to a temporary file or pipe it via stdin rather than passing a massive string as a CLI argument.
2. Run the bundled decoder script `scripts/decode_pob2.py` using `execute_bash`:
   - From a file: `python3 <skill_dir>/scripts/decode_pob2.py --file "<path_to_code.txt>"`
   - From stdin: `python3 <skill_dir>/scripts/decode_pob2.py --file - << 'EOF'`
   - Add `--format json` when you need structured data for further comparison or calculations.
3. Review any `[Warning]` banner in the script output (for example, if the input code was truncated). Surface any truncation or missing-section warning honestly to the user.
4. Present the decoded output clearly in full:
   - **Character Stats:** Level, Class/Ascendancy, Str/Dex/Int (and requirements), Spirit (total/unreserved), Movement Speed, Charges, Active Buffs/Curses.
   - **Damage & Offense:** Full DPS, Main Skill Combined DPS, Average Hit, Attack/Cast Speed, Crit Chance & Multiplier, Accuracy/Hit Chance, Resource Costs, and Full DPS Skill Breakdown.
   - **Defences & Survivability:** Total EHP, Life/ES/Mana (total, unreserved, regen, leech), Evasion & Deflection, Armour & Phys DR, Block, Resistances (with OverCap), and Max Hit Taken (Phys, Fire, Cold, Lightning, Chaos).
   - **Skills & Gem Links:** All skill groups with main/FullDPS/slot tags and every active + support gem with level and quality.
   - **Items:** All equipped and socketed items with slot mappings, rarity, base type, item level, and full mod lists.

## Gotchas

- **Truncated codes:** If a pasted or exported `.txt` code is cut off mid-stream, `zlib.decompress()` fails with `Error -5`. The bundled script automatically falls back to `zlib.decompressobj()` and tolerant XML section recovery, so always use the script rather than a naive one-liner.
- **No external PoB2 calculations:** The decoder extracts the exact pre-computed stats stored inside the PoB2 XML (`<PlayerStat>`, `<FullDPSSkill>`). Do not invent or recalculate missing stats if a section was truncated.
- **Large outputs:** For builds with many items and skill groups, return the full decoded breakdown cleanly using structured Markdown tables and sections without omitting items or skill groups unless the user asks for a summary.
