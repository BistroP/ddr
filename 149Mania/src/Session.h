#pragma once
#include "Round.h"

namespace mania {
// One single-player session on StepMania's game thread. Keep results until
// the next selection so the native evaluation screen can display them.
struct Session {
    bool robot = false;
    Settings settings;
    Round round;
};
inline Session& session() {
    static Session state;
    return state;
}
}
