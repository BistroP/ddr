#!/usr/bin/env python3
"""The distance sensors: read each robot's position from anchor1, plugged in by USB.

    python3 laptop/sensors.py          each anchor's distance and each tag's position
    python3 laptop/sensors.py C        also what the distances should be with the tag at the
                                       centre (or U, D, L, R: on that arrow)
    add anchor1's port at the end if it is not found by itself

anchor1 works out both tags' positions and prints lines like
    Found position for tag1 - x: 0.53 y: 0.41
in metres from itself. main.py reads them through the functions below.
"""
import glob
import math
import os
import re
import select
import sys
import time

import arrows

# The pad's play area: 31 inches left to right, 32 inches bottom to top.
PAD_W_M = 0.7874
PAD_H_M = 0.8128

# Where the anchors really are, as pad positions (0..1 from the bottom-left corner):
# anchor1 bottom middle, anchor2 top left, anchor3 top right. Change these if you move them.
ANCHORS = [(0.5, 0.0), (0.0, 1.0), (1.0, 1.0)]

# How far each anchor's antenna is ABOVE the tag's antenna, in metres (anchor1, 2, 3).
# A raised anchor measures a slanted distance, longer than the distance along the floor.
# floor distance = sqrt(measured distance squared - height squared). 0 = same height as the tag.
ANCHOR_HEIGHTS_M = [0.0127, 0.0127, -0.0127]

# Where Anchor1.ino *thinks* they are, in metres (position_self, position_B, position_C).
# Change these only if that sketch is edited and flashed again.
FIRMWARE_ANCHORS = [(0.0, 0.0), (0.0, 0.8128), (1.0668, 0.4318)]

NAMES = {"U": "UP", "D": "DOWN", "L": "LEFT", "R": "RIGHT"}
LINE = re.compile(r"Found position for (tag\d) - x: (-?[\d.]+) y: (-?[\d.]+)")


# "Range: 0.53 m ..." is anchor1's own distance; "Range from: 2 = 0.64" is another anchor's.
RANGE = re.compile(r"Range(?: from: (\d) =|:) (-?[\d.]+)")
SPOTS = {"C": (1 / 2, 1 / 2), "U": (1 / 2, 5 / 6), "D": (1 / 2, 1 / 6),
         "L": (1 / 6, 1 / 2), "R": (5 / 6, 1 / 2)}


def expected_distance(spot, anchor):
    """The distance an anchor (1, 2 or 3) should measure to a tag at a spot on the pad."""
    (sx, sy), (ax, ay) = SPOTS[spot], ANCHORS[anchor - 1]
    along_floor = math.hypot((sx - ax) * PAD_W_M, (sy - ay) * PAD_H_M)
    return math.hypot(along_floor, ANCHOR_HEIGHTS_M[anchor - 1])


def trilaterate(anchors, squares):
    """The point whose squared distances to the three anchors differ as 'squares' do."""
    (x1, y1), (x2, y2), (x3, y3) = anchors
    d1, d2, d3 = squares
    a, b = 2 * (x2 - x1), 2 * (y2 - y1)
    c = d1 - d2 - x1 * x1 + x2 * x2 - y1 * y1 + y2 * y2
    d, e = 2 * (x3 - x2), 2 * (y3 - y2)
    f = d2 - d3 - x2 * x2 + x3 * x3 - y2 * y2 + y3 * y3
    return (c * e - f * b) / (e * a - b * d), (c * d - a * f) / (b * d - a * e)


def correct(x, y):
    """anchor1's (x, y) in metres -> the pad position, using where the anchors really are.

    anchor1 solved for (x, y) from the three distances using FIRMWARE_ANCHORS. So the
    distances can be worked back out from (x, y), and solved again with the real anchors.
    Each squared distance loses the anchor's height squared: that leaves the distance along
    the floor (anchor1 treated all three anchors as level)."""
    squares = [(x - ax) ** 2 + (y - ay) ** 2 - height ** 2
               for (ax, ay), height in zip(FIRMWARE_ANCHORS, ANCHOR_HEIGHTS_M)]
    metres = [(ax * PAD_W_M, ay * PAD_H_M) for ax, ay in ANCHORS]
    px, py = trilaterate(metres, squares)
    return px / PAD_W_M, py / PAD_H_M


def parse(line):
    """'Found position for ...' -> (tag, x, y) with x and y as pad positions, else None."""
    found = LINE.search(line)
    if not found:
        return None
    return (found[1], *correct(float(found[2]), float(found[3])))


def arrow_at(x, y):
    """Which arrow is at pad position (x, y)? The pad is split into thirds."""
    column = 0 if 0 <= x < 1 / 3 else 1 if x <= 2 / 3 else 2 if x <= 1 else None
    row = 0 if 0 <= y < 1 / 3 else 1 if y <= 2 / 3 else 2 if y <= 1 else None
    return {(0, 1): "L", (2, 1): "R", (1, 2): "U", (1, 0): "D"}.get((column, row))


# Text that only anchor1 prints (the other boards are also USB serial ports).
ANCHOR1_SAYS = (b"Found position for", b"Range from:", b"Active session")


def open_port(port="auto"):
    """Open anchor1's port. With "auto", listen to every serial port until one sounds like it."""
    if port != "auto":
        return arrows.open_port(port)
    ports = sorted(glob.glob("/dev/cu.usbserial*") + glob.glob("/dev/cu.wchusbserial*")
                   + glob.glob("/dev/cu.SLAB_USBtoUART*"))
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
                    latest[tag] = (x, y)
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
            x, y = latest[tag]
            rate = counts.get(tag, 0) / (now - since)
            name = NAMES.get(arrow_at(x, y), "no arrow")
            print(f"{tag}  x={x:5.2f} y={y:5.2f}  {name:8}  {rate:4.1f} readings/s")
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
