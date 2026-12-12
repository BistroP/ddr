-- ScreenTitleMenu still owns selection and the keyboard.
ManiaSelect()
InitUserPrefs()
local ui = LoadModule149("widgets")
local t = ui.frame()
ui.image(t,"wordmark",640,237,735,166)
ui.footer(t,"vertical","Select")
return t
