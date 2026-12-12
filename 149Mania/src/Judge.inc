// Player::Update, before StepMania consumes the tap results for score and combo.
if (mania::session().robot && m_pPlayerState->m_PlayerNumber == PLAYER_1) {
    auto& r = mania::session().round;
    // StepMania processes input after Player::Update. The last frame's time
    // is the latest instant for which the input queue has been drained.
    const double inputThrough = r.now;
    r.advance(m_pPlayerState->m_Position.m_fMusicSeconds,
        [&](mania::Group g, unsigned rejected) {
            LOG->Info("149Mania release row=%d now=%.4f due=%.4f mask=%u rejected=%u",
                      g.row, r.now, g.due, g.mask, rejected);
        },
        [&](mania::Judgment j) {
            for (int lane = 0; lane < 4; ++lane) {
                if (!(j.group.mask & (1u << lane))) continue;
                auto note = m_NoteData.FindTapNote(lane, j.group.row);
                if (note == m_NoteData.end(lane)) continue;
                auto& result = note->second.result;
                result.fTapNoteOffset = 0;
                result.tns = (j.hits & (1u << lane)) ? TNS_W1 : TNS_Miss;
            }
            LOG->Info("149Mania judged row=%d required=%u hits=%u total=%d/%d assigned=%d",
                      j.group.row, j.group.mask, j.hits, r.stats.hits,
                      r.stats.hits + r.stats.misses, r.coordinator.assigned);
        }, inputThrough);
}
