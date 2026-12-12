-- Stationary guides line up with StepMania's four centered 96-unit lanes.
local ui = LoadModule149("widgets")
local t = ui.frame()
ui.box(t,640,360,SCREEN_WIDTH,720,ui.navy)
ui.box(t,640,360,404,720,ui.track)
for i=-2,2 do ui.box(t,640+i*96,360,1,720,"#132A3D") end
ui.box(t,640,144,384,96,"#10253A")
return t
