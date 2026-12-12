// --mania-smoke posts app-local Mac events through the same NSApplication,
// key translation, InputFilter and key mappings used by the keyboard.
// Nothing is posted globally or to other applications.
void ManiaPostTestKey(DeviceButton key)
{
    unsigned short code;
    unichar character;
    switch (key) {
        case KEY_ENTER: code = kVK_Return; character = '\r'; break;
        case KEY_ESC: code = kVK_Escape; character = 27; break;
        case KEY_LEFT: code = kVK_LeftArrow; character = NSLeftArrowFunctionKey; break;
        case KEY_RIGHT: code = kVK_RightArrow; character = NSRightArrowFunctionKey; break;
        case KEY_DOWN: code = kVK_DownArrow; character = NSDownArrowFunctionKey; break;
        case KEY_UP: code = kVK_UpArrow; character = NSUpArrowFunctionKey; break;
        case KEY_F13: code = kVK_F13; character = NSF13FunctionKey; break;
        case KEY_SPACE: code = kVK_Space; character = ' '; break;
        case KEY_Ca: code = kVK_ANSI_A; character = 'a'; break;
        case KEY_Cs: code = kVK_ANSI_S; character = 's'; break;
        case KEY_Cd: code = kVK_ANSI_D; character = 'd'; break;
        case KEY_Cw: code = kVK_ANSI_W; character = 'w'; break;
        case KEY_Cp: code = kVK_ANSI_P; character = 'p'; break;
        case KEY_Cr: code = kVK_ANSI_R; character = 'r'; break;
        default: return;
    }
    dispatch_async(dispatch_get_main_queue(), ^{
        NSWindow* window = nil;
        for (NSWindow* candidate in NSApp.windows) {
            if ([candidate.delegate isKindOfClass:NSClassFromString(@"SMWindowDelegate")]) {
                window = candidate;
                break;
            }
        }
        if (!window) return;
        NSString* chars = [NSString stringWithCharacters:&character length:1];
        auto post = ^(NSEventType type) {
            NSEvent* event = [NSEvent keyEventWithType:type location:NSZeroPoint
                modifierFlags:0 timestamp:NSProcessInfo.processInfo.systemUptime
                windowNumber:window.windowNumber context:nil characters:chars
                charactersIgnoringModifiers:chars isARepeat:NO keyCode:code];
            maniaTestEvent = event;
            [NSApp sendEvent:event];
            maniaTestEvent = nil;
        };
        post(NSEventTypeKeyDown);
        // The music wheel polls the held state. Give each key a real
        // down interval instead of posting both edges in one frame.
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 80 * NSEC_PER_MSEC),
                       dispatch_get_main_queue(), ^{ post(NSEventTypeKeyUp); });
    });
}
