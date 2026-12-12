// Player::Load, after StepMania has applied the player's chart transforms.
if (mania::session().robot && pn == PLAYER_1) {
    std::vector<mania::Group> groups;
    for (auto it = m_NoteData.GetTapNoteRangeAllTracks(0, MAX_NOTE_ROW);
         !it.IsAtEnd(); ++it) {
        if (it->type != TapNoteType_Tap || !m_Timing->IsJudgableAtRow(it.Row())) continue;
        if (groups.empty() || groups.back().row != it.Row()) {
            double due = m_Timing->GetElapsedTimeFromBeat(NoteRowToBeat(it.Row()));
            groups.push_back({it.Row(), due, 0});
        }
        groups.back().mask |= 1u << it.Track();
    }
    auto& game = mania::session();
    game.round.start(std::move(groups), game.settings);
    if (m_pPlayerStageStats) m_pPlayerStageStats->m_bDisqualified = true;
    LOG->Info("149Mania round start");
}
