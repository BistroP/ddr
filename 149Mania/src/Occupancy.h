#pragma once
#include <algorithm>
#include <array>
#include <limits>
#include <vector>

namespace mania {
enum State { Unknown = -1, Empty = 0, Occupied = 1 };

// Song seconds throughout. Real sensors must refresh, while a manual switch latches.
struct Sample {
    double at;
    State state;
    double validFor;
};

class Occupancy {
    std::array<std::vector<Sample>, 4> history;
public:
    void observe(int lane, Sample s) {
        auto& changes = history.at(lane);
        auto pos = std::upper_bound(changes.begin(), changes.end(), s.at,
            [](double time, const Sample& entry) { return time < entry.at; });
        changes.insert(pos, s);
    }

    State at(int lane, double time) const {
        const auto& changes = history.at(lane);
        for (auto it = changes.rbegin(); it != changes.rend(); ++it) {
            if (it->at <= time)
                return time - it->at <= it->validFor ? it->state : Unknown;
        }
        return Unknown;
    }

    void manual(int lane, double time, State value) {
        observe(lane, {time, value, std::numeric_limits<double>::infinity()});
    }
    void clear(double time) {
        for (int i = 0; i < 4; ++i) manual(i, time, Empty);
    }
    void toggle(int lane, double time) {
        manual(lane, time, at(lane, time) == Occupied ? Empty : Occupied);
    }
};
}
