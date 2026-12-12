#pragma once
#include <array>
#include <deque>
#include <functional>

namespace mania {
struct Group {
    int row;
    double due;
    unsigned mask;
};

struct Command {
    int robot; // 1 or 2
    int lane;  // 0..3, in dance-single order
    double due;
    int row;   // pairs with lane to identify the command within a round
};

// Future adapters translate into song seconds and field coordinates before entry.
struct RobotStatus {
    bool located = false;
    double x = 0, y = 0, observedAt = 0;
    int acknowledgedRow = -1;
};
using Queues = std::array<std::deque<Command>, 2>;
using Fleet = std::array<RobotStatus, 2>;
using Owners = std::array<int, 4>;
// A planner can evaluate travel time and trajectories using this snapshot.
// No chart, player object or scheduler is passed across this boundary.
using Policy = std::function<Owners(Group, double, const Queues&, const Fleet&)>;
using Sender = std::function<void(const Command&)>;

struct Coordinator {
    Queues pending;
    Fleet status;
    Owners owners = {1, 1, 2, 2};
    Policy plan;
    Sender send;
    int assigned = 0, conflicts = 0;

    unsigned release(Group group, double now) {
        const auto allocation = plan ? plan(group, now, pending, status) : owners;
        unsigned rejected = 0;
        for (int lane = 0; lane < 4; ++lane) {
            if (!(group.mask & (1u << lane))) continue;
            int id = allocation[lane];
            if (id < 1 || id > 2 || (!pending[id-1].empty() &&
                    pending[id-1].back().due == group.due)) {
                rejected |= 1u << lane;
                ++conflicts;
                continue;
            }
            Command cmd{id, lane, group.due, group.row};
            pending[id-1].push_back(cmd);
            ++assigned;
            if (send) send(cmd);
        }
        return rejected;
    }

    void retire(double now) {
        for (auto& queue : pending)
            while (!queue.empty() && queue.front().due <= now) queue.pop_front();
    }
};
}
