-- Quiet fades for game transitions. Retain the native Ready and Go cues.
local ui = LoadModule149("widgets")
local function transition(phase)
    if phase=="in" or phase=="out" then
        local fadeIn = phase=="in"
        return Def.Quad{
            InitCommand=function(self)
                self:Center():zoomto(SCREEN_WIDTH,SCREEN_HEIGHT):diffuse(color(ui.navy)):diffusealpha(fadeIn and 1 or 0)
            end,
            StartTransitioningCommand=function(self)
                self:linear(.22):diffusealpha(fadeIn and 0 or 1)
            end
        }
    end
    local x = SCREEN_CENTER_X
    return LoadFont("_ddr display") .. {
        Text=phase,InitCommand=function(self)
            self:xy(x,330):diffuse(color(ui.gold)):shadowlength(0):diffusealpha(0)
        end,
        StartTransitioningCommand=function(self)
            self:zoom(.65):decelerate(.18):zoom(.8):diffusealpha(1):sleep(.58):linear(.18):diffusealpha(0)
        end
    }
end
return transition
