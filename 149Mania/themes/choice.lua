local ui = LoadModule149("widgets")
local t = Def.ActorFrame{}
ui.text(t,"Label",Var("GameCommand"):GetText(),0,0,43,ui.white,530,.5,true)
ui.box(t,0,33,64,4,ui.gold,"Underline")
local function focus(self,active)
    self:GetChild("Underline"):stoptweening():decelerate(.12):zoomx(active and 64 or 0)
    self:GetChild("Label"):stoptweening():decelerate(.12)
        :diffuse(color(active and ui.gold or ui.muted)):zoom((active and 44 or 38)/80)
end
t.GainFocusCommand=function(self) focus(self,true) end
t.LoseFocusCommand=function(self) focus(self,false) end
return t
