// Included in Player.cpp. The theme can see pending commands and observations,
// never the unreleased part of a chart.
static int SelectMania(lua_State* L) {
    auto& game = mania::session();
    if (lua_gettop(L) == 0) {
        game = mania::Session{};
        return 0;
    }
    game.round.cancel();
    game.robot = lua_toboolean(L, 1);
    game.settings.lookahead = std::max(0.0, luaL_checknumber(L, 2) / 1000.0);
    game.settings.sensorLifetime = std::max(0.0, luaL_checknumber(L, 3) / 1000.0);
    for (int i = 0; i < 4; ++i) game.settings.owners[i] = luaL_checkint(L, 4 + i);
    LOG->Info("149Mania mode=%s lead=%.3f", game.robot ? "robot" : "keyboard", game.settings.lookahead);
    return 0;
}

static int SnapshotMania(lua_State* L) {
    const auto& game = mania::session();
    const auto& r = game.round;
    const auto& stats = r.stats;
    lua_newtable(L);
    auto number = [L](const char* key, double value) {
        lua_pushnumber(L, value);
        lua_setfield(L, -2, key);
    };
    lua_pushboolean(L, game.robot);
    lua_setfield(L, -2, "robot");
    lua_pushboolean(L, r.paused);
    lua_setfield(L, -2, "paused");
    number("time", r.now);
    number("groups", stats.groups);
    number("assigned", r.coordinator.assigned);
    number("conflicts", r.coordinator.conflicts);
    number("rejected", stats.rejected);
    number("pairs", stats.pairs);
    number("completePairs", stats.completePairs);
    number("hits", stats.hits);
    number("misses", stats.misses);
    number("lastRequired", stats.last.group.mask);
    number("lastHits", stats.last.hits);
    lua_newtable(L);
    for (int i = 0; i < 4; ++i) {
        lua_pushinteger(L, r.squares.at(i, r.now));
        lua_rawseti(L, -2, i+1);
    }
    lua_setfield(L, -2, "squares");
    lua_newtable(L);
    int id = 0;
    for (const auto& queue : r.coordinator.pending) {
        lua_newtable(L);
        int index = 0;
        for (const auto& cmd : queue) {
            lua_newtable(L);
            number("lane", cmd.lane + 1);
            number("due", cmd.due);
            lua_rawseti(L, -2, ++index);
        }
        lua_rawseti(L, -2, ++id);
    }
    lua_setfield(L, -2, "queues");
    return 1;
}

static void RegisterMania(lua_State* L) {
    lua_register(L, "ManiaSelect", SelectMania);
    lua_register(L, "ManiaSnapshot", SnapshotMania);
}
REGISTER_WITH_LUA_FUNCTION(RegisterMania);
