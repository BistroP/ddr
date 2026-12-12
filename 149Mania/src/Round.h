#pragma once
#include "Coordinator.h"
#include "Occupancy.h"

namespace mania {
struct Settings {
    double lookahead = 3;
    double sensorLifetime = 0.25;
    Owners owners = {1, 1, 2, 2};
};
struct Judgment {
    Group group;
    unsigned hits;
};
struct Summary {
    int groups = 0, hits = 0, misses = 0, pairs = 0, completePairs = 0;
    Judgment last{};
    unsigned rejected = 0;
};

class Round {
    std::vector<Group> schedule;
    size_t nextRelease = 0, nextJudge = 0;
public:
    Settings settings;
    Coordinator coordinator;
    Occupancy squares;
    Summary stats;
    double now = -1e9;
    bool active = false, paused = false;

    void start(std::vector<Group> chart, Settings options = {}) {
        cancel();
        settings = options;
        coordinator.owners = options.owners;
        schedule = std::move(chart);
        std::stable_sort(schedule.begin(), schedule.end(),
            [](Group a, Group b) { return a.due < b.due; });
        squares.clear(now);
        active = true;
    }
    void cancel() { *this = Round{}; }

    void sensor(int lane, double at, State value) {
        if (active && !paused)
            squares.observe(lane, {at, value, settings.sensorLifetime});
    }

    template<class Released, class Judged>
    void advance(double time, Released released, Judged judged,
                 double inputThrough = std::numeric_limits<double>::infinity()) {
        if (!active || paused || time < now) return;
        now = time;
        while (nextRelease < schedule.size() &&
               schedule[nextRelease].due <= now + settings.lookahead) {
            Group g = schedule[nextRelease++];
            unsigned rejected = coordinator.release(g, now);
            stats.rejected |= rejected;
            ++stats.groups;
            released(g, rejected);
        }
        // A slow frame can span an input and its deadline. Wait until that
        // frame's queued events have been processed before sampling history.
        const double cutoff = std::min(inputThrough, now);
        while (nextJudge < nextRelease && schedule[nextJudge].due <= cutoff) {
            Group g = schedule[nextJudge++];
            unsigned hits = 0;
            for (int i = 0; i < 4; ++i) {
                if (!(g.mask & (1u << i))) continue;
                if (squares.at(i, g.due) == Occupied) {
                    hits |= 1u << i;
                    ++stats.hits;
                } else ++stats.misses;
            }
            if (g.mask & (g.mask - 1)) {
                ++stats.pairs;
                if (hits == g.mask) ++stats.completePairs;
            }
            stats.last = {g, hits};
            judged(stats.last);
        }
        coordinator.retire(now);
        if (nextJudge == schedule.size()) active = false;
    }
};
}
