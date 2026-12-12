local ui = LoadModule149("widgets")
local t = ui.frame()
local song = GAMESTATE:GetCurrentSong()
ui.text(t,nil,song:GetDisplayMainTitle(),640,325,78,ui.white,1050,.5,true)
ui.text(t,nil,song:GetDisplaySubTitle(),640,414,34,ui.gold,920,.5)
return t
