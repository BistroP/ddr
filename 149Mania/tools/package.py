"""Assemble and ad-hoc sign a self-contained Mac bundle from the CMake product."""
from pathlib import Path
import plistlib
import shutil
import subprocess

root = Path(__file__).resolve().parents[1]
build = root / "build"
source = build / "stepmania-source"
app = build / "149Mania.app"
stage = build / "package" / app.name
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(source / "StepMania.app", stage, symlinks=True)
contents = stage / "Contents"
resources = contents / "Resources"
info = contents / "Info.plist"
plist = plistlib.loads(info.read_bytes())
plist.update(CFBundleName="DDRobots", CFBundleDisplayName="DDRobots",
             CFBundleIdentifier="edu.berkeley.eecs149.mania",
             CFBundleGetInfoString="DDRobots • EECS 149 • Powered by StepMania 5.1",
             CFBundleIconFile="smicon.icns")
plist.pop("CFBundleDocumentTypes", None)
info.write_bytes(plistlib.dumps(plist))

docs = resources / "Documentation"
docs.mkdir(exist_ok=True)
for path in (source / "Docs").iterdir():
    if path.name.startswith(("credits", "Copying", "Licenses", "license-")):
        (shutil.copytree if path.is_dir() else shutil.copy2)(path, docs / path.name)
english = resources / "Themes/_fallback/Languages/en.ini"
english.write_text(english.read_text().replace("WindowTitle=StepMania", "WindowTitle=DDRobots")
    .replace("[SortOrder]\n",
    "[SortOrder]\nMeter=Meter\nTopP1Grades=P1 Top Grades\nTopP2Grades=P2 Top Grades\n"))
(resources / "Data/Defaults.ini").write_text("""[Options]
Windowed=1
DisplayWidth=1280
DisplayHeight=720
DisplayAspectRatio=1.777778
Center1Player=0
FastLoad=0
Theme=default
ShowThemeErrors=1
""")
for folder in (root / "charts").iterdir():
    if folder.is_dir():
        dest = resources / "Songs/RSLK" / folder.name
        shutil.copytree(folder, dest)

theme = resources / "Themes/default"
custom = root / "themes"
shutil.copytree(custom, theme / "149")
shutil.move(theme / "149/noteskin", resources / "NoteSkins/dance/ddrobots")
(theme / "Scripts/99 149Mania.lua").write_text('dofile("/Themes/default/149/menu.lua")\n')


# Use the upstream screens and their input handlers. Only change how
# they are drawn and which choices are visible in this distribution.
art = build / "art"
art.mkdir(exist_ok=True)
subprocess.run(["swift", "-module-cache-path", build / "swift-cache",
                root / "tools/artwork.swift", art], check=True)
for sprite in ("wordmark.png", "arrow.png", "receptor.png"):
    shutil.copy2(art / sprite, theme / "149" / sprite)
for font in art.glob("_ddr *"):
    shutil.copy2(font, theme / "Fonts" / font.name)
shutil.copy2(art / "splash.png", theme / "Graphics/Common splash.png")
shutil.copy2(art / "splash.png", resources / "Data/splash.png")

metrics = theme / "metrics.ini"
text = metrics.read_text()
for block in (custom / "metrics.ini").read_text().strip().split("\n\n"):
    section, *changes = block.splitlines()
    start = text.index(section + "\n") + len(section) + 1
    end = text.index("\n[", start)
    lines = text[start:end].splitlines()
    for change in changes:
        key = change.split("=", 1)[0] + "="
        lines = [line for line in lines if not line.startswith(key)]
        lines.append(change)
    text = text[:start] + "\n".join(lines) + "\n" + text[end:]
metrics.write_text(text)

animations = theme / "BGAnimations"
def actor(path, expression):
    if not path.is_file():
        raise ValueError(f"Missing upstream theme actor {path}")
    path.write_text("return " + expression + "\n")


blank = "Def.ActorFrame{}"
background = 'Def.Quad{InitCommand=function(self) self:Center():zoomto(SCREEN_WIDTH,SCREEN_HEIGHT):diffuse(color("#091D31")) end}'
for file, body in {
    "ScreenTitleMenu background/default.lua": background,
    "ScreenWithMenuElements background/default.lua": background,
    "ScreenTitleMenu decorations.lua": 'LoadModule149("title")',
    "ScreenSelectMusic decorations/default.lua": blank,
    "ScreenSelectMusic overlay.lua": 'LoadModule149("music")',
    "ScreenStageInformation underlay/default.lua": 'LoadModule149("stage")',
    "ScreenGameplay underlay/default.lua": 'LoadModule149("lanes")',
    "ScreenGameplay overlay/default.lua": 'LoadModule149("hud")',
    "ScreenEvaluation underlay/default.lua": blank,
    "ScreenEvaluation overlay.lua": 'LoadModule149("results")',
}.items():
    actor(animations / file, body)
# Evaluation would otherwise inherit the arcade header and help footer.
(animations / "ScreenEvaluationNormal decorations.lua").write_text("return " + blank + "\n")
actor(theme / "Graphics/ScreenTitleMenu scroll.lua", 'LoadModule149("choice")')
# The gameplay overlay presents the native judgment and combo once.
for item in ("combo", "judgment"):
    actor(theme / f"Graphics/Player {item}/default.lua", blank)
for file, phase in {
    "ScreenWithMenuElements in.lua": "in",
    "ScreenWithMenuElements out.lua": "out",
    "ScreenSelectMusic in.lua": "in",
    "ScreenGameplay in/default.lua": "in",
    "ScreenGameplay ready/default.lua": "Ready",
    "ScreenGameplay go/default.lua": "Go",
    "ScreenGameplay out.lua": "out",
}.items():
    actor(animations / file, f'LoadModule149("transition")("{phase}")')

subprocess.run(["codesign", "--force", "--deep", "--sign", "-", stage], check=True)
subprocess.run(["codesign", "--verify", "--deep", "--strict", stage], check=True)
if app.exists():
    shutil.rmtree(app)
stage.rename(app)
print("Built", app)
