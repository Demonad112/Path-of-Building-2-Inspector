-- Default synthetic single-mod probes for the "rare affix priority" pass.
-- Each probe is appended as ONE extra explicit mod line to a clone of an equipped
-- rare/magic item's raw text, so the PoB2 delta isolates that affix's value.
-- Lines that PoB2's ModParser cannot parse are detected at runtime and reported as
-- "unparsed" instead of silently scoring 0.
return {
    { id = "life",        label = "+100 Maximum Life",                line = "+100 to maximum Life" },
    { id = "es",          label = "+120 Maximum Energy Shield",       line = "+120 to maximum Energy Shield" },
    { id = "chaos_res",   label = "+30% Chaos Resistance",            line = "+30% to Chaos Resistance" },
    { id = "all_res",     label = "+30% All Elemental Resistances",   line = "+30% to all Elemental Resistances" },
    { id = "armour",      label = "+400 Armour",                      line = "+400 to Armour" },
    { id = "evasion",     label = "+400 Evasion Rating",              line = "+400 to Evasion Rating" },
    { id = "attack_speed", label = "15% Increased Attack Speed",      line = "15% increased Attack Speed" },
    { id = "cast_speed",  label = "15% Increased Cast Speed",         line = "15% increased Cast Speed" },
    { id = "crit_chance", label = "30% Increased Critical Hit Chance", line = "30% increased Critical Hit Chance" },
    { id = "crit_bonus",  label = "+30% Critical Damage Bonus",       line = "+30% to Critical Damage Bonus" },
    { id = "flat_phys",   label = "Adds 15-25 Physical to Attacks",   line = "Adds 15 to 25 Physical Damage to Attacks" },
    { id = "flat_fire",   label = "Adds 20-35 Fire to Attacks",       line = "Adds 20 to 35 Fire Damage to Attacks" },
    { id = "ele_damage",  label = "40% Increased Elemental Damage",   line = "40% increased Elemental Damage" },
    { id = "spell_damage", label = "40% Increased Spell Damage",      line = "40% increased Spell Damage" },
    { id = "gem_levels",  label = "+2 Level of all Skill Gems",       line = "+2 to Level of all Skills" },
}
