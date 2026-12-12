-- The game owns the song clock, judgments, score and combo. This layer
-- shows them alongside independent assignments and observed pad input.
local ui = LoadModule149("widgets")
local t = ui.frame()
local robot = ManiaSnapshot().robot
local song = GAMESTATE:GetCurrentSong()
local duration = math.max(.01,song:GetLastSecond())
local function text(name,value,x,y,size,c,width,align,display)
    return ui.text(t,name,value,x,y,size,c,width,align,display)
end
local function set(t,name,value)
    return t:GetChild(name):settext(tostring(value))
end

-- One shared score line over a centered playfield.
ui.box(t,640,44,SCREEN_WIDTH,88,ui.navy)
ui.image(t,"wordmark",153,47,198,45)
text(nil,"Score",889,45,23,ui.muted,76)
text("Score","0",1217,45,38,ui.white,243,1,true)
text("Clock","0:00",451,45,22,ui.white,61)
text(nil,ui.clock(duration),829,45,22,ui.muted,61,1)
ui.box(t,640,45,238,4,ui.line)
ui.box(t,521,45,1,4,ui.gold,"Progress").OnCommand=function(self) self:halign(0) end

local padX=1061
text(nil,robot and "Simulated pad" or "Arrow keys",padX,145,29,ui.white,350,.5)
ui.pad(t,padX,357,robot)
text("Hits","",padX-16,578,25,ui.white,159,1)
text("Misses","",padX+16,578,25,ui.muted,159)
if robot then
    text(nil,song:GetDisplayMainTitle(),61,143,44,ui.white,335,0,true)
    text(nil,song:GetDisplaySubTitle(),64,190,24,ui.muted,325)
    for id=1,2 do
        local y=289+(id-1)*188
        text(nil,"Robot "..id,64,y,24,ui.muted,141)
        text("Extra"..id,"",382,y,19,ui.muted,141,1)
        ui.arrow(t,1,85,y+54,40,ui.gold,"Direction"..id)
        text("Target"..id,"",121,y+54,41,ui.gold,137,0,true)
        text("Remaining"..id,"",386,y+54,29,ui.white,126,1)
        text("Due"..id,"",65,y+105,22,ui.muted,300)
    end
    text("Alert","",640,422,22,ui.red,358,.5)
    text("Pause","P   Pause",63,671,20,ui.muted,115)
    text(nil,"R   Restart",196,671,20,ui.muted,119)
    text(nil,"Esc   Back",325,671,20,ui.muted,102)
    text(nil,"Space   Clear pad",padX,671,20,ui.muted,339,.5)
else
    text(nil,"Keyboard Mode",64,262,24,ui.gold,334)
    text(nil,song:GetDisplayMainTitle(),60,328,50,ui.white,340,0,true)
    text(nil,song:GetDisplayArtist(),64,384,26,ui.muted,340)
    text(nil,song:GetDisplaySubTitle(),64,453,31,ui.white,340)
    text(nil,"Hold Esc to return",64,671,21,ui.muted,324)
end

-- A single combo and a short call on the lanes. Display individual outcomes
-- for a partial pair even though the engine judges it as one missed row.
text("Call","",640,243,43,ui.gold,360,.5,true)
text("Combo","",640,305,33,ui.white,344,.5,true)
text("Paused","",640,368,53,ui.gold,358,.5,true)
local function call(self,word,c)
    set(self,"Call",word):stoptweening():diffuse(color(c)):zoom(.63)
        :decelerate(.10):zoom(.54):sleep(.54):linear(.16):diffusealpha(0)
end
local grades={TapNoteScore_W1="Flawless",TapNoteScore_W2="Perfect",TapNoteScore_W3="Great",
    TapNoteScore_W4="Good",TapNoteScore_W5="Bad",TapNoteScore_Miss="Miss"}
local hits,misses=0,0
t.JudgmentMessageCommand=function(self,p)
    if robot or p.Player~=PLAYER_1 or p.HoldNoteScore then return end
    local word=grades[p.TapNoteScore]
    if not word then return end
    if word=="Miss" then misses=misses+1 else hits=hits+1 end
    call(self,word,word=="Miss" and ui.red or ui.gold)
end
local function has(mask,i) return math.floor(mask / 2^(i-1)) % 2 == 1 end
local function readPad(self,r)
    for i=1,4 do ui.light(self,i,r.squares[i]==1) end
    if hits+misses==r.hits+r.misses then return end
    hits,misses=r.hits,r.misses
    if r.lastHits==r.lastRequired then
        call(self,"Hit",ui.gold)
    elseif r.lastHits==0 then
        call(self,"Miss",ui.red)
    else
        local partial={}
        for i=1,4 do
            if has(r.lastRequired,i) then
                table.insert(partial,ui.lanes[i]..(has(r.lastHits,i) and " hit" or " miss"))
            end
        end
        call(self,table.concat(partial,"   "),ui.white)
    end
end
local function targets(self,r)
    for id,q in ipairs(r.queues) do
        local a=q[1]
        local c=id==1 and ui.gold or ui.blue
        local direction=self:GetChild("Direction"..id):visible(a~=nil)
        if a then direction:rotationz(ui.rotations[a.lane]):diffuse(color(c)) end
        local target=set(self,"Target"..id,a and ui.lanes[a.lane] or "Waiting")
        target:x(a and 121 or 64):diffuse(color(a and c or ui.muted))
        set(self,"Extra"..id,#q>1 and ("+"..(#q-1).." queued") or "")
        set(self,"Remaining"..id,a and string.format("%.2f s",math.max(0,a.due-r.time)) or "")
        set(self,"Due"..id,a and string.format("Due at %.2f s",a.due) or "")
    end
    set(self,"Alert",r.conflicts>0 and (r.conflicts.." unassigned") or "")
end
local lastCombo,comboAt=0,0
local function update(self)
    local time=math.max(0,math.min(GAMESTATE:GetCurMusicSeconds(),duration))
    self:GetChild("Progress"):zoomx(238*time/duration)
    set(self,"Clock",ui.clock(time))
    local stats=STATSMAN:GetCurStageStats():GetPlayerStageStats(PLAYER_1)
    set(self,"Score",ui.score(stats:GetScore()))
    local combo=stats:GetCurrentCombo()
    if combo~=lastCombo then
        lastCombo,comboAt=combo,time
        set(self,"Combo",combo>1 and combo.." combo" or "")
    end
    -- Clear the center lanes before the next arrow crosses the text on
    -- either showcase chart. Song time also freezes this fade on pause.
    local age=time-comboAt
    self:GetChild("Combo"):diffusealpha(math.max(0,math.min(1,(1.55-age)/.16)))
    if robot then
        local r=ManiaSnapshot()
        readPad(self,r)
        targets(self,r)
        set(self,"Paused",r.paused and "Paused" or "")
        set(self,"Pause",r.paused and "P   Resume" or "P   Pause")
    end
    set(self,"Hits",hits..(hits==1 and " hit" or " hits"))
    set(self,"Misses",misses..(misses==1 and " miss" or " misses"))
end
t.OnCommand=function(self)
    self:SetUpdateFunction(update)
    if robot then return end
    -- Observe the actual mapped arrow press without consuming it.
    SCREENMAN:GetTopScreen():AddInputCallback(function(e)
        if e.PlayerNumber~=PLAYER_1 then return end
        for i,lane in ipairs(ui.lanes) do
            if e.GameButton==lane then ui.light(self,i,e.type~="InputEventType_Release") end
        end
    end)
end
return t
