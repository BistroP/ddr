// ScreenGameplay::Input. Consume all mapped steps in Robot Mode, including
// release and repeat events. Keep the native input path for Keyboard Mode.
if (mania::session().robot) {
    if (input.type != IET_FIRST_PRESS || input.DeviceI.device != DEVICE_KEYBOARD ||
        m_DancingState == STATE_OUTRO || IsTransitioning()) return true;
    auto& r = mania::session().round;
    const auto button = input.DeviceI.button;
    if (button == KEY_Cp) {
        PauseGame(!m_bPaused);
        r.paused = m_bPaused;
        LOG->Info("149Mania pause=%d time=%.4f", int(r.paused), r.now);
    } else if (button == KEY_ESC || button == KEY_Cr) {
        if (m_bPaused) PauseGame(false);
        r.cancel();
        if (button == KEY_ESC) BeginBackingOutFromGameplay();
        else MenuRestart(input);
    } else if (!m_bPaused && r.active) {
        const auto& pos = GAMESTATE->m_Position;
        const double at = pos.m_fMusicSeconds +
            (pos.m_LastBeatUpdate.Ago() - input.DeviceI.ts.Ago()) *
            GAMESTATE->m_SongOptions.GetCurrent().m_fMusicRate;
        const DeviceButton keys[] = {KEY_Ca, KEY_Cs, KEY_Cw, KEY_Cd};
        if (button == KEY_SPACE) r.squares.clear(at);
        for (int i = 0; i < 4; ++i) {
            if (button != keys[i]) continue;
            r.squares.toggle(i, at);
            LOG->Info("149Mania input lane=%d at=%.4f value=%d", i, at, int(r.squares.at(i, at)));
        }
    }
    return true;
}
