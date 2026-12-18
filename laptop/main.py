#!/usr/bin/env python3
"""The laptop's main program: it takes in the keyboard, the robot and the distance sensors,
and judges every press PASS or NP.

    python3 laptop/main.py --usb      robot on the LaunchPad's USB cable
    python3 laptop/main.py            robot over Bluetooth
    add --uwb        to take the robot's position from the distance sensors (anchor1 on USB)
    add --slow 2     to play the song 2 times slower
    add --manual     to drive with the arrow keys yourself during the song
    add --tag tag2   if the robot carries tag2
    add --view       to open the DDR-style view in the browser (laptop/view.py)

Keys: arrows = drive to that arrow, c = centre, space = stop, z = re-zero,
      g = start the song (the laptop then sends the arrows), p = where is the robot,
      q = quit.
"""
import argparse
import asyncio
import os
import selectors
import signal
import sys
import time

import arrows
from sensors import NAMES, PLAY_H_M, PLAY_W_M, arrow_at, open_port, parse

# (arrow, seconds after pressing g)
SONG = [("U", 1.5), ("L", 3.5), ("D", 5.5), ("R", 7.5), ("L", 9.5),
        ("R", 11.5), ("L", 13.5), ("U", 15.5), ("D", 17.5), ("U", 19.5), ("D", 21.5), 
        ("L", 23.5), ("L", 25.5), ("D", 27.5), ("U", 29.5), ("D", 31.5),
        ("R", 33.5), ("L", 35.5), ("U", 37.5), ("D", 39.5), ("U", 41.5), ("D", 43.5),
        ("L", 45.5), ("R", 47.5), ("L", 49.5), ("R", 51.5), ("U", 53.5),
        ("D", 55.5), ("L", 57.5), ("U", 59.5), ("R", 61.5), ("L", 63.5), ("D", 65.5)
        ]
WINDOW_S = 1.0  # a press counts this long before or after its arrow

UWB_STALE_S = 1.0  # an older sensor position than this is not used
SETTLE_S = 0.8          # after a PRESS the robot has stopped: judge by the sensor readings of the next 0.8 s
SENSOR_MIN_READINGS = 3  # fewer readings than this: the sensors are silent, the wheels decide
SENSOR_AGREE = 0.55       # this share of the readings must be in the same arrow's zone

LEAD_S = 4.4        # send each arrow this long before it is due (moves took 3.3 to 5.3 s)
REPEAT_LEAD_S = 0.2  # the same arrow again: the robot is there and presses at once
MOVE_LIMIT_S = 6.5  # if no press comes back by then, send the next arrow anyway


def wheels_to_pad(x_mm, y_mm):
    """The robot's own estimate (mm from where it was zeroed, the centre) to pad position."""
    return 0.5 + x_mm / (PLAY_W_M * 1000), 0.5 + y_mm / (PLAY_H_M * 1000)


class Game:
    """Everything the laptop knows. Feed it lines and the time; it prints what happens."""

    def __init__(self, slow=1.0, tag="tag1", say=print, auto=True, emit=None):
        self.slow, self.tag, self.say, self.auto = slow, tag, say, auto
        self.emit = emit or (lambda kind, **data: None)  # tells the view (view.py) what happens
        self.pos_sent = -1e9  # when the view was last told where the robot is
        self.sent = 0          # how far through the song the laptop has sent arrows
        self.busy_until = 0.0  # still waiting for the last one until then
        self.wheels = None  # pad position from the robot
        self.uwb = None     # pad position from the sensors
        self.uwb_at = 0.0
        self.readings = []     # recent sensor readings: (time, x, y)
        self.pending = None    # a press waiting to be judged: (time, song index, arrow the wheels say)
        self.began = None   # when the song started; None = not playing
        self.results = []
        self.announced = None

    def position(self, now):
        if self.uwb and now - self.uwb_at <= UWB_STALE_S:
            return self.uwb, "sensors"
        return self.wheels, "wheels"

    def where(self, now):
        pos, source = self.position(now)
        if pos is None:
            return "no position yet"
        name = NAMES.get(arrow_at(*pos), "no arrow")
        return f"x={pos[0]:.2f} y={pos[1]:.2f} ({name}, from {source})"

    def uwb_line(self, line, now):
        position = parse(line)
        if position and position[0] == self.tag:
            self.uwb = position[1:]
            self.uwb_at = now
            #store the latest reading that we got at now, and then keep only the latest 40 readings of coordinates 
            self.readings = (self.readings + [(now, *position[1:])])[-40:]

    def robot_line(self, line, now):
        word, *rest = line.split() or [""]
        if word in ("POS", "PRESS") and len(rest) >= 2:
            try:
                self.wheels = wheels_to_pad(int(rest[0]), int(rest[1]))
            except ValueError:
                return  # a line garbled on the wire
            if word == "PRESS":
                self.busy_until = 0.0
                self.press(now)
        elif arrows.is_reply(line):
            if word == "ERR":
                self.busy_until = 0.0
            self.say(f"  robot: {line}")

    def press(self, now):
        self.say(f"  press at {self.where(now)}")
        pos, source = self.position(now)
        here = {"x": pos[0], "y": pos[1], "source": source, "arrow": arrow_at(*pos)} if pos else {}
        if self.began is None:
            self.emit("press", idx=None, t=None, **here)
            return
        t = now - self.began
        for i, (arrow, due) in enumerate(SONG):
            if self.results[i] is None and abs(t - due * self.slow) <= WINDOW_S * self.slow:
                wheel_arrow = arrow_at(*self.wheels) if self.wheels else None
                self.pending = (now, i, wheel_arrow)  # judged SETTLE_S from now, in judge()
                self.emit("press", idx=i, t=t, **here)
                return
        self.say("  no arrow was due")
        self.emit("press", idx=None, t=t, **here)

    def sensor_vote(self, since):
        """What the sensor readings since `since` say: (enough_readings, arrow).
        arrow is the one most of them are in, or None if they do not agree on one."""
        recent = [arrow_at(x, y) for at, x, y in self.readings if at >= since]
        if len(recent) < SENSOR_MIN_READINGS:
            return False, None
        best = max(set(recent), key=recent.count)
        if recent.count(best) < SENSOR_AGREE * len(recent):
            best = None
        return True, best

    def judge(self, now):
        """SETTLE_S after a PRESS, decide it. The sensors judge; the wheels only if the sensors are silent."""
        if self.pending is None or now - self.pending[0] < SETTLE_S:
            return
        pressed_at, i, wheel_arrow = self.pending
        self.pending = None
        arrow, due = SONG[i]
        enough, seen = self.sensor_vote(pressed_at)
        if enough:
            pressed, source = seen, "sensors"
            if seen != wheel_arrow:
                self.say(f"  (sensors say {NAMES.get(seen, 'no arrow')}, "
                         f"wheels say {NAMES.get(wheel_arrow, 'no arrow')})")
        else:
            pressed, source = wheel_arrow, "wheels (no sensor readings)"
        if pressed == arrow:
            self.results[i] = True
            late = pressed_at - self.began - due * self.slow
            self.say(f"PASS {NAMES[arrow]} ({late:+.2f} s, judged by {source})")
            self.emit("result", idx=i, ok=True, late=late, source="sensors" if enough else "wheels")
        else:
            self.say(f"  wanted {NAMES[arrow]}; {source} say {NAMES.get(pressed, 'no arrow')}")
            self.emit("wrong", idx=i, pressed=pressed, wheels=wheel_arrow,
                      source="sensors" if enough else "wheels")

  #  def press(self, now):
  #      pos, _ = self.position(now)
  #      pressed = arrow_at(*pos)
  #      self.say(f"  press at {self.where(now)}")
  #      if self.began is None:
  #          return
  #      t = now - self.began
  #      for i, (arrow, due) in enumerate(SONG):
  #          if self.results[i] is None and abs(t - due * self.slow) <= WINDOW_S * self.slow:
  #              if pressed == arrow:
  #                  self.results[i] = True
  #                  self.say(f"PASS {NAMES[arrow]} ({t - due * self.slow:+.2f} s)")
  #              else:
  #                  self.say(f"  wanted {NAMES[arrow]}")
  #              return
  #      self.say("  no arrow was due")

    def show_position(self, now):
        """Tell the view where the robot is, about 12 times a second."""
        pos, source = self.position(now)
        if pos is None or now - self.pos_sent < 0.08:
            return
        self.pos_sent = now
        self.emit("pos", x=pos[0], y=pos[1], source=source, arrow=arrow_at(*pos))

    def start(self, now):
        self.began = now
        self.results = [None] * len(SONG)
        self.announced = None
        self.pending = None
        self.sent, self.busy_until = 0, 0.0
        self.target = None  # the last arrow sent
        self.say("Song started.")
        wall = (time.time() - (time.monotonic() - now)) * 1000  # `now` as a wall-clock time, in ms
        self.emit("song", began=wall, slow=self.slow, window=WINDOW_S * self.slow, lead=LEAD_S,
                  song=[{"arrow": a, "due": d * self.slow} for a, d in SONG])
        self.tick(now)

    def next_command(self, now):
        """The arrow to send to the robot now, or None. It is sent early enough for the robot
        to get there on time, but never while it is still on its way to the one before."""
        if not self.auto or self.began is None or now < self.busy_until or self.pending:
            return None
        while self.sent < len(SONG) and self.results[self.sent] is not None:
            self.sent += 1  # too late for that one
        if self.sent == len(SONG):
            return None
        arrow, due = SONG[self.sent]
        lead = REPEAT_LEAD_S if arrow == self.target else LEAD_S
        if now - self.began < due * self.slow - lead:
            return None
        self.target = arrow
        self.emit("go", idx=self.sent, arrow=arrow)
        self.sent += 1
        self.busy_until = now + MOVE_LIMIT_S
        return arrow



    def tick(self, now):
        """Mark missed arrows, announce the next one and give the score at the end."""
        self.show_position(now)
        if self.began is None:
            self.pending = None 
            return
        self.judge(now) 
        t = now - self.began
        waiting = self.pending[1] if self.pending else None  # a press still being judged
        for i, (arrow, due) in enumerate(SONG):
            if i != waiting and self.results[i] is None and t > (due + WINDOW_S) * self.slow:
                self.results[i] = False
                self.say(f"NP   {NAMES[arrow]}")
                self.emit("result", idx=i, ok=False)
        
        upcoming = next((i for i, result in enumerate(self.results) if result is None), None)
        if upcoming is None:
            self.say(f"Song over: {sum(self.results)}/{len(SONG)} passed.")
            self.emit("end", passed=sum(self.results), total=len(SONG))
            self.began = None
        elif upcoming != self.announced:
            self.announced = upcoming
            arrow, due = SONG[upcoming]
            self.say(f"next: {NAMES[arrow]} at {due * self.slow:.1f} s")



#def tick(self, now):
#    """Mark missed arrows, announce the next one and give the score at the end."""
#    if self.began is None:
#        return
#    t = now - self.began
#    for i, (arrow, due) in enumerate(SONG):
#        if self.results[i] is None and t > (due + WINDOW_S) * self.slow:
#            self.results[i] = False
#            self.say(f"NP   {NAMES[arrow]}")
#  
#    upcoming = next((i for i, result in enumerate(self.results) if result is None), None)
#    if upcoming is None:
#        self.say(f"Song over: {sum(self.results)}/{len(SONG)} passed.")
#        self.began = None
#    elif upcoming != self.announced:
#        self.announced = upcoming
#        arrow, due = SONG[upcoming]
#        self.say(f"next: {NAMES[arrow]} at {due * self.slow:.1f} s")


def watch(loop, fd, source, events):
    """Put every line that arrives on fd into the events queue."""
    pending = bytearray()

    def ready():
        try:
            chunk = os.read(fd, 1024)
        except OSError:  # unplugged
            chunk = b""
        if not chunk:
            loop.remove_reader(fd)
            events.put_nowait(("closed", source))
            return
        pending.extend(chunk)
        while b"\n" in pending:
            line, _, rest = bytes(pending).partition(b"\n")
            pending[:] = rest
            events.put_nowait((source, line.decode(errors="replace").strip()))

    loop.add_reader(fd, ready)


async def connect_bluetooth(name, events):
    try:
        from bleak import BleakClient, BleakScanner
    except ImportError:
        sys.exit("Bluetooth needs the bleak package:  pip install bleak")
    print(f"Looking for {name} ...")
    device = await BleakScanner.find_device_by_filter(
        lambda dev, adv: adv.local_name == name, timeout=15)
    if device is None:
        sys.exit(f"{name} not found. Is the Buckler flashed with buckler/arrows and powered?")
    client = BleakClient(
        device, disconnected_callback=lambda _: events.put_nowait(("closed", "robot")))
    await client.connect()
    await client.start_notify(
        arrows.STATUS_UUID,
        lambda _, data: events.put_nowait(("robot", data.decode(errors="replace").strip())))
    return client


async def run(args):
    loop = asyncio.get_running_loop()
    events = asyncio.Queue()
    emit = None
    if args.view:
        try:
            import view
            viewer = view.Viewer()
            print(f"View: {await viewer.serve()}")
            viewer.open_browser()
            emit = viewer.emit
        except OSError as error:
            print(f"No view ({error}); carrying on without it.")
    game = Game(args.slow, args.tag or f"tag{args.robot}", auto=not args.manual, emit=emit)
    client = None

    if args.uwb:
        watch(loop, open_port(args.uwb), "sensors", events)
    if args.usb:
        robot = arrows.find_robot(args.port)
        watch(loop, robot, "robot", events)

        async def send(command):
            os.write(robot, f"GO {command}\n".encode())
    else:
        client = await connect_bluetooth(f"DDR-Robot{args.robot}", events)

        async def send(command):
            await client.write_gatt_char(arrows.COMMAND_UUID, command.encode(), response=True)

    keys = {**arrows.KEYS, b"g": "start", b"p": "where"}
    try:
        with arrows.single_keys() as keyboard:
            def on_key():
                data = os.read(keyboard, 64)
                for key in arrows.parse_keys(data, keys) if data else [None]:
                    events.put_nowait(("key", key))

            loop.add_reader(keyboard, on_key)
            # Ctrl-C quits the same way as q, so Bluetooth is closed properly.
            loop.add_signal_handler(signal.SIGINT, events.put_nowait, ("key", None))
            print("Ready.", __doc__.split("Keys:")[1].strip())
            while True:
                try:
                    source, value = await asyncio.wait_for(events.get(), 0.05)
                except asyncio.TimeoutError:
                    source = value = None
                now = time.monotonic()
                if source == "key":
                    if value is None:
                        await send("S")
                        return
                    if value == "start":
                        game.start(now)
                    elif value == "where":
                        print(game.where(now))
                    else:
                        if value == "S" and game.began is not None:
                            game.began = None
                            game.emit("stop")
                            print("Song stopped.")
                        await send(value)
                elif source == "robot":
                    game.robot_line(value, now)
                elif source == "sensors":
                    game.uwb_line(value, now)
                elif source == "closed":
                    if value == "robot":
                        print("Lost the robot.")
                        return
                    print("Lost the sensors; using the wheels.")
                game.tick(now)
                command = game.next_command(now)
                if command:
                    await send(command)
    finally:
        if client and client.is_connected:
            await client.disconnect()


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--usb", action="store_true", help="robot on the LaunchPad's USB cable")
    parser.add_argument("--port", help="robot's serial port for --usb, if not found")
    parser.add_argument("--robot", type=int, default=1, help="robot number")
    parser.add_argument("--tag", help="tag on the robot, if not the robot's number")
    parser.add_argument("--uwb", nargs="?", const="auto", metavar="PORT",
                        help="anchor1's serial port")
    parser.add_argument("--slow", type=float, default=1.0, help="stretch the song")
    parser.add_argument("--manual", action="store_true", help="you drive during the song")
    parser.add_argument("--view", action="store_true", help="show the song in the browser, DDR style")
    args = parser.parse_args()
    # select() rather than the Mac's default kqueue, which is unreliable with serial ports.
    loop = asyncio.SelectorEventLoop(selectors.SelectSelector())
    try:
        loop.run_until_complete(run(args))
    except KeyboardInterrupt:
        pass
    finally:
        loop.close()


if __name__ == "__main__":
    main()
