-- Shared by both RSLK charts. Each starts this actor at beat zero via #FGCHANGES.
local endpoint = "ws://127.0.0.1:9149"
local lookahead = 3
local directions = {"LEFT", "DOWN", "UP", "RIGHT"}
local tapNoteType = 1 -- GetColumnCues returns numeric TapNoteType values.
local socket, cues
local nextCue = 1

local function closeSocket()
    if socket then
        socket:Close()
        socket = nil
    end
end

local function update()
    if not socket then return end
    local now = GAMESTATE:GetSongPosition():GetMusicSeconds()
    while nextCue <= #cues do
        local cue = cues[nextCue]
        -- startTime marks the previous row. The columns belong to its end.
        local due = cue.startTime + cue.duration
        if due > now + lookahead then break end

        if due > now then
            local arrows = {}
            for _, column in ipairs(cue.columns) do
                if column.noteType == tapNoteType then
                    table.insert(arrows, '"' .. directions[column.colNum] .. '"')
                end
            end
            if #arrows > 0 then
                local payload = string.format(
                    '{"seq":%d,"song_ms":%d,"hit_ms":%d,"arrows":[%s]}',
                    nextCue, math.floor(now * 1000 + 0.5),
                    math.floor(due * 1000 + 0.5), table.concat(arrows, ","))
                -- Retry an unavailable connection only while the hit is upcoming.
                if not socket:Send(payload) then break end
            end
        else
            Trace("RSLK: missed announcement for row " .. nextCue)
        end
        nextCue = nextCue + 1
    end
end

return Def.ActorFrame{
    OnCommand = function(self)
        local steps = GAMESTATE:GetCurrentSteps(GAMESTATE:GetMasterPlayerNumber())
        if not steps then return end
        cues = steps:GetColumnCues(0)
        if #cues == 0 then return end
        socket = NETWORK:WebSocket{url = endpoint}
        if not socket then
            Trace("RSLK: receiver URL blocked; check HttpAllowHosts")
            return
        end
        nextCue = 1
        self:SetUpdateFunction(update)
        -- Foreground actors run only for the duration of their tween.
        local last = cues[#cues]
        self:sleep(last.startTime + last.duration):queuecommand("CloseSocket")
    end,
    CloseSocketCommand = closeSocket,
    OffCommand = closeSocket,
}
