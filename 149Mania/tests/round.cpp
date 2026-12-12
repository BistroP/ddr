#include "Round.h"
#include <cassert>
#include <cmath>
#include <fstream>
#include <iostream>
#include <string>

using namespace mania;
static auto discardRelease = [](Group, unsigned) {};
static auto discardJudgment = [](Judgment) {};
static void tick(Round& r, double t) { r.advance(t, discardRelease, discardJudgment); }

static void deadlines() {
    Round r;
    r.start({{1,5,1}, {2,6,1}, {3,7,9}, {4,8,9}, {5,9,1}, {6,10,1}});
    tick(r,1.999);
    assert(r.coordinator.assigned == 0);
    tick(r,2);
    assert(r.stats.groups == 1 && r.coordinator.assigned == 1);
    assert(r.squares.at(0,2) == Empty);
    tick(r,2);
    assert(r.stats.groups == 1);
    r.paused = true;
    tick(r,9);
    assert(r.now == 2 && r.stats.groups == 1 && r.stats.hits == 0);
    r.paused = false;
    r.squares.toggle(0,4.5);
    tick(r,5);
    assert(r.stats.hits == 1 && r.stats.misses == 0);
    assert(r.coordinator.pending[0].size() == 3);
    assert(r.coordinator.pending[0].front().due == 6);
    assert(r.coordinator.pending[1].front().due == 7);
    tick(r,6);
    assert(r.stats.hits == 2); // held across a repeated note
    r.squares.toggle(3,7);
    r.squares.toggle(3,7.01);
    tick(r,7.1);
    assert(r.stats.last.hits == 9); // state changed after the deadline
    tick(r,8);
    assert(r.stats.last.hits == 1 && r.stats.misses == 1);
    r.squares.toggle(0,8.99);
    tick(r,9);
    assert(r.stats.last.hits == 0);
    r.squares.toggle(0,10.01);
    tick(r,10.2);
    tick(r,10.3);
    assert(!r.active && r.stats.hits == 5 && r.stats.misses == 3);
    assert(r.stats.pairs == 2 && r.stats.completePairs == 1);
    assert(r.coordinator.assigned == 8 && r.stats.groups == 6);
    for (const auto& queue : r.coordinator.pending) assert(queue.empty());
}

static void lifecycle() {
    Round r;
    Settings options;
    options.lookahead = .5;
    r.start({{1,1,1},{2,2,1},{3,3,1}},options);
    tick(r,.49);
    assert(r.stats.groups == 0);
    tick(r,2.6); // catch up both missed deadlines and the next release
    assert(r.stats.groups == 3 && r.stats.misses == 2);
    assert(r.coordinator.pending[0].size() == 1);
    tick(r,1);
    assert(r.stats.groups == 3 && r.now == 2.6);
    r.squares.toggle(0,2.7);
    r.start({{4,5,8}});
    assert(r.stats.groups == 0 && !r.paused && r.stats.misses == 0);
    assert(r.coordinator.pending[0].empty() && r.squares.at(0,4) == Empty);
    tick(r,3);
    r.cancel();
    tick(r,6);
    assert(r.coordinator.pending[1].empty() && !r.active && !r.stats.misses);
}

static void observations() {
    Round r;
    r.start({{1,1,1},{2,2,1},{3,3,1},{4,4,1}});
    r.sensor(0,.5,Occupied); // stale
    r.sensor(0,1.99,Unknown);
    r.sensor(0,1.91,Occupied); // out of order
    r.sensor(0,2.92,Occupied);
    r.sensor(0,3.01,Empty);
    r.squares.manual(0,3.2,Occupied);
    r.squares.clear(3.99);
    assert(r.squares.at(0,1) == Unknown && r.squares.at(0,2) == Unknown);
    assert(r.squares.at(0,3) == Occupied && r.squares.at(0,4) == Empty);
    tick(r,5);
    assert(r.stats.hits == 1 && r.stats.misses == 3);

    // Input was queued before the hit, processed just after it, and then
    // toggled off. The next frame must use the reading at 5.0, not 5.1.
    r.start({{1,5,1}});
    r.advance(5.1, discardRelease, discardJudgment, 4.8);
    assert(!r.stats.hits && !r.stats.misses);
    r.squares.toggle(0,4.99);
    r.squares.toggle(0,5.01);
    r.advance(5.12, discardRelease, discardJudgment, 5.1);
    assert(r.stats.hits == 1 && r.squares.at(0,r.now) == Empty);
}

static void policy() {
    Coordinator c;
    assert(c.release({1,2,3},0) == 2); // LEFT and DOWN compete
    assert(c.release({2,2,1},0) == 1);
    assert(c.conflicts == 2 && c.assigned == 1);
    c.status[0].acknowledgedRow = 1;
    c.plan = [](Group g, double now, const Queues& pending, const Fleet& fleet) {
        assert(g.due == 3 && now == 1 && pending[0].size() == 1);
        assert(fleet[0].acknowledgedRow == 1);
        return Owners{2,1,1,2};
    };
    assert(c.release({3,3,3},1) == 0);
    assert(c.pending[1].front().lane == 0);
}

// These two fixtures each use one row per four-beat measure at 210 BPM.
// The application itself always gets timing and rows from the engine.
static void fixture(const std::string& path, int groups, int arrows, int pairs) {
    std::ifstream chart(path);
    std::string line;
    while (std::getline(chart,line) && line.find("#NOTES:") != 0) {}
    std::vector<Group> notes;
    int measure = 0;
    while (chart >> line) {
        assert(line.size() == 5 && line.find_first_not_of("01") == 4);
        unsigned mask = 0;
        for (int i=0; i<4; ++i) if (line[i]=='1') mask |= 1u << i;
        if (mask) notes.push_back({measure*192, measure*240.0/210, mask});
        ++measure;
    }
    assert(int(notes.size()) == groups);
    Round r;
    r.start(notes);
    std::vector<Command> sent;
    r.coordinator.send = [&](const Command& cmd) {
        assert(cmd.robot == (cmd.lane < 2 ? 1 : 2));
        assert(cmd.due-r.now <= 3.000001 && cmd.due-r.now > 2.96);
        sent.push_back(cmd);
    };
    int count = 0;
    for (double now = 0; now < notes.back().due+1; now += .033) {
        r.advance(now, [&](Group g, unsigned errors) {
            assert(!errors && notes.at(count++).row == g.row);
            assert(sent.back().due == g.due && sent.back().row == g.row);
            if (g.mask & (g.mask-1)) {
                auto other = sent.at(sent.size()-2);
                assert(other.due == g.due && other.robot != sent.back().robot);
            }
        },discardJudgment);
    }
    assert(count == groups && r.stats.groups == groups && r.stats.pairs == pairs);
    assert(int(sent.size()) == arrows && r.stats.misses == arrows && !r.active);
    std::cout << path << "  " << groups << " groups, " << arrows << " commands, "
              << pairs << " pairs\n";
}
int main() {
    deadlines();
    lifecycle();
    observations();
    policy();
    fixture("charts/Goin Under - RSLK Practice/practice.ssc",6,6,0);
    fixture("charts/Goin Under - RSLK Duet/duet.ssc",21,26,5);
    std::cout << "All round tests passed\n";
}
