-- Shared helpers for the pob2-workbench headless runners.
-- Loaded with dofile() AFTER HeadlessWrapper.lua, so `build`, `runCallback` and
-- `loadBuildFromXML` already exist. Everything lives in the global table `W`.

W = {}

local dkjson = require("dkjson")
W.json = dkjson

function W.fail(msg)
    io.stderr:write("pob2-workbench: " .. tostring(msg) .. "\n")
    os.exit(1)
end

function W.readFile(path)
    local fh, err = io.open(path, "rb")
    if not fh then W.fail("cannot open " .. tostring(path) .. ": " .. tostring(err)) end
    local text = fh:read("*a")
    fh:close()
    return text
end

function W.readConfig()
    local path = os.getenv("POB2_CONFIG")
    if not path then return {} end
    local cfg = dkjson.decode(W.readFile(path))
    return type(cfg) == "table" and cfg or {}
end

function W.writeOut(payload)
    local outPath = os.getenv("POB2_OUT_JSON")
    if not outPath then W.fail("POB2_OUT_JSON is required") end
    local fh, err = io.open(outPath, "wb")
    if not fh then W.fail("cannot write " .. tostring(outPath) .. ": " .. tostring(err)) end
    fh:write(dkjson.encode(payload, { indent = false }))
    fh:close()
end

function W.num(v)
    if type(v) == "number" and v == v and v ~= math.huge and v ~= -math.huge then
        return v
    end
    return 0
end

function W.scalarCopy(tbl)
    local out = {}
    if type(tbl) ~= "table" then return out end
    for k, v in pairs(tbl) do
        local tv = type(v)
        if tv == "number" then
            if v == v and v ~= math.huge and v ~= -math.huge then
                out[k] = v
            end
        elseif tv == "string" or tv == "boolean" then
            out[k] = v
        end
    end
    return out
end

-- Re-run PoB2's build pass so build.calcsTab.mainOutput reflects current state.
function W.refresh()
    build.buildFlag = true
    runCallback("OnFrame")
end

function W.loadBuild(xmlText, name)
    loadBuildFromXML(xmlText, name or "WorkbenchBuild")
    -- A couple of frames let PoB2 finish deferred initialisation (tree, items, calcs).
    runCallback("OnFrame")
    runCallback("OnFrame")
end

-- PoB2 only sets skillData.showAverage on the main skill of the last full calc pass.
function W.readShowAverage()
    local sk = build.calcsTab and build.calcsTab.mainEnv and build.calcsTab.mainEnv.player
        and build.calcsTab.mainEnv.player.mainSkill
    return (sk and sk.skillData and sk.skillData.showAverage) and true or false
end

-- TotalDPS = sustained hit DPS. CombinedDPS = hit + DoT/ailments (or Average Damage per
-- use when skillData.showAverage is set).
function W.collectSkillMetrics(o)
    local minionTotal = (type(o.Minion) == "table") and W.num(o.Minion.TotalDPS) or 0
    local minionCombined = (type(o.Minion) == "table") and W.num(o.Minion.CombinedDPS) or 0
    return {
        totalDPS = W.num(o.TotalDPS),
        combinedDPS = W.num(o.CombinedDPS),
        totalDotDPS = W.num(o.TotalDotDPS),
        igniteDPS = W.num(o.IgniteDPS),
        bleedDPS = W.num(o.BleedDPS),
        poisonDPS = W.num(o.TotalPoisonDPS),
        averageDamage = W.num(o.AverageDamage),
        averageBurstDamage = W.num(o.AverageBurstDamage),
        speed = W.num(o.Speed),
        critChance = W.num(o.CritChance),
        critMultiplier = W.num(o.CritMultiplier),
        hitChance = W.num(o.HitChance),
        manaCost = W.num(o.ManaCost),
        manaPerSec = W.num(o.ManaPerSecondCost),
        cooldown = W.num(o.SkillCooldown),
        aoeRadius = W.num(o.AreaOfEffectRadiusMetres),
        minionTotalDPS = minionTotal,
        minionCombinedDPS = minionCombined,
        showAverage = W.readShowAverage(),
    }
end

function W.isSupportGem(g)
    if g.gemData and g.gemData.grantedEffect and g.gemData.grantedEffect.support then
        return true
    end
    return (tostring(g.gemId or ""):find("Support") or tostring(g.skillId or ""):find("Support")) and true or false
end

function W.activeSkillName(sg, activeIdx)
    local name = ""
    if sg.displaySkillList and sg.displaySkillList[activeIdx] then
        local ask = sg.displaySkillList[activeIdx]
        if ask.activeEffect and ask.activeEffect.grantedEffect then
            name = ask.activeEffect.grantedEffect.name or ""
        end
    end
    if name == "" and sg.gemList then
        for _, g in ipairs(sg.gemList) do
            if not W.isSupportGem(g) then
                name = g.nameSpec or g.skillId or ""
                if name ~= "" then break end
            end
        end
    end
    if name == "" then name = sg.displayLabel or sg.label or "(empty)" end
    return name
end

function W.gemSummary(sg)
    local gems = {}
    for _, g in ipairs(sg.gemList or {}) do
        table.insert(gems, {
            name = g.nameSpec or (g.gemData and g.gemData.name) or g.skillId or "",
            level = tonumber(g.level) or 0,
            quality = tonumber(g.quality) or 0,
            enabled = g.enabled ~= false,
            isSupport = W.isSupportGem(g),
        })
    end
    return gems
end
