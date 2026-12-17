#!/usr/bin/env python3
"""The distance sensors: read each robot's position from anchor1, plugged in by USB.

    python3 laptop/sensors.py          each anchor's distance and each tag's position
    python3 laptop/sensors.py C        also what the distances should be with the tag at the
                                       centre (or U, D, L, R: on that arrow)
    add anchor1's port at the end if it is not found by itself

anchor1 works out both tags' positions and prints lines like
    Found position for tag1 - x: 0.53 y: 0.41
in metres, from the anchor positions written in Anchor1.ino. Those numbers are NOT the pad: the
sensors read short, so they are squeezed. This file calibrates them (see
"Calibration" below) so that x and y run (0, 0) -> (1, 1) across the white play area, with
(0, 0) the bottom-left corner and (1, 1) the top-right corner of it. main.py reads them through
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

# Where the anchors really are, as pad positions (0..1 from the bottom-left corner of the play
# area). Only the "should be" distances below use this. Not measured with a tape yet, so treat
# it as a rough guess: measure from the play area's bottom-left corner to each anchor's antenna
# (x right, y up, in metres) and divide by PLAY_W_M / PLAY_H_M.
ANCHORS = [(0.4, 0.0), (-0.08, 1.3125), (1.08, 1.34375)]

# ---- Calibration --------------------------------------------------------------------------
# What anchor1 prints (the "raw" x and y) is not the pad: every distance reads short, so the
# readings are squeezed (the raw y only spans about 0.45..0.72). These tables
# turn each raw reading into a pad position. Each is three (raw, pad) points, low edge, middle,
# high edge, and the map is a straight line between neighbouring points.
#
# TAG_MARGIN: the tag is in the middle of the robot, so with the robot's wheel on the edge of the
# play area the tag is still this far in from the edge (a fraction of the play area; about 10 cm
# to the wheel edge). Measure yours: distance from tag to wheel edge / 0.79 m.
TAG_MARGIN = 0.13
# Measured on 2026-12-17 with the tag (robot) pushed to each edge of the play area: x from the
# left arrow (raw 0.20-0.24) and the right arrow (0.61-0.63); y from the down arrow (0.44-0.45)
# and the up arrow (0.72). The middle point is the raw reading with the robot on the pad's
# (0.5, 0.5): x 0.42-0.43, y 0.56-0.57. (Not the spot equidistant from the three anchors: that
# reads raw (0.44, 0.64) and is higher up the pad than the centre.) To redo any point, run
# sensors.py, put the robot there and read the "raw" numbers it prints.
X_POINTS = [(0.22, TAG_MARGIN), (0.425, 0.5), (0.62, 1 - TAG_MARGIN)]
Y_POINTS = [(0.445, TAG_MARGIN), (0.565, 0.5), (0.72, 1 - TAG_MARGIN)]
# The raw y also dips toward the left and right sides: the middle row reads 0.565 at the centre
# but 0.52-0.53 at the two ends (measured 2026-12-17, the same dip on both sides). Before the y
# table is used, Y_BOW * (raw x - middle x)^2 is added back so that row comes out level. It is
# about 0 at the centre, top and bottom of the pad. 0 turns it off.
Y_BOW = 0.8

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


def calibrate(value, points):
    """Raw reading -> pad position, by a straight line through the calibration points.

    points is three (raw, pad) pairs in increasing order. A reading between two of them is
    placed proportionally between their pad values; one past either end keeps going along the
    nearest line, so it still means something (a bit outside the pad is just above 1 or below 0).
    """
    (r0, p0), (r1, p1), (r2, p2) = points
    (ra, pa), (rb, pb) = ((r0, p0), (r1, p1)) if value <= r1 else ((r1, p1), (r2, p2))
    return pa + (value - ra) * (pb - pa) / (rb - ra)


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
    pushed to an edge it stays TAG_MARGIN in from it. The numbers come from the calibration
    tables near the top of this file."""
    raw = parse_raw(line)
    if not raw:
        return None
    tag, x, y = raw
    y += Y_BOW * (x - X_POINTS[1][0]) ** 2
    return tag, calibrate(x, X_POINTS), calibrate(y, Y_POINTS)


def arrow_at(x, y):
    """Which arrow is at pad position (x, y)? The pad is split into thirds."""
    column = 0 if 0 <= x < 1 / 3 else 1 if x <= 2 / 3 else 2 if x <= 1 else None
    row = 0 if 0 <= y < 1 / 3 else 1 if y <= 2 / 3 else 2 if y <= 1 else None
    return {(0, 1): "L", (2, 1): "R", (1, 2): "U", (1, 0): "D"}.get((column, row))


# The thresholds that were here before the calibration above, written for the raw numbers
# (they only suit raw x, y, not the calibrated pad positions):
#def arrow_at(x, y):
#    column = 0 if (0.2 <= x < .3) else 1 if x <= 0.5 else 2 if x <= 0.65 else None
#    row = 0 if .43 <= y <= .48 else 1 if y <= 0.6 else 2 if y <= 0.72 else None
#    return {(0, 1): "L", (2, 1): "R", (1, 2): "U", (1, 0): "D"}.get((column, row))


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
