-- PoB2 headless per-skill, sub-skill and build inspector.
-- Run by pob2_workbench.engine.run_lua() from <engine>/src with:
--   POB2_XML_PATH, POB2_CONFIG, POB2_OUT_JSON, POB2_LUA_DIR set.
-- Evaluates EVERY socket group and every damaging sub-skill in displaySkillList,
-- because PoB2 XML only caches <PlayerStat> values for the active mainSocketGroup.

dofile("HeadlessWrapper.lua")
dofile(os.getenv("POB2_LUA_DIR") .. "/common.lua")

W.loadBuild(W.readFile(os.getenv("POB2_XML_PATH")), "InspectedBuild")

local num = W.num
local scalarCopy = W.scalarCopy
local collectSkillMetrics = W.collectSkillMetrics

local origMainGroup = build.mainSocketGroup or 1
local mainOutput = scalarCopy(build.calcsTab and build.calcsTab.mainOutput)

-- Collect passive tree keystones, notables, and node counts
local treeInfo = {
    treeVersion = build.spec and build.spec.treeVersion or "",
    className = build.spec and build.spec.curClassName or "",
    ascendClassName = build.spec and build.spec.curAscendClassName or "",
    totalNodes = 0,
    ascendancyNodes = 0,
    jewelSockets = 0,
    weaponSet1Nodes = 0,
    weaponSet2Nodes = 0,
    keystones = {},
    notables = {},
}

if build.spec and build.spec.allocNodes then
    for _, node in pairs(build.spec.allocNodes) do
        if type(node) == "table" and node.type ~= "ClassStart" and node.type ~= "AscendClassStart" then
            if node.ascendancyName then
                treeInfo.ascendancyNodes = treeInfo.ascendancyNodes + 1
            else
                treeInfo.totalNodes = treeInfo.totalNodes + 1
            end
            if node.type == "Keystone" and node.dn then
                table.insert(treeInfo.keystones, node.dn)
            elseif node.type == "Notable" and node.dn then
                table.insert(treeInfo.notables, node.dn)
            elseif node.type == "Socket" then
                treeInfo.jewelSockets = treeInfo.jewelSockets + 1
            end
        end
    end
    table.sort(treeInfo.keystones)
    table.sort(treeInfo.notables)
end

if build.spec and type(build.spec.weaponSetNodes) == "table" then
    for setIdx, nodeMap in pairs(build.spec.weaponSetNodes) do
        if type(nodeMap) == "table" then
            local c = 0
            for _ in pairs(nodeMap) do c = c + 1 end
            if setIdx == 1 then treeInfo.weaponSet1Nodes = c
            elseif setIdx == 2 then treeInfo.weaponSet2Nodes = c end
        end
    end
end

-- Evaluate every socket group and any secondary active sub-skills live
local groups = {}
local socketGroups = (build.skillsTab and build.skillsTab.socketGroupList) or {}
for idx, sg in ipairs(socketGroups) do
    build.mainSocketGroup = idx
    local origActive = sg.mainActiveSkill
    local activeIdx = tonumber(origActive) or 1
    build.buildFlag = true
    runCallback("OnFrame")

    local o = (build.calcsTab and build.calcsTab.mainOutput) or {}
    local activeName = W.activeSkillName(sg, activeIdx)

    local primaryMetrics = collectSkillMetrics(o)

    -- Evaluate secondary active sub-skills in displaySkillList (e.g. Charged Shockwave, Projectile)
    local subSkills = {}
    if sg.displaySkillList and #sg.displaySkillList > 1 then
        for aIdx, ask in ipairs(sg.displaySkillList) do
            if aIdx ~= activeIdx then
                sg.mainActiveSkill = aIdx
                build.buildFlag = true
                runCallback("OnFrame")
                local so = (build.calcsTab and build.calcsTab.mainOutput) or {}
                local sName = ""
                if ask.activeEffect and ask.activeEffect.grantedEffect then
                    sName = ask.activeEffect.grantedEffect.name or ""
                end
                if sName == "" then sName = "Sub-skill " .. tostring(aIdx) end
                local sm = collectSkillMetrics(so)
                sm.activeIdx = aIdx
                sm.name = sName
                table.insert(subSkills, sm)
            end
        end
        sg.mainActiveSkill = origActive
        build.buildFlag = true
        runCallback("OnFrame")
    end

    local gems = W.gemSummary(sg)

    table.insert(groups, {
        group = idx,
        activeIdx = activeIdx,
        activeSkill = activeName,
        label = sg.label or "",
        slot = sg.slot or "",
        source = sg.source or "",
        enabled = sg.enabled ~= false,
        includeInFullDPS = sg.includeInFullDPS == true,
        isMain = (idx == origMainGroup),
        totalDPS = primaryMetrics.totalDPS,
        combinedDPS = primaryMetrics.combinedDPS,
        totalDotDPS = primaryMetrics.totalDotDPS,
        igniteDPS = primaryMetrics.igniteDPS,
        bleedDPS = primaryMetrics.bleedDPS,
        poisonDPS = primaryMetrics.poisonDPS,
        averageDamage = primaryMetrics.averageDamage,
        averageBurstDamage = primaryMetrics.averageBurstDamage,
        speed = primaryMetrics.speed,
        critChance = primaryMetrics.critChance,
        critMultiplier = primaryMetrics.critMultiplier,
        hitChance = primaryMetrics.hitChance,
        manaCost = primaryMetrics.manaCost,
        manaPerSec = primaryMetrics.manaPerSec,
        cooldown = primaryMetrics.cooldown,
        aoeRadius = primaryMetrics.aoeRadius,
        minionTotalDPS = primaryMetrics.minionTotalDPS,
        minionCombinedDPS = primaryMetrics.minionCombinedDPS,
        showAverage = primaryMetrics.showAverage,
        subSkills = subSkills,
        gems = gems,
    })
end

-- Restore original main group
build.mainSocketGroup = origMainGroup
build.buildFlag = true
runCallback("OnFrame")

local payload = {
    engine = "PathOfBuilding-PoE2 (headless LuaJIT)",
    engineVersion = os.getenv("POB2_ENGINE_VERSION") or "",
    characterLevel = build.characterLevel or 0,
    mainSocketGroup = origMainGroup,
    mainOutput = mainOutput,
    tree = treeInfo,
    groups = groups,
}

W.writeOut(payload)
