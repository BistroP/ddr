// In the opt-in test only, accept our own synthetic window keys and
// discard device input. This allows other apps to stay in the foreground.
extern void ManiaPostTestKey(DeviceButton);
static bool smoke = GetCommandlineArgument("mania-smoke");
if (smoke) {
    ieArray.erase(std::remove_if(ieArray.begin(), ieArray.end(),
        [](const InputEvent& e) { return e.di.device != DEVICE_KEYBOARD; }), ieArray.end());
    struct Action { const char* screen; float after; DeviceButton key; };
    // Negative times mean song seconds. Other delays start when the
    // target screen becomes active or the previous key is sent, whichever is later.
    static const Action sequence[] = {
        {"ScreenTitleMenu", 2.2, KEY_F13}, {"ScreenTitleMenu", .5, KEY_ENTER},
        {"ScreenSelectMusic", 2, KEY_F13}, {"ScreenSelectMusic", .5, KEY_ENTER},
        {"ScreenGameplay", -6.7, KEY_Ca}, {"ScreenGameplay", .2, KEY_Cp},
        {"ScreenGameplay", .7, KEY_F13}, {"ScreenGameplay", .7, KEY_Cp},
        {"ScreenGameplay", -9.6, KEY_Cr}, {"ScreenGameplay", 3, KEY_ESC},
        {"ScreenTitleMenu", 1.7, KEY_ENTER},
        {"ScreenSelectMusic", 1.8, KEY_RIGHT}, {"ScreenSelectMusic", 1, KEY_F13},
        {"ScreenSelectMusic", .4, KEY_ENTER},
        {"ScreenGameplay", -6.5, KEY_Ca}, {"ScreenGameplay", -14.5, KEY_SPACE},
        {"ScreenEvaluationNormal", 3, KEY_F13}, {"ScreenEvaluationNormal", .6, KEY_ENTER},
        {"ScreenTitleMenu", 1.7, KEY_ENTER}, {"ScreenSelectMusic", 1.8, KEY_ENTER},
        {"ScreenGameplay", -6.5, KEY_Ca}, {"ScreenGameplay", -7.3, KEY_F13},
        {"ScreenGameplay", -15, KEY_Cs}, {"ScreenGameplay", -17, KEY_F13},
        // Exercise both partial and complete pairs with at most two squares
        // occupied at any instant. These are test observations, independent
        // of the command queues.
        {"ScreenGameplay", -21, KEY_Cs}, {"ScreenGameplay", -21.5, KEY_Cd},
        {"ScreenGameplay", -26.5, KEY_F13},
        {"ScreenGameplay", -28, KEY_Ca}, {"ScreenGameplay", -30, KEY_Cs},
        {"ScreenGameplay", -37, KEY_SPACE}, {"ScreenGameplay", -37.6, KEY_Ca},
        {"ScreenGameplay", -39.6, KEY_Cw}, {"ScreenGameplay", -46.1, KEY_SPACE},
        {"ScreenGameplay", -46.6, KEY_Cd}, {"ScreenGameplay", -49, KEY_Cs},
        {"ScreenEvaluationNormal", 3, KEY_F13}, {"ScreenEvaluationNormal", .6, KEY_ENTER},
        {"ScreenTitleMenu", 1.7, KEY_DOWN}, {"ScreenTitleMenu", .5, KEY_ENTER},
        {"ScreenSelectMusic", 1.8, KEY_RIGHT}, {"ScreenSelectMusic", 1, KEY_F13},
        {"ScreenSelectMusic", .4, KEY_ENTER},
        {"ScreenGameplay", -9.15, KEY_LEFT}, {"ScreenGameplay", -9.45, KEY_F13},
        {"ScreenEvaluationNormal", 3, KEY_F13}, {"ScreenEvaluationNormal", .8, KEY_ENTER},
        {"ScreenTitleMenu", 1.7, KEY_ESC}
    };
    static size_t next = 0;
    static float elapsed = 0;
    static float onScreen = 0;
    elapsed += fDeltaTime;
    if (next < sizeof(sequence)/sizeof(sequence[0])) {
        auto action = sequence[next];
        float song = GAMESTATE->m_Position.m_fMusicSeconds;
        bool ready = SCREENMAN->GetTopScreen()->GetName() == action.screen;
        onScreen = ready ? onScreen + fDeltaTime : 0;
        if (ready &&
            (action.after < 0 ? song >= -action.after : onScreen >= action.after)) {
            ManiaPostTestKey(action.key);
            ++next;
            LOG->Info("149Mania test action=%d screen=%s time=%.4f", int(next), action.screen, song);
            elapsed = onScreen = 0;
        } else if (elapsed > (action.after < 0 || std::string(action.screen) == "ScreenEvaluationNormal" ? 65 : 14)) {
            LOG->Info("149Mania test timeout waiting for %s, on %s focus=%d", action.screen, SCREENMAN->GetTopScreen()->GetName().c_str(), int(HOOKS->AppHasFocus()));
            ArchHooks::SetUserQuit();
        }
    }
}
