-- Robot accuracy counts individual arrows. Keyboard accuracy uses the
-- engine's timing-weighted dance points. Score and combo always come from P1.
local ui = LoadModule149("widgets")
local t = ui.frame()
local r = ManiaSnapshot()
local p = STATSMAN:GetCurStageStats():GetPlayerStageStats(PLAYER_1)
local song = GAMESTATE:GetCurrentSong()
ui.header(t)
ui.text(t,nil,song:GetDisplayMainTitle(),76,208,65,ui.white,568,0,true)
ui.text(t,nil,song:GetDisplaySubTitle(),80,275,30,ui.muted,550)
local total = r.hits+r.misses
local percent = r.robot and r.hits/math.max(1,total) or p:GetPercentDancePoints()
ui.text(t,nil,string.format("%.1f%%",100*percent),72,436,115,ui.gold,493,0,true)
ui.text(t,nil,r.robot and (r.hits.." of "..total.." arrows hit") or "Timing accuracy",
    82,528,30,ui.white,522)
local rows = {{"Score",ui.score(p:GetScore())},{"Best combo",p:MaxCombo()}}
if r.robot then
    table.insert(rows,{"Misses",r.misses})
    if r.pairs>0 then table.insert(rows,{"Complete pairs",r.completePairs.." of "..r.pairs}) end
    table.insert(rows,{"Assigned arrows",r.assigned.." of "..total})
else
    for i,label in ipairs({"Flawless","Perfect","Great","Good","Bad","Misses"}) do
        local count=p:GetTapNoteScores("TapNoteScore_"..(i==6 and "Miss" or "W"..i))
        if count>0 then table.insert(rows,{label,count}) end
    end
end
local spacing=math.min(76,372/(#rows-1))
for i,row in ipairs(rows) do
    local y=356+(i-(#rows+1)/2)*spacing
    ui.text(t,nil,row[1],671,y,25,ui.muted,275)
    ui.text(t,nil,tostring(row[2]),1196,y,33,ui.white,230,1,true)
end
ui.footer(t,nil,"Back to title")
return t
