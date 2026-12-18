#!/usr/bin/env python3
"""Two robots, one song. The laptop passes messages between the robots and applies the rules
from the Milestone 1 slides:

  - each arrow goes to the robot that can get there soonest (tie: lower robot number)
  - paths are predicted as straight lines; if two would collide, the earlier deadline moves
    first and the other waits
  - an idle robot in the way has no deadline, so it steps aside

    python3 laptop/duo.py --sim              simulated robots, no hardware
    python3 laptop/duo.py --uwb --slow 3     real robots, judged by the sensors

Keys: h = the robots are on their start arrows (robot 1 on LEFT, robot 2 on RIGHT, both facing
UP), g = start, space = stop both, q = quit. Both robots need the arrows.c that knows "l", "r".
"""
import argparse
import asyncio
import math
import os
import random
import selectors
import signal
import sys
import time

import arrows
import main
from sensors import NAMES, arrow_at, open_port, parse

# Arrow spots in mm from the pad's centre, the same numbers as msp432/arrows/arrows.c.
SPOTS = {"U": (0, 271), "D": (0, -271), "L": (-262, 0), "R": (262, 0), "C": (0, 0)}
HOMES = {1: "L", 2: "R"}
DRIVE_MM_S = 118   # measured 2026-12-17 at DRIVE_SPEED 25
TURN_S = 1.1       # estimated from the game log (diagonal moves), not measured on its own
CLEAR_MM = 200     # robot centres closer than this count as a collision (a guess: measure it)
EARLY_S = 0.2      # send this much before the estimated travel time


def travel_s(a, b):
    """Estimated time to drive from spot a to spot b."""
    dx, dy = SPOTS[b][0] - SPOTS[a][0], SPOTS[b][1] - SPOTS[a][1]
    if a == b:
        return 0.0
    turn = TURN_S if dx and dy else 0.0
    return math.hypot(dx, dy) / DRIVE_MM_S + turn


class Robot:
    def __init__(self, number):
        self.number = number
        self.reset()

    def reset(self):
        self.spot = HOMES[self.number]  # where it is, or where its current move ends
        self.move = None                # (from, to, start, end) of the move under way
        self.job = None                 # song index it is moving for
        self.uwb = []                   # recent sensor readings: (time, x, y)

    def at(self, t):
        """Predicted position (mm) at time t."""
        if not self.move:
            return SPOTS[self.spot]
        a, b, start, end = self.move
        k = 0.0 if t <= start else 1.0 if t >= end else (t - start) / (end - start)
        return tuple(p + k * (q - p) for p, q in zip(SPOTS[a], SPOTS[b]))


def collides(a, b, start, other):
    """Would driving a -> b from `start` come too close to the other robot?"""
    end = start + travel_s(a, b)
    mover = Robot(1)
    mover.spot, mover.move = b, (a, b, start, end)
    until = max(end, other.move[3] if other.move else end)
    steps = int((until - start) / 0.1) + 1
    return any(math.dist(mover.at(start + i * 0.1), other.at(start + i * 0.1)) < CLEAR_MM
               for i in range(steps + 1))


class Duo:
    """The coordinator. Feed it lines and the time; it calls send(robot_number, letter)."""

    def __init__(self, send, slow=3.0, robots=(1, 2), say=print, song=main.SONG):
        self.send, self.slow, self.say, self.song = send, slow, say, song
        self.robots = {n: Robot(n) for n in robots}
        self.began = None
        self.results = []
        self.next = 0

    def start(self, now):
        for robot in self.robots.values():
            robot.reset()
        self.began, self.next, self.results = now, 0, [None] * len(self.song)
        self.say("Song started.")

    def stop(self):
        self.began = None

    def choose(self, arrow, due, now):
        """Who takes this arrow: least late, then shortest travel, then lowest number."""
        def score(robot):
            free = robot.move[3] if robot.move else now
            travel = travel_s(robot.spot, arrow)
            return max(0.0, max(free, now) + travel - due), travel, robot.number
        return min(self.robots.values(), key=score)

    def go(self, robot, to, now, job=None):
        robot.move, robot.job = (robot.spot, to, now, now + travel_s(robot.spot, to)), job
        robot.spot = to
        self.send(robot.number, to)

    def tick(self, now):
        if self.began is None:
            return
        self.dispatch(now)
        for i, (arrow, due) in enumerate(self.song):
            if self.results[i] is None and now - self.began > (due + main.WINDOW_S) * self.slow:
                self.results[i] = False
                self.say(f"NP   {NAMES[arrow]}")
        if all(r is not None for r in self.results):
            self.say(f"Song over: {sum(self.results)}/{len(self.song)} passed.")
            self.began = None

    def dispatch(self, now):
        while self.next < len(self.song) and self.results[self.next] is not None:
            self.next += 1
        if self.next == len(self.song):
            return
        arrow, due_in_song = self.song[self.next]
        due = self.began + due_in_song * self.slow
        robot = self.choose(arrow, due, now)
        if robot.move or now < due - travel_s(robot.spot, arrow) - EARLY_S:
            return  # still moving, or too soon to leave
        for other in self.robots.values():
            if other is robot or not collides(robot.spot, arrow, now, other):
                continue
            if other.move:
                return  # it has the earlier deadline: wait for it
            # Parked in the way: send it to the nearest spot that clears the path.
            for aside in sorted(SPOTS, key=lambda s: travel_s(other.spot, s)):
                trial = Robot(other.number)
                trial.spot = aside
                if (aside != other.spot and not collides(robot.spot, arrow, now, trial)
                        and not collides(other.spot, aside, now, robot)):
                    self.say(f"  robot {other.number} steps aside to {aside}")
                    self.go(other, aside, now)
                    return
            return
        self.say(f"  robot {robot.number} takes {NAMES[arrow]}")
        self.go(robot, arrow, now, job=self.next)
        self.next += 1

    def uwb_line(self, line, now):
        position = parse(line)
        if position:
            for robot in self.robots.values():
                if position[0] == f"tag{robot.number}":
                    robot.uwb = (robot.uwb + [(now, *position[1:])])[-40:]

    def robot_line(self, number, line, now):
        robot = self.robots[number]
        word = line.split()[0] if line.split() else ""
        if word == "ERR":
            self.say(f"  robot {number}: {line}")
            robot.move = robot.job = None
        elif word in ("PRESS", "AT"):
            if word == "AT" and line.split()[1:2] != ["C"]:
                return  # a PRESS follows
            job, robot.move, robot.job = robot.job, None, None
            if job is None or self.began is None or self.results[job] is not None:
                return
            arrow, due = self.song[job]
            late = now - self.began - due * self.slow
            if abs(late) > main.WINDOW_S * self.slow:
                return
            seen = [arrow_at(x, y) for at, x, y in robot.uwb if now - at <= 1.0]
            if len(seen) >= main.SENSOR_MIN_READINGS:
                ok, source = seen.count(arrow) >= main.SENSOR_AGREE * len(seen), "sensors"
            else:
                ok, source = True, "unverified: no sensor readings"
            if ok:
                self.results[job] = True
                self.say(f"PASS {NAMES[arrow]} by robot {number} ({late:+.2f} s, {source})")
            else:
                self.say(f"  robot {number} pressed, but the sensors do not see it on "
                         f"{NAMES[arrow]}")


def simulate(slow, seed=0, say=print):
    """Play the whole song with a fake clock. Returns (passed, closest the robots came in mm)."""
    rng, inbox, moving = random.Random(seed), [], {}
    now = 100.0

    def send(number, letter):
        duo_robot = duo.robots[number]
        a, b, start, end = duo_robot.move
        seconds = (end - start) * rng.uniform(0.9, 1.15) + 0.05
        moving[number] = (a, b, now, now + seconds)

    duo = Duo(send, slow=slow, say=say)
    duo.start(now)
    closest = 1e9
    while duo.began is not None:
        now += 0.05
        where = {}
        for n, robot in duo.robots.items():
            if n in moving:
                a, b, start, end = moving[n]
                k = min(1.0, (now - start) / (end - start))
                where[n] = tuple(p + k * (q - p) for p, q in zip(SPOTS[a], SPOTS[b]))
                if k >= 1.0:
                    del moving[n]
                    inbox.append((n, "AT C 0" if b == "C" else "PRESS 0 0"))
            else:
                where[n] = SPOTS[robot.spot]
        closest = min(closest, math.dist(where[1], where[2]))
        while inbox:
            n, line = inbox.pop(0)
            duo.robot_line(n, line, now)
        duo.tick(now)
    return sum(bool(r) for r in duo.results), closest


async def run(args):
    from bleak import BleakClient, BleakScanner
    loop = asyncio.get_running_loop()
    events = asyncio.Queue()
    numbers = (args.only,) if args.only else (1, 2)
    clients = {}
    for n in numbers:
        name = f"DDR-Robot{n}"
        print(f"Looking for {name} ...")
        device = await BleakScanner.find_device_by_filter(
            lambda d, a, name=name: a.local_name == name, timeout=15)
        if device is None:
            sys.exit(f"{name} not found. Is it powered, and was its Buckler flashed as robot {n}?")
        clients[n] = BleakClient(device)
        await clients[n].connect()
        await clients[n].start_notify(arrows.STATUS_UUID, lambda _, data, n=n: events.put_nowait(
            (n, data.decode(errors="replace").strip())))

    def send(n, letter):
        events.put_nowait(("send", (n, letter)))

    duo = Duo(send, slow=args.slow, robots=numbers)
    if args.uwb:
        main.watch(loop, open_port(args.uwb), "sensors", events)
    keys = {b"g": "start", b"h": "home", b" ": "stop", b"q": None}
    try:
        with arrows.single_keys() as keyboard:
            def on_key():
                data = os.read(keyboard, 64)
                for key in arrows.parse_keys(data, keys) if data else [None]:
                    events.put_nowait(("key", key))

            loop.add_reader(keyboard, on_key)
            loop.add_signal_handler(signal.SIGINT, events.put_nowait, ("key", None))
            print("Ready. h = robots are on their start arrows, g = start, space = stop, q = quit")
            while True:
                try:
                    source, value = await asyncio.wait_for(events.get(), 0.05)
                except asyncio.TimeoutError:
                    source = value = None
                now = time.monotonic()
                if source == "send":
                    n, letter = value
                    await clients[n].write_gatt_char(arrows.COMMAND_UUID, letter.encode(),
                                                     response=True)
                elif source == "key":
                    if value == "start":
                        duo.start(now)
                    elif value == "home":
                        for n in numbers:
                            send(n, HOMES[n].lower())
                    else:  # stop or quit
                        duo.stop()
                        for n in numbers:
                            await clients[n].write_gatt_char(arrows.COMMAND_UUID, b"S",
                                                             response=True)
                        if value is None:
                            return
                elif source == "sensors":
                    duo.uwb_line(value, now)
                elif source == "closed":
                    print("Lost the sensors.")
                elif source in clients:
                    print(f"  robot {source}: {value}")
                    duo.robot_line(source, value, now)
                duo.tick(now)
    finally:
        for client in clients.values():
            if client.is_connected:
                await client.disconnect()


def cli():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sim", action="store_true", help="simulated robots, no hardware")
    parser.add_argument("--uwb", nargs="?", const="auto", metavar="PORT", help="anchor1's port")
    parser.add_argument("--slow", type=float, default=3.0, help="stretch the song")
    parser.add_argument("--only", type=int, choices=(1, 2), help="run with one robot, to test it")
    args = parser.parse_args()
    if args.sim:
        passed, closest = simulate(args.slow)
        print(f"passed {passed}/{len(main.SONG)}, closest the robots came: {closest:.0f} mm")
        return
    loop = asyncio.SelectorEventLoop(selectors.SelectSelector())
    try:
        loop.run_until_complete(run(args))
    finally:
        loop.close()


if __name__ == "__main__":
    cli()
