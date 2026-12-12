-- Native StepMania actors in the theme's 1280 x 720 design space.
local ui = {
    navy="#091D31", track="#071627", white="#FFFBF0", gold="#EEC36B",
    muted="#B0C4D4", line="#2D465E", blue="#94D6EF", red="#FFA191",
    lanes={"Left","Down","Up","Right"}, keys={"A","S","W","D"},
    rotations={-90,180,0,90}
}
function ui.frame()
    return Def.ActorFrame{InitCommand=function(self) self:x(SCREEN_CENTER_X-640) end}
end
function ui.box(t,x,y,w,h,c,name)
    t[#t+1] = Def.Quad{
        Name=name or "",
        InitCommand=function(self) self:xy(x,y):zoomto(w,h):diffuse(color(c)) end
    }
    return t[#t]
end
function ui.text(t,name,value,x,y,size,c,width,align,display)
    t[#t+1] = LoadFont(display and "_ddr display" or "_ddr text") .. {
        Name=name or "",
        InitCommand=function(self)
            local scale = size/80
            self:xy(x,y):halign(align or 0):zoom(scale):maxwidth(width/scale)
            self:shadowlength(0):strokecolor(color("#00000000")):diffuse(color(c)):settext(value)
        end
    }
    return t[#t]
end
function ui.image(t,file,x,y,w,h,name)
    t[#t+1] = Def.Sprite{
        Name=name or "", Texture="/Themes/default/149/"..file..".png",
        InitCommand=function(self) self:xy(x,y):zoomto(w,h) end
    }
    return t[#t]
end
function ui.arrow(t,lane,x,y,size,c,name)
    local a = ui.image(t,"arrow",x,y,size,size,name)
    a.OnCommand=function(self) self:rotationz(ui.rotations[lane]):diffuse(color(c)) end
    return a
end
function ui.header(t)
    ui.image(t,"wordmark",174,59,204,46)
    ui.text(t,nil,ManiaSnapshot().robot and "Robot Mode" or "Keyboard Mode",1200,58,24,ui.muted,400,1)
end
function ui.footer(t,axis,action)
    local x = 80
    if axis then
        ui.arrow(t,axis=="vertical" and 3 or 1,x+9,666,17,ui.gold)
        ui.arrow(t,axis=="vertical" and 2 or 4,x+33,666,17,ui.gold)
        ui.text(t,nil,axis=="vertical" and "Move" or "Chart",x+55,666,21,ui.muted,96)
        x=x+164
    end
    ui.text(t,nil,"Return",x,666,21,ui.gold,82)
    ui.text(t,nil,action,x+81,666,21,ui.muted,246)
    if axis then
        ui.text(t,nil,"Esc",x+190,666,21,ui.gold,46)
        ui.text(t,nil,axis=="vertical" and "Quit" or "Back",x+234,666,21,ui.muted,76)
    end
    ui.text(t,nil,"UC Berkeley   EECS 149",1200,666,20,ui.muted,324,1)
end
function ui.clock(sec)
    local s = math.max(0,math.floor(sec+.5))
    return string.format("%d:%02d",math.floor(s/60),s%60)
end
function ui.score(n)
    return (tostring(n):reverse():gsub("(%d%d%d)","%1,"):reverse():gsub("^,",""))
end
-- The same pad teaches the controls on the song screen and shows live
-- input in gameplay. Only a reading or keypress can light a square.
function ui.pad(t,x,y,robot)
    local dx,dy={-112,0,0,112},{0,112,-112,0}
    for i=1,4 do
        local cx,cy=x+dx[i],y+dy[i]
        ui.box(t,cx,cy,104,104,"#19364D","Square"..i)
        ui.arrow(t,i,cx,cy-(robot and 12 or 0),48,ui.white,"Arrow"..i)
        if robot then ui.text(t,"Key"..i,ui.keys[i],cx,cy+30,23,ui.white,74,.5) end
    end
end
function ui.light(t,i,on)
    t:GetChild("Square"..i):diffuse(color(on and ui.gold or "#19364D"))
    t:GetChild("Arrow"..i):diffuse(color(on and ui.track or ui.white))
    local key=t:GetChild("Key"..i)
    if key then key:diffuse(color(on and ui.track or ui.white)) end
end
return ui
