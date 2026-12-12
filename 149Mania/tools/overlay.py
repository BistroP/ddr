"""Apply project changes only to the generated tree, always from the pinned original."""
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
tree = root / "build/stepmania-source"


def overlay(path, edits):
    dest = tree / path
    data = subprocess.check_output(["git", "show", "HEAD:" + path], cwd=tree)
    text = data.decode().replace("\r\n", "\n")
    for marker, replacement in edits:
        if text.count(marker) != 1:
            raise ValueError(f"Unexpected upstream contents in {path}: {marker}")
        text = text.replace(marker, replacement)
    if b"\r\n" in data:
        text = text.replace("\n", "\r\n")
    if dest.read_bytes() != text.encode():
        dest.write_bytes(text.encode())


overlay("src/ProductInfo.h", [
    ("PRODUCT_FAMILY_BARE StepMania", "PRODUCT_FAMILY_BARE DDRobots"),
    ("PRODUCT_ID_BARE StepMania", "PRODUCT_ID_BARE 149Mania"),
])

# The Mac engine probes for Portable.ini beside the app on startup. The
# standalone bundle instead uses Contents as its root, with StepMania's
# usual individual resource mounts and per-user Library directories.
overlay("src/RageFileManager.cpp", [
    ('CollapsePath( RageFileManagerUtil::sDirOfExecutable += "/../../../" );',
     'CollapsePath( RageFileManagerUtil::sDirOfExecutable += "/../" );'),
])

for path in [*(root / "src").glob("*.h"), *(root / "src").glob("*.inc"),
             *(root / "tests").glob("*.inc")]:
    dest = tree / "src/Mania" / path.name
    dest.parent.mkdir(exist_ok=True)
    if not dest.exists() or dest.read_bytes() != path.read_bytes():
        dest.write_bytes(path.read_bytes())

step = "void Player::Step( int col, int row, const RageTimer &tm, bool bHeld, bool bRelease )\n{"
overlay("src/Player.cpp", [
    ('#include "Player.h"', '#include "Player.h"\n#include "Mania/Session.h"'),
    ('#include "LuaBinding.h"', '#include "LuaBinding.h"\n#include "Mania/Bindings.inc"'),
    ('\tSAFE_DELETE( m_pIterNeedsTapJudging );\n\tm_pIterNeedsTapJudging = new',
     '#include "Mania/Load.inc"\n\tSAFE_DELETE( m_pIterNeedsTapJudging );\n\tm_pIterNeedsTapJudging = new'),
    (step, step + '\n\tif( mania::session().robot ) return;'),
    ('\tUpdateJudgedRows();', '#include "Mania/Judge.inc"\n\tUpdateJudgedRows();'),
    ('\t\tif( !NeedsTapJudging(tn) )',
     '\t\tif( (mania::session().robot && tn.type == TapNoteType_Tap) || !NeedsTapJudging(tn) )'),
])
overlay("src/ScreenGameplay.cpp", [
    ('#include "ScreenGameplay.h"', '#include "ScreenGameplay.h"\n#include "Mania/Session.h"'),
    ('\t//LOG->Trace( "ScreenGameplay::Input()" );', '#include "Mania/Input.inc"'),
])
played = "\tm_pStageStats = &STATSMAN->m_vPlayedStageStats.back();"
overlay("src/ScreenEvaluation.cpp", [
    (played, played + '''
    const auto& summary149 = m_pStageStats->m_player[PLAYER_1];
    LOG->Info("149Mania result score=%u combo=%d w1=%d misses=%d",
        summary149.m_iScore, int(summary149.GetMaxCombo().m_cnt),
        int(summary149.m_iTapNoteScores[TNS_W1]), int(summary149.m_iTapNoteScores[TNS_Miss]));'''),
])
marker = "\tINPUTFILTER->GetInputEvents( ieArray );"
overlay("src/StepMania.cpp", [
    (marker, marker + '\n#include "Mania/Gameplay.inc"'),
    ('if( !HOOKS->AppHasFocus() )', 'if( !smoke && !HOOKS->AppHasFocus() )'),
])

overlay("src/archutils/Darwin/SMMain.mm", [
    ('#include "StepMania.h"', '''#include "StepMania.h"
#include "Mania/MacInput.inc"
#include "Mania/MacKeys.inc"'''),
    ('''/* Replacement NSApplication class.
 * Replaces sendEvent so that key down events are only sent to the
 * menu bar. We handle all other input by reading HID events from the
 * keyboard directly. */''', '/* Route focused window keys to the game. */'),
    ('''	if( [event type] == NSEventTypeKeyDown )
		[[self mainMenu] performKeyEquivalent:event];
	else
		[super sendEvent:event];''',
     '''	if (!ManiaWindowKey(event)) [super sendEvent:event];'''),
])
# Ask AppKit to foreground the initial game window once. A window can be
# constructed before the application has become active on macOS.
overlay("src/arch/LowLevelWindow/LowLevelWindow_MacOSX.mm", [
    ('	[m_Window makeKeyAndOrderFront:nil];',
     '''	if (![m_Window isVisible] && !NSApp.isActive && !GetCommandlineArgument("mania-smoke"))
		[NSApp activateIgnoringOtherApps:YES];
	[m_Window makeKeyAndOrderFront:nil];
	HOOKS->SetHasFocus(NSApp.isActive && m_Window.isKeyWindow);'''),
])
marker = "static UInt8 g_iDeviceButtonToMacVirtualKey[KEY_OTHER_0];"
overlay("src/archutils/Darwin/KeyboardDevice.cpp", [
    (marker, '''DeviceButton ManiaKeyForCode(unsigned short code)
{
    if (code >= 0xff) return DeviceButton_Invalid;
    DeviceButton key;
    for (unsigned i = 4; i < 256; ++i)
        if (g_iUsbKeyToMacVirtualKey[i] == code && UsbKeyToDeviceButton(i, key))
            return key;
    return DeviceButton_Invalid;
}

''' + marker),
])
overlay("src/arch/InputHandler/InputHandler_MacOSX_HID.mm", [
    ('''	LOG->Trace( "Finding keyboards" );
	AddDevices( kHIDPage_GenericDesktop, kHIDUsage_GD_Keyboard, id );

	LOG->Trace( "Finding mice" );
	AddDevices( kHIDPage_GenericDesktop, kHIDUsage_GD_Mouse, id );''',
     '''	LOG->Info("149Mania input: focused AppKit keyboard");'''),
    ('''void InputHandler_MacOSX_HID::GetDevicesAndDescriptions( std::vector<InputDeviceInfo>& vDevices )
{''', '''void InputHandler_MacOSX_HID::GetDevicesAndDescriptions( std::vector<InputDeviceInfo>& vDevices )
{
	vDevices.emplace_back(DEVICE_KEYBOARD, "Keyboard");'''),
])
