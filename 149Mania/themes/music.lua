-- Let the real wheel select the song, run the audio preview and start play.
-- Show its current chart and adjacent options once, without repeating rows.
local ui = LoadModule149("widgets")
local t = ui.frame()
ui.header(t)
ui.text(t,nil,"Choose a chart",80,194,26,ui.gold,580)
ui.text(t,"Title","",76,286,80,ui.white,645,0,true)
ui.text(t,"Artist","",82,353,32,ui.muted,580)
local robot=ManiaSnapshot().robot
ui.pad(t,1002,342,robot)
ui.text(t,nil,robot and "Toggle squares with A, S, W, D" or "Tap the arrow keys on the beat",
    1002,554,23,ui.muted,440,.5)
local songs=SONGMAN:GetSongsInGroup("RSLK")
table.sort(songs,function(a,b) return a:GetDisplayFullTitle() < b:GetDisplayFullTitle() end)
local function label(song)
    local sub=song:GetDisplaySubTitle()
    return sub~="" and sub or song:GetDisplayMainTitle()
end
for i=1,math.min(#songs,2) do
    ui.text(t,"Choice"..i,"",80+(i-1)*266,459,35,ui.white,238,0,true)
end
ui.box(t,80,495,100,4,ui.gold,"Marker")
ui.text(t,"Notes","",80,550,24,ui.muted,650)
ui.footer(t,"horizontal","Play")
local function refresh(self)
    local song=GAMESTATE:GetCurrentSong()
    if not song then return end
    local index=1
    for i,v in ipairs(songs) do if v==song then index=i end end
    self:GetChild("Title"):settext(song:GetDisplayMainTitle())
    self:GetChild("Artist"):settext(song:GetDisplayArtist())
    local base=math.max(0,index-2)
    for i=1,math.min(#songs,2) do
        self:GetChild("Choice"..i):settext(label(songs[base+i]))
            :diffuse(color(base+i==index and ui.gold or ui.muted))
    end
    self:GetChild("Marker"):stoptweening():decelerate(.18):halign(0):x(80+(index-base-1)*266)
    local info=ui.clock(song:GetLastSecond())
    local steps=song:GetStepsByStepsType("StepsType_Dance_Single")[1]
    if steps then
        local r=steps:GetRadarValues(PLAYER_1)
        local pairs=r:GetValue("RadarCategory_Jumps")
        info=info..string.format("      %d arrows      %s",r:GetValue("RadarCategory_Notes"),
            pairs==0 and "Single taps" or string.format("%d simultaneous %s",pairs,pairs==1 and "pair" or "pairs"))
    end
    self:GetChild("Notes"):settext(info)
end
t.OnCommand=refresh
t.CurrentSongChangedMessageCommand=refresh
return t
