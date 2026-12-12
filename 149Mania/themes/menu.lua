-- Called by the native title menu's GameCommands once per player. Both
-- modes use StepMania's music wheel, stage intro, gameplay and evaluation.
function LoadModule149(name)
    return dofile("/Themes/default/149/"..name..".lua")
end

local function mode(robot)
    local settings = LoadModule149("settings")
    PREFSMAN:SetPreference("Center1Player",true)
    ManiaSelect(robot,settings.lookaheadMs,settings.sensorLifetimeMs,unpack(settings.owners))
end

function ManiaRobot(pn)
    if pn == 0 then mode(true) end
end

function ManiaKeyboard(pn)
    if pn == 0 then mode(false) end
end
