// Included in SMMain.mm. Only the game's focused Cocoa window receives keys.
// Use the same keyboard translation and thread-safe filter as StepMania HID.
#include "InputFilter.h"
#include <Carbon/Carbon.h>

extern DeviceButton ManiaKeyForCode(unsigned short code);

// Only set for the duration of a synchronous smoke-test sendEvent on the
// Cocoa main thread. Never forward a real key from an inactive window.
static NSEvent* maniaTestEvent = nil;

static bool ManiaWindowKey(NSEvent* event)
{
    const auto type = event.type;
    if (type != NSEventTypeKeyDown && type != NSEventTypeKeyUp &&
        type != NSEventTypeFlagsChanged) return false;
    NSWindow* window = event.window;
    if (!INPUTFILTER || !window ||
        ![window.delegate isKindOfClass:NSClassFromString(@"SMWindowDelegate")])
        return false;
    const bool test = event == maniaTestEvent;
    if (!test && (!NSApp.isActive || NSApp.keyWindow != window)) return false;
    static const bool smoke = GetCommandlineArgument("mania-smoke");
    if (smoke != test) return false;
    if (type == NSEventTypeKeyDown) {
        if ([NSApp.mainMenu performKeyEquivalent:event]) return true;
        // Never turn a Command shortcut into a step or a robot toggle.
        if (event.isARepeat || (event.modifierFlags & NSEventModifierFlagCommand)) return true;
    }
    auto key = ManiaKeyForCode(event.keyCode);
    bool down = type == NSEventTypeKeyDown;
    if (type == NSEventTypeFlagsChanged) {
        // Each modifier is represented by a single logical key. The flags
        // reflect the combined state even if both left and right are held.
        NSEventModifierFlags mask;
        switch (event.keyCode) {
            case kVK_Shift: case kVK_RightShift:
                key = KEY_LSHIFT; mask = NSEventModifierFlagShift; break;
            case kVK_Control: case kVK_RightControl:
                key = KEY_LCTRL; mask = NSEventModifierFlagControl; break;
            case kVK_Option: case kVK_RightOption:
                key = KEY_LALT; mask = NSEventModifierFlagOption; break;
            case kVK_Command: case kVK_RightCommand:
                key = KEY_LMETA; mask = NSEventModifierFlagCommand; break;
            default: return false;
        }
        down = (event.modifierFlags & mask) != 0;
    }
    if (key == DeviceButton_Invalid) return false;
    const double age = NSProcessInfo.processInfo.systemUptime - event.timestamp;
    const auto stamp = RageTimer() - float(std::max(0., age));
    // Synchronize the engine if Cocoa activated a previously key window.
    if (!test) HOOKS->SetHasFocus(true);
    INPUTFILTER->ButtonPressed(DeviceInput(DEVICE_KEYBOARD, key, down ? 1.f : 0.f, stamp));
    if (down && test)
        LOG->Trace("149Mania AppKit key down");
    return true;
}
