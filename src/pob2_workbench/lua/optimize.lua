-- PoB2 headless what-if optimizer.
-- Run by pob2_workbench.engine.run_lua() from <engine>/src with:
--   POB2_XML_PATH, POB2_CONFIG, POB2_OUT_JSON, POB2_LUA_DIR set.
--
-- Every candidate is scored with PoB2's own cached calculator:
--     local calcFunc, calcBase = build.calcsTab:GetMiscCalculator(build)
-- so the DPS / EHP / mana numbers are exactly what PoB2's UI would show.
--
-- Passes (config.passes): gems, uniques, affixes, passives.
-- Gotchas respected here:
--   * items MUST be built as new("Item"):Item(rawText)  (new("Item", rawText) throws in PoB2)
--   * TotalDPS = sustained hit DPS; CombinedDPS adds DoT/ailments, or is Average Damage per
--     use when skillData.showAverage is set - the "(per use)" tag is preserved in output.

dofile("HeadlessWrapper.lua")
dofile(os.getenv("POB2_LUA_DIR") .. "/common.lua")

local cfg = W.readConfig()
local goal = cfg.goal or "balanced"
local passes = {}
for _, p in ipairs(cfg.passes or { "gems", "uniques", "affixes", "passives" }) do passes[p] = true end
local TOP = tonumber(cfg.top) or 10
local MAX_SECONDS = tonumber(cfg.maxSeconds) or 240
local NODE_MAX_PATH = tonumber(cfg.nodeMaxPath) or 5
local SUPPORT_SLOTS = tonumber(cfg.supportSlots) or 5
local ALLOW_RES_DROP = cfg.allowResDrop == true
local APPLY = cfg.apply == true
local APPLY_ROUNDS = tonumber(cfg.applyRounds) or 3
local RES_CAP = 75

W.loadBuild(W.readFile(os.getenv("POB2_XML_PATH")), "WorkbenchBuild")

local origMainGroup = build.mainSocketGroup or 1
local groupIdx = tonumber(cfg.group) or origMainGroup
if groupIdx ~= origMainGroup then
    build.mainSocketGroup = groupIdx
    W.refresh()
end

local calcFunc, calcBase = build.calcsTab:GetMiscCalculator(build)
local function reloadCalc()
    W.refresh()
    calcFunc, calcBase = build.calcsTab:GetMiscCalculator(build)
end

local baseShowAverage = W.readShowAverage()

----------------------------------------------------------------------------------------
-- Metrics & scoring
----------------------------------------------------------------------------------------

local function selectDps(out)
    local stat = cfg.dpsStat or "auto"
    local minion = type(out.Minion) == "table" and out.Minion or nil
    if stat == "full" then
        return W.num(out.FullDPS)
    end
    local total, combined = W.num(out.TotalDPS), W.num(out.CombinedDPS)
    if minion and total == 0 and combined == 0 then
        total, combined = W.num(minion.TotalDPS), W.num(minion.CombinedDPS)
    end
    if stat == "total" then return total end
    if stat == "combined" then return combined end
    -- auto: with showAverage, CombinedDPS is Average Damage per use, so rank on sustained TotalDPS
    if baseShowAverage then return total end
    return combined
end

local function metrics(out)
    local minion = type(out.Minion) == "table" and out.Minion or nil
    return {
        dps = selectDps(out),
        totalDPS = W.num(out.TotalDPS) > 0 and W.num(out.TotalDPS) or W.num(minion and minion.TotalDPS),
        combinedDPS = W.num(out.CombinedDPS) > 0 and W.num(out.CombinedDPS) or W.num(minion and minion.CombinedDPS),
        ehp = W.num(out.TotalEHP),
        mana = W.num(out.ManaCost),
        life = W.num(out.Life),
        es = W.num(out.EnergyShield),
        fire = W.num(out.FireResist),
        cold = W.num(out.ColdResist),
        lightning = W.num(out.LightningResist),
        chaos = W.num(out.ChaosResist),
    }
end

local base = metrics(calcBase)

local function pct(new, old)
    if old == 0 then
        if new == 0 then return 0 end
        return new > 0 and 100 or -100
    end
    return (new - old) / math.abs(old) * 100
end

local function scoreOf(dpsPct, ehpPct)
    if goal == "dps" then return dpsPct end
    if goal == "ehp" then return ehpPct end
    -- balanced: geometric mean of the DPS and EHP multipliers, so a trade-off is not rewarded
    local m = (1 + dpsPct / 100) * (1 + ehpPct / 100)
    if m <= 0 then return -100 end
    return (math.sqrt(m) - 1) * 100
end

local function compare(out, ref)
    ref = ref or base
    local m = metrics(out)
    local dpsPct, ehpPct = pct(m.dps, ref.dps), pct(m.ehp, ref.ehp)
    return {
        dps = m.dps, totalDPS = m.totalDPS, combinedDPS = m.combinedDPS,
        dpsPct = dpsPct, ehp = m.ehp, ehpPct = ehpPct,
        mana = m.mana, manaDelta = m.mana - ref.mana,
        score = scoreOf(dpsPct, ehpPct),
    }, m
end

local function resWarning(m, ref)
    ref = ref or base
    local parts = {}
    for _, r in ipairs({ { "Fire", "fire" }, { "Cold", "cold" }, { "Lightning", "lightning" } }) do
        local new, old = m[r[2]], ref[r[2]]
        if new < math.min(RES_CAP, old) then
            table.insert(parts, string.format("%s %d%% -> %d%%", r[1], math.floor(old + 0.5), math.floor(new + 0.5)))
        end
    end
    if #parts > 0 then return true, table.concat(parts, ", ") end
    return false, nil
end

local function sortByScore(list)
    table.sort(list, function(a, b)
        if a.score ~= b.score then return a.score > b.score end
        return (a.name or a.label or "") < (b.name or b.label or "")
    end)
end

local function topN(list, n)
    local out = {}
    for i = 1, math.min(n or TOP, #list) do out[i] = list[i] end
    return out
end

local function pass_deadline()
    return os.clock() + MAX_SECONDS
end

local safeCalc = function(override)
    local ok, out = pcall(calcFunc, override)
    if ok then return out end
    return nil, tostring(out)
end

local errorCount = 0
local function noteError(where, err)
    errorCount = errorCount + 1
    if errorCount <= 5 then
        io.stderr:write(string.format("pob2-workbench: %s failed: %s\n", where, tostring(err)))
    end
end

----------------------------------------------------------------------------------------
-- Pass 1: support gems
----------------------------------------------------------------------------------------

local function newGemInstance(gemData, quality)
    return {
        nameSpec = gemData.name,
        gemId = gemData.id,
        skillId = gemData.grantedEffectId,
        level = build.skillsTab:ProcessGemLevel(gemData),
        quality = quality or build.skillsTab.defaultGemQuality or 0,
        count = 1,
        enabled = true,
        enableGlobal1 = true,
        enableGlobal2 = true,
    }
end

local function gemPass()
    local result = { adds = {}, swaps = {}, removals = {}, candidatesTested = 0 }
    local sg = build.skillsTab.socketGroupList[groupIdx]
    if not sg then result.skipped = "no socket group " .. tostring(groupIdx); return result end
    local activeIdx = tonumber(sg.mainActiveSkill) or 1
    local activeSkill = sg.displaySkillList and sg.displaySkillList[activeIdx]
    if not activeSkill then result.skipped = "socket group has no active skill"; return result end
    result.group = groupIdx
    result.activeSkill = W.activeSkillName(sg, activeIdx)

    local existing, supportIdx = {}, {}
    for i, g in ipairs(sg.gemList) do
        existing[g.skillId or ""] = true
        if g.gemData then existing[g.gemData.grantedEffectId or ""] = true end
        if W.isSupportGem(g) then table.insert(supportIdx, i) end
    end
    result.supportCount = #supportIdx
    result.supportSlots = math.max(SUPPORT_SLOTS, #supportIdx)
    local needsOpenSocket = #supportIdx >= SUPPORT_SLOTS

    local charLevel = build.characterLevel or 1
    local candidates = {}
    for _, gemData in pairs(build.data.gems) do
        local ge = gemData.grantedEffect
        if ge and ge.support and not ge.fromItem and not ge.fromTree and not ge.legacy
            and not ge.hideFromSideBar and not existing[gemData.grantedEffectId or ""] then
            local lvl1 = ge.levels and ge.levels[1]
            local reqLevel = lvl1 and lvl1.levelRequirement or 1
            if reqLevel <= charLevel and calcLib.canGrantedEffectSupportActiveSkill(ge, activeSkill) then
                table.insert(candidates, gemData)
            end
        end
    end
    table.sort(candidates, function(a, b) return a.name < b.name end)

    local deadline = pass_deadline()
    local function restore()
        build.skillsTab:ProcessSocketGroup(sg)
    end

    -- Contribution of each current support (disable it and see what is lost)
    for _, i in ipairs(supportIdx) do
        local g = sg.gemList[i]
        local wasEnabled = g.enabled
        g.enabled = false
        build.skillsTab:ProcessSocketGroup(sg)
        local out, err = safeCalc()
        g.enabled = wasEnabled
        restore()
        if out then
            local cmp = compare(out)
            cmp.name = g.nameSpec or "?"
            cmp.kind = "remove"
            table.insert(result.removals, cmp)
        else
            noteError("support removal", err)
        end
    end
    -- removals: show how much DPS is lost, so reverse the sign convention for ranking
    table.sort(result.removals, function(a, b) return a.score < b.score end)

    for _, gemData in ipairs(candidates) do
        if os.clock() > deadline then result.truncated = true; break end
        -- Open-socket addition
        local inst = newGemInstance(gemData)
        table.insert(sg.gemList, inst)
        build.skillsTab:ProcessSocketGroup(sg)
        local out, err = safeCalc()
        table.remove(sg.gemList)
        restore()
        result.candidatesTested = result.candidatesTested + 1
        if out then
            local cmp = compare(out)
            cmp.name = gemData.name
            cmp.kind = "add"
            cmp.requiresOpenSocket = needsOpenSocket
            cmp.lineage = gemData.grantedEffect.isLineage and true or false
            cmp._apply = function()
                table.insert(sg.gemList, newGemInstance(gemData))
                build.skillsTab:ProcessSocketGroup(sg)
                build.skillsTab:AddUndoState()
            end
            table.insert(result.adds, cmp)
        else
            noteError("support add " .. tostring(gemData.name), err)
        end

        -- 1-for-1 swaps against every existing support
        for _, i in ipairs(supportIdx) do
            local old = sg.gemList[i]
            local swapInst = newGemInstance(gemData, tonumber(old.quality))
            sg.gemList[i] = swapInst
            build.skillsTab:ProcessSocketGroup(sg)
            local sout, serr = safeCalc()
            sg.gemList[i] = old
            restore()
            if sout then
                local cmp = compare(sout)
                cmp.name = gemData.name
                cmp.replaces = old.nameSpec or "?"
                cmp.kind = "swap"
                cmp._apply = function()
                    sg.gemList[i] = newGemInstance(gemData, tonumber(old.quality))
                    build.skillsTab:ProcessSocketGroup(sg)
                    build.skillsTab:AddUndoState()
                end
                table.insert(result.swaps, cmp)
            else
                noteError("support swap " .. tostring(gemData.name), serr)
            end
        end
    end

    sortByScore(result.adds)
    sortByScore(result.swaps)
    return result
end

----------------------------------------------------------------------------------------
-- Pass 2: unique gear
----------------------------------------------------------------------------------------

local ARMOUR_SLOT_KEYS = {
    ["Helmet"] = "helmet", ["Body Armour"] = "body", ["Gloves"] = "gloves", ["Boots"] = "boots",
    ["Amulet"] = "amulet", ["Ring 1"] = "ring", ["Ring 2"] = "ring", ["Belt"] = "belt",
}
local WEAPON_KEYS = {
    "axe", "bow", "claw", "crossbow", "dagger", "flail", "focus", "mace", "quiver",
    "sceptre", "shield", "spear", "staff", "sword", "talisman", "wand",
}
local UNIQUE_SLOTS = { "Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Belt" }

local parsedUniques = {}
local function parsedUniquesFor(key)
    if parsedUniques[key] then return parsedUniques[key] end
    local list = {}
    for _, raw in ipairs(build.data.uniques[key] or {}) do
        local ok, item = pcall(function() return new("Item"):Item(raw, "UNIQUE", true) end)
        if ok and item and item.base then
            table.insert(list, item)
        end
    end
    parsedUniques[key] = list
    return list
end

local function equippedItem(slotName)
    local slot = build.itemsTab.slots[slotName]
    if not slot then return nil end
    return build.itemsTab.items[slot.selItemId]
end

local function itemLevelReq(item)
    return item.requirements and tonumber(item.requirements.level) or 0
end

local function setSlotItem(slotName, item)
    local slot = build.itemsTab.slots[slotName]
    build.itemsTab:AddItem(item, true)
    slot:SetSelItemId(item.id)
    build.itemsTab:PopulateSlots()
    build.itemsTab:AddUndoState()
end

local function uniquePass()
    local result = { slots = {}, candidatesTested = 0 }
    local deadline = pass_deadline()
    local charLevel = build.characterLevel or 1
    local all = {}

    for _, slotName in ipairs(UNIQUE_SLOTS) do
        local equipped = equippedItem(slotName)
        local pool = {}
        local key = ARMOUR_SLOT_KEYS[slotName]
        if key then
            pool = parsedUniquesFor(key)
        elseif equipped and equipped.base then
            -- weapons / offhands: same base type as what is equipped now
            for _, k in ipairs(WEAPON_KEYS) do
                for _, item in ipairs(parsedUniquesFor(k)) do
                    if item.base.type == equipped.base.type then table.insert(pool, item) end
                end
            end
        end
        local slotResult = {
            slot = slotName,
            equipped = equipped and (equipped.name or equipped.baseName) or nil,
            equippedRarity = equipped and equipped.rarity or nil,
            candidates = {},
        }
        for _, cand in ipairs(pool) do
            if os.clock() > deadline then result.truncated = true; break end
            local sameAsEquipped = equipped and equipped.name == cand.name
            if not sameAsEquipped and itemLevelReq(cand) <= charLevel
                and build.itemsTab:IsItemValidForSlot(cand, slotName) then
                local out, err = safeCalc({ repSlotName = slotName, repItem = cand })
                result.candidatesTested = result.candidatesTested + 1
                if out then
                    local cmp, m = compare(out)
                    local warn, detail = resWarning(m)
                    cmp.name = cand.name
                    cmp.base = cand.baseName
                    cmp.slot = slotName
                    cmp.replaces = slotResult.equipped
                    cmp.levelReq = itemLevelReq(cand)
                    cmp.resDropWarning = warn
                    cmp.resDetail = detail
                    cmp.fire, cmp.cold, cmp.lightning, cmp.chaos = m.fire, m.cold, m.lightning, m.chaos
                    cmp._apply = function() setSlotItem(slotName, new("Item"):Item(cand.raw, "UNIQUE", true)) end
                    table.insert(slotResult.candidates, cmp)
                    table.insert(all, cmp)
                else
                    noteError("unique " .. tostring(cand.name), err)
                end
            end
        end
        sortByScore(slotResult.candidates)
        slotResult.candidates = topN(slotResult.candidates, 5)
        table.insert(result.slots, slotResult)
    end
    sortByScore(all)
    result.top = topN(all, TOP)
    local byDps, byEhp = {}, {}
    for _, c in ipairs(all) do table.insert(byDps, c); table.insert(byEhp, c) end
    table.sort(byDps, function(a, b) return a.dpsPct > b.dpsPct end)
    table.sort(byEhp, function(a, b) return a.ehpPct > b.ehpPct end)
    result.topDps = topN(byDps, TOP)
    result.topEhp = topN(byEhp, TOP)
    result._all = all
    return result
end

----------------------------------------------------------------------------------------
-- Pass 3: rare affix priority (sensitivity probes)
----------------------------------------------------------------------------------------

local PROBE_SLOTS = { "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Belt" }

local function loadProbes()
    if type(cfg.probes) == "table" and #cfg.probes > 0 then return cfg.probes end
    return dofile(os.getenv("POB2_LUA_DIR") .. "/probes.lua")
end

-- Did PoB2 turn the appended line into real mods? (a line it cannot parse silently scores 0)
local function probeParsed(item, line)
    for _, list in ipairs({ item.explicitModLines or {}, item.implicitModLines or {} }) do
        for _, ml in ipairs(list) do
            if ml.line and ml.line:find(line, 1, true) and not (ml.extra and #ml.modList == 0) then
                return ml.modList and #ml.modList > 0
            end
        end
    end
    return false
end

local function affixPass()
    local result = { probes = {}, slotsTested = {}, unparsed = {} }
    local deadline = pass_deadline()
    local probes = loadProbes()
    local equippedSlots = {}
    for _, slotName in ipairs(PROBE_SLOTS) do
        local it = equippedItem(slotName)
        if it and it.raw and it.rarity ~= "UNIQUE" then
            table.insert(equippedSlots, slotName)
        end
    end
    result.slotsTested = equippedSlots

    for _, probe in ipairs(probes) do
        local entry = { id = probe.id, label = probe.label, line = probe.line, perSlot = {} }
        local unparsed = false
        for _, slotName in ipairs(equippedSlots) do
            if os.clock() > deadline then result.truncated = true; break end
            local equipped = equippedItem(slotName)
            local raw = equipped.raw
            if not raw:match("\n$") then raw = raw .. "\n" end
            local ok, cand = pcall(function() return new("Item"):Item(raw .. probe.line, equipped.rarity) end)
            if ok and cand and cand.base then
                if not probeParsed(cand, probe.line) then
                    unparsed = true
                    break
                end
                local out, err = safeCalc({ repSlotName = slotName, repItem = cand })
                if out then
                    local cmp = compare(out)
                    cmp.slot = slotName
                    table.insert(entry.perSlot, cmp)
                else
                    noteError("affix probe " .. tostring(probe.id), err)
                end
            end
        end
        if unparsed then
            table.insert(result.unparsed, probe.line)
        elseif #entry.perSlot > 0 then
            sortByScore(entry.perSlot)
            entry.best = entry.perSlot[1]
            entry.score = entry.best.score
            entry.dpsPct = entry.best.dpsPct
            entry.ehpPct = entry.best.ehpPct
            table.insert(result.probes, entry)
        end
    end
    table.sort(result.probes, function(a, b) return a.score > b.score end)
    return result
end

----------------------------------------------------------------------------------------
-- Pass 4: passive notables / keystones
----------------------------------------------------------------------------------------

local function isCandidateNode(node)
    return (node.type == "Notable" or node.type == "Keystone")
        and node.dn and not node.ascendancyName and not node.isMultipleChoiceOption
end

local function nodeSet(list)
    local set = {}
    for _, n in pairs(list or {}) do set[n] = true end
    return set
end

local function describeNode(node)
    local mods = {}
    for _, line in ipairs(node.sd or {}) do table.insert(mods, line) end
    return table.concat(mods, "; ")
end

local function passivePass()
    local result = { adds = {}, removals = {}, swaps = {}, candidatesTested = 0 }
    local deadline = pass_deadline()
    local grantedPassives = build.calcsTab.mainEnv and build.calcsTab.mainEnv.grantedPassives or {}

    for id, node in pairs(build.spec.nodes) do
        if os.clock() > deadline then result.truncated = true; break end
        if isCandidateNode(node) and not node.alloc and node.path and (node.pathDist or 1000) <= NODE_MAX_PATH
            and not grantedPassives[id] and #(node.intuitiveLeapLikesAffecting or {}) == 0 then
            local points = #node.path
            local out, err = safeCalc({ addNodes = nodeSet(node.path) })
            result.candidatesTested = result.candidatesTested + 1
            if out then
                local cmp = compare(out)
                cmp.name = node.dn
                cmp.nodeId = id
                cmp.type = node.type
                cmp.points = points
                cmp.scorePerPoint = cmp.score / math.max(points, 1)
                cmp.dpsPctPerPoint = cmp.dpsPct / math.max(points, 1)
                cmp.ehpPctPerPoint = cmp.ehpPct / math.max(points, 1)
                cmp.mods = describeNode(node)
                cmp._node = node
                cmp._apply = function() build.spec:AllocNode(node); build.spec:AddUndoState() end
                table.insert(result.adds, cmp)
            else
                noteError("node add " .. tostring(node.dn), err)
            end
        end
    end
    table.sort(result.adds, function(a, b)
        if a.scorePerPoint ~= b.scorePerPoint then return a.scorePerPoint > b.scorePerPoint end
        return a.name < b.name
    end)

    for id, node in pairs(build.spec.allocNodes) do
        if os.clock() > deadline then result.truncated = true; break end
        if isCandidateNode(node) and node.alloc and node.depends and not grantedPassives[id] then
            local points = #node.depends
            local out, err = safeCalc({ removeNodes = nodeSet(node.depends) })
            result.candidatesTested = result.candidatesTested + 1
            if out then
                local cmp = compare(out)
                cmp.name = node.dn
                cmp.nodeId = id
                cmp.type = node.type
                cmp.points = points
                cmp.scorePerPoint = cmp.score / math.max(points, 1)
                cmp.mods = describeNode(node)
                cmp._node = node
                cmp._removeSet = nodeSet(node.depends)
                cmp._apply = function() build.spec:DeallocNode(node); build.spec:AddUndoState() end
                table.insert(result.removals, cmp)
            else
                noteError("node remove " .. tostring(node.dn), err)
            end
        end
    end
    -- lowest impact first: score closest to (or above) zero is the cheapest respec
    table.sort(result.removals, function(a, b)
        if a.score ~= b.score then return a.score > b.score end
        return a.name < b.name
    end)

    -- Respec swaps: best adds against cheapest removals, evaluated together exactly
    for ai = 1, math.min(5, #result.adds) do
        local add = result.adds[ai]
        for ri = 1, math.min(6, #result.removals) do
            local rem = result.removals[ri]
            if rem.points >= add.points and not (rem._removeSet[add._node]) then
                local addSet = nodeSet(add._node.path)
                local out, err = safeCalc({ addNodes = addSet, removeNodes = rem._removeSet })
                if out then
                    local cmp = compare(out)
                    cmp.name = add.name
                    cmp.replaces = rem.name
                    cmp.points = add.points
                    cmp.freedPoints = rem.points
                    cmp._add, cmp._rem = add, rem
                    cmp._apply = function()
                        build.spec:DeallocNode(rem._node)
                        build.spec:AllocNode(add._node)
                        build.spec:AddUndoState()
                    end
                    table.insert(result.swaps, cmp)
                else
                    noteError("respec swap", err)
                end
            end
        end
    end
    sortByScore(result.swaps)
    return result
end

----------------------------------------------------------------------------------------
-- Run passes
----------------------------------------------------------------------------------------

local function stripPrivate(v)
    if type(v) ~= "table" then
        if type(v) == "function" then return nil end
        return v
    end
    local out = {}
    for k, val in pairs(v) do
        if not (type(k) == "string" and k:sub(1, 1) == "_") and type(val) ~= "function" then
            out[k] = stripPrivate(val)
        end
    end
    return out
end

local started = os.clock()
local results = {}
local timings = {}
local function timed(name, fn)
    local t0 = os.clock()
    local ok, res = pcall(fn)
    timings[name] = os.clock() - t0
    if ok then
        results[name] = res
    else
        results[name] = { error = tostring(res) }
        io.stderr:write("pob2-workbench: pass '" .. name .. "' failed: " .. tostring(res) .. "\n")
    end
    return results[name]
end

local gemRes = passes.gems and timed("gems", gemPass) or nil
local uniqueRes = passes.uniques and timed("uniques", uniquePass) or nil
local affixRes = passes.affixes and timed("affixes", affixPass) or nil
local passiveRes = passes.passives and timed("passives", passivePass) or nil

-- Integrity check: after every mutate/restore cycle the calculator must reproduce the baseline.
local verify = metrics(calcFunc())
local integrity = {
    ok = math.abs(verify.dps - base.dps) < 1e-6 * math.max(1, math.abs(base.dps))
        and math.abs(verify.ehp - base.ehp) < 1e-6 * math.max(1, math.abs(base.ehp)),
    baselineDps = base.dps, afterDps = verify.dps, baselineEhp = base.ehp, afterEhp = verify.ehp,
}

----------------------------------------------------------------------------------------
-- Apply winning changes (greedy, re-verified each round) and export a PoB2 build
----------------------------------------------------------------------------------------

local applied, exportedXml
if APPLY then
    applied = { before = base, rounds = {} }
    for round = 1, APPLY_ROUNDS do
        local current = metrics(calcBase)
        local best, bestKind
        local function consider(list, kind, filter)
            for _, c in ipairs(list or {}) do
                if c._apply and c.score > 0.05 and (not filter or filter(c)) then
                    if not best or c.score > best.score then best, bestKind = c, kind end
                end
            end
        end
        if round == 1 then
            consider(gemRes and gemRes.swaps, "support swap")
            consider(gemRes and gemRes.adds, "support add", function(c) return not c.requiresOpenSocket end)
            consider(uniqueRes and uniqueRes._all, "unique gear", function(c)
                return ALLOW_RES_DROP or not c.resDropWarning
            end)
            consider(passiveRes and passiveRes.swaps, "passive respec")
        else
            -- re-run the passes against the updated build so interacting changes are re-scored
            local g2 = passes.gems and gemPass() or nil
            local u2 = passes.uniques and uniquePass() or nil
            local p2 = passes.passives and passivePass() or nil
            consider(g2 and g2.swaps, "support swap")
            consider(g2 and g2.adds, "support add", function(c) return not c.requiresOpenSocket end)
            consider(u2 and u2._all, "unique gear", function(c)
                return ALLOW_RES_DROP or not c.resDropWarning
            end)
            consider(p2 and p2.swaps, "passive respec")
        end
        if not best then break end
        local ok, err = pcall(best._apply)
        if not ok then
            noteError("apply " .. tostring(best.name), err)
            break
        end
        reloadCalc()
        local after = metrics(calcBase)
        local desc = best.name
        if best.replaces then desc = desc .. " (replacing " .. best.replaces .. ")" end
        if best.slot then desc = desc .. " in " .. best.slot end
        table.insert(applied.rounds, {
            round = round, kind = bestKind, change = desc,
            dpsPct = pct(after.dps, current.dps), ehpPct = pct(after.ehp, current.ehp),
            predictedScore = best.score,
        })
    end
    reloadCalc()
    applied.after = metrics(calcBase)
    applied.dpsPct = pct(applied.after.dps, base.dps)
    applied.ehpPct = pct(applied.after.ehp, base.ehp)
    applied.afterMain = W.scalarCopy(build.calcsTab.mainOutput)
    W.refresh()
    exportedXml = build:SaveDB("code")
end

if uniqueRes then uniqueRes._all = nil end

W.writeOut(stripPrivate({
    engine = "PathOfBuilding-PoE2 (headless LuaJIT)",
    engineVersion = os.getenv("POB2_ENGINE_VERSION") or "",
    goal = goal,
    dpsStat = cfg.dpsStat or "auto",
    rankedOn = baseShowAverage and (cfg.dpsStat or "auto") == "auto" and "TotalDPS (skill uses showAverage)"
        or (cfg.dpsStat == "full" and "FullDPS")
        or (cfg.dpsStat == "total" and "TotalDPS")
        or "CombinedDPS",
    showAverage = baseShowAverage,
    characterLevel = build.characterLevel or 0,
    group = groupIdx,
    baseline = base,
    baseOutput = W.scalarCopy(calcBase),
    gems = gemRes,
    uniques = uniqueRes,
    affixes = affixRes,
    passives = passiveRes,
    applied = applied,
    exportedXml = exportedXml,
    integrity = integrity,
    errors = errorCount,
    timings = timings,
    totalSeconds = os.clock() - started,
}))
