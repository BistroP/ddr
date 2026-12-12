-- Only the four dance-single lanes use the showcase artwork. StepMania
-- positions each actor frame, including any scroll and speed modifiers.
local skin = ...
local fallback = skin.Load
local angles = {Left=-90, Down=180, Up=0, Right=90}
local ink = {note="#EEC36B", receptor="#557087", hit="#FFFBF0"}

local function flash(self)
    self:stoptweening():diffusealpha(1):sleep(.08):decelerate(.20):diffusealpha(0)
end

function skin.Load()
    local angle = angles[Var("Button")]
    local part = Var("Element")
    if not angle or Var("SpriteOnly") then return fallback() end

    local function sprite(file, tint)
        return Def.Sprite{
            Texture="/Themes/default/149/"..file..".png",
            InitCommand=function(self)
                self:rotationz(angle):zoomto(54,54):diffuse(color(tint))
            end
        }
    end

    if part=="Tap Note" then
        return Def.ActorFrame{sprite("arrow",ink.note)}
    elseif part=="Receptor" then
        return Def.ActorFrame{
            sprite("receptor",ink.receptor) .. {
                PressCommand=function(self) self:stoptweening():diffuse(color(ink.hit)) end,
                LiftCommand=function(self) self:linear(.10):diffuse(color(ink.receptor)) end
            }
        }
    elseif part=="Explosion" then
        -- The engine sends a W1–W5 command to the judged column on a hit.
        -- A key press alone only lights the outline.
        return Def.ActorFrame{
            sprite("arrow",ink.hit) .. {
                InitCommand=function(self) self:diffusealpha(0) end,
                W1Command=flash, W2Command=flash, W3Command=flash,
                W4Command=flash, W5Command=flash
            }
        }
    end
    return fallback()
end

return skin
