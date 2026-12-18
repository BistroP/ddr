#!/usr/bin/env python3
"""The distance sensors: read each robot's position from anchor1, plugged in by USB.

    python3 laptop/sensors.py          each anchor's distance and each tag's position
    python3 laptop/sensors.py C        also what the distances should be with the tag at the
                                       centre (or U, D, L, R: on that arrow)
    add anchor1's port at the end if it is not found by itself

anchor1 works out both tags' positions and prints lines like
    Found position for tag1 - x: 0.53 y: 0.41
in metres, from the anchor positions written in Anchor1.ino, with (0, 0) at the bottom-left
corner of the white play area. parse() below divides them by the play area's size, so that x and y
run (0, 0) -> (1, 1) across it, (1, 1) being the top-right corner. main.py reads them through
the functions below.
"""
import fcntl
import glob
import math
import os
import re
import select
import struct
import sys
import termios
import time

import arrows

# The unit the pad is measured in: 1 x 1, so a pad position is already "0..1 across".
PAD_W_M = 1
PAD_H_M = 1

# The real size of the white play area in metres (31 in wide; 36 in pad minus the ~4.4 in at the
# top, past the up arrow, that is not play area). Only used where real metres matter: the
# "should be" distances below and the robot's wheel estimate in main.py.
PLAY_W_M = 0.7874
PLAY_H_M = 0.8026

# Where the anchors are, as taped on 2026-12-17, in metres from the bottom-left corner of the play
# area (anchor1, 2, 3). Keep this the same as position_self, position_B and position_C in
# Anchor1.ino. anchor1 is taken to be 8 cm below the middle of the bottom edge.
ANCHORS_M = [(0.394, -0.08), (-0.04, 0.973), (0.827, 0.973)]
# The same as pad positions, for the "should be" distances below.
ANCHORS = [(x / PLAY_W_M, y / PLAY_H_M) for x, y in ANCHORS_M]

# How far each anchor's antenna is ABOVE the tag's antenna, in metres (anchor1, 2, 3).
# Only the "should be" distances use this: a raised anchor measures a slanted distance.
ANCHOR_HEIGHTS_M = [-0.003175, 0.00635, 0.009525]

NAMES = {"U": "UP", "D": "DOWN", "L": "LEFT", "R": "RIGHT"}
LINE = re.compile(r"Found position for (tag\d) - x: (-?[\d.]+) y: (-?[\d.]+)")


# "Range: 0.53 m ..." is anchor1's own distance; "Range from: 2 = 0.64" is another anchor's.
RANGE = re.compile(r"Range(?: from: (\d) =|:) (-?[\d.]+)")
SPOTS = {"C": (1 / 2, 1 / 2), "U": (1 / 2, 5 / 6), "D": (1 / 2, 1 / 6),
         "L": (1 / 6, 1 / 2), "R": (5 / 6, 1 / 2)}


def expected_distance(spot, anchor):
    """The distance an anchor (1, 2 or 3) should measure to a tag at a spot on the pad."""
    (sx, sy), (ax, ay) = SPOTS[spot], ANCHORS[anchor - 1]
    along_floor = math.hypot((sx - ax) * PLAY_W_M, (sy - ay) * PLAY_H_M)
    return math.hypot(along_floor, ANCHOR_HEIGHTS_M[anchor - 1])


def parse_raw(line):
    """'Found position for ...' -> (tag, x, y) exactly as anchor1 printed them, else None."""
    found = LINE.search(line)
    if not found:
        return None
    return found[1], float(found[2]) / PAD_W_M, float(found[3]) / PAD_H_M


def parse(line):
    """'Found position for ...' -> (tag, x, y) with x and y as pad positions, else None.

    A pad position runs 0..1 over the white play area, (0, 0) at the bottom-left corner and
    (1, 1) at the top-right, and is where the TAG is (the robot's middle), so even with the robot
    pushed to an edge it stays a little way in from it. No fitted scaling: anchor1's metres
    divided by the size of the play area."""
    raw = parse_raw(line)
    if not raw:
        return None
    tag, x, y = raw
    return tag, x / PLAY_W_M, y / PLAY_H_M


def arrow_at(x, y):
    """Which arrow is at pad position (x, y)? The pad is split into thirds."""
    column = 0 if 0 <= x < 1 / 3 else 1 if x <= 2 / 3 else 2 if x <= 1 else None
    row = 0 if 0 <= y < 1 / 3 else 1 if y <= 2 / 3 else 2 if y <= 1 else None
    return {(0, 1): "L", (2, 1): "R", (1, 2): "U", (1, 0): "D"}.get((column, row))


# Text that only anchor1 prints (the other boards are also USB serial ports).
ANCHOR1_SAYS = (b"Found position for", b"Range from:", b"Active session")


def serial_ports():
    """The serial ports the ESP32 boards (anchors and tags) show up as."""
    return sorted(glob.glob("/dev/cu.usbserial*") + glob.glob("/dev/cu.wchusbserial*")
                  + glob.glob("/dev/cu.SLAB_USBtoUART*"))


# After a restart a board needs about this long before it ranges again.
BOOT_S = 3.0
# No position for this long (boards that stall go silent) and the boards are restarted.
STALL_S = 6.0
# Never restart more often than this, so the boards have time to come back up.
RESET_EVERY_S = 15.0


def reset_boards():
    """Restart every board on a USB serial port, like pressing EN on each of them.

    The boards sometimes stall (anchor1 goes quiet and nothing recovers it), and a restart is the
    only cure. The USB-serial chip's RTS line is wired to the board's EN pin, so pulling RTS
    low for a moment restarts it, the same way esptool restarts a board after flashing. All
    boards are restarted at once, so the anchors and the tag come up together.
    Only boards plugged into this laptop can be restarted this way."""
    opened = []
    for path in serial_ports():
        try:
            opened.append(os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK))
        except OSError:
            pass  # unplugged or busy; leave it
    both = struct.pack("I", termios.TIOCM_DTR | termios.TIOCM_RTS)
    for fd in opened:
        fcntl.ioctl(fd, termios.TIOCMBIC, both)  # DTR off (not bootloader), RTS off: EN high
    time.sleep(0.05)  # so the next step is always a falling edge, whatever state RTS was in
    for fd in opened:
        fcntl.ioctl(fd, termios.TIOCMBIS, struct.pack("I", termios.TIOCM_RTS))  # EN low: reset
    time.sleep(0.1)
    for fd in opened:
        fcntl.ioctl(fd, termios.TIOCMBIC, struct.pack("I", termios.TIOCM_RTS))  # EN high: boots
        os.close(fd)
    return len(opened)


def open_port(port="auto"):
    """Open anchor1's port. With "auto", listen to every serial port until one sounds like it."""
    if port != "auto":
        return arrows.open_port(port)
    ports = serial_ports()
    heard = {}
    for path in ports:
        try:
            heard[arrows.open_port(path)] = [path, b""]
        except OSError as error:
            print(f"{path}: {error}")
    print(f"Looking for anchor1 on {len(heard)} ports ...")
    until = time.monotonic() + 8
    while heard and time.monotonic() < until:
        for fd in select.select(list(heard), [], [], 0.2)[0]:
            heard[fd][1] = (heard[fd][1] + os.read(fd, 1024))[-2048:]
            if any(text in heard[fd][1] for text in ANCHOR1_SAYS):
                path = heard.pop(fd)[0]
                for other in heard:
                    os.close(other)
                print(f"anchor1 is on {path}")
                return fd
    sys.exit("Nothing from anchor1. It only prints while a tag is ranging, so check the tag "
             "is powered.\nAlso check no other program has its port open.")


def watch(fd, spot=None):
    pending, latest, counts, other, ranges = b"", {}, {}, None, {}
    since = time.monotonic()
    print("Listening to anchor1. Ctrl-C stops.")
    while True:
        if select.select([fd], [], [], 0.1)[0]:
            chunk = os.read(fd, 1024)
            if not chunk:
                sys.exit("anchor1 was unplugged.")
            *lines, pending = (pending + chunk).split(b"\n")
            for raw in lines:
                line = raw.decode(errors="replace").strip()
                position = parse(line)
                measured = RANGE.match(line)
                if measured:
                    ranges.setdefault(int(measured[1] or 1), []).append(float(measured[2]))
                if position:
                    tag, x, y = position
                    latest[tag] = (x, y, *parse_raw(line)[1:])
                    counts[tag] = counts.get(tag, 0) + 1
                elif line:
                    other = line
        now = time.monotonic()
        if now - since < 0.5:
            continue
        for anchor in (1, 2, 3):
            values = sorted(ranges.get(anchor, []))
            text = f"{values[len(values) // 2]:.2f} m" if values else "  --  "
            if spot:
                want = expected_distance(spot, anchor)
                text += f"   should be {want:.2f}"
                if values:
                    text += f"   off by {values[len(values) // 2] - want:+.2f}"
            print(f"  anchor{anchor}  {text}")
        for tag in sorted(latest):
            x, y, raw_x, raw_y = latest[tag]
            rate = counts.get(tag, 0) / (now - since)
            name = NAMES.get(arrow_at(x, y), "no arrow")
            print(f"{tag}  x={x:5.2f} y={y:5.2f}  {name:8}  {rate:4.1f} readings/s"
                  f"   (raw {raw_x:.2f} {raw_y:.2f})")
        if not any(counts.values()):
            print(f"no positions. anchor1 last said: {other or 'nothing'}")
        counts, ranges, since = {}, {}, now


if __name__ == "__main__":
    args = sys.argv[1:]
    spot = args.pop(0).upper() if args and args[0].upper() in SPOTS else None
    try:
        watch(open_port(args[0] if args else "auto"), spot)
    except KeyboardInterrupt:
        pass
