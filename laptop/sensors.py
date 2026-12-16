#!/usr/bin/env python3
"""The distance sensors: read each robot's position from anchor1, plugged in by USB.

    python3 laptop/sensors.py          show where each tag is, twice a second
    python3 laptop/sensors.py PORT     if anchor1's port is not found by itself

anchor1 works out both tags' positions and prints lines like
    Found position for tag1 - x: 0.53 y: 0.41
in metres from itself. main.py reads them through the functions below.
"""
import glob
import os
import re
import select
import sys
import time

import arrows

# The pad's play area: 31 inches left to right, 32 inches bottom to top.
PAD_W_M = 0.7874
PAD_H_M = 0.8128

NAMES = {"U": "UP", "D": "DOWN", "L": "LEFT", "R": "RIGHT"}
LINE = re.compile(r"Found position for (tag\d) - x: (-?[\d.]+) y: (-?[\d.]+)")


def parse(line):
    """'Found position for ...' -> (tag, x, y) with x and y as pad positions, else None.

    A pad position runs 0..1 from the bottom-left corner. This takes the anchor coordinates
    written in Anchor1.ino as x = right and y = up, with anchor1 on the bottom-left corner.
    anchor2 is then 32 inches above it (the top-left corner) and anchor3 is off the right side
    (42 inches right, 17 up). If the anchors sit differently, change this function."""
    found = LINE.search(line)
    if not found:
        return None
    return found[1], float(found[2]) / PAD_W_M, float(found[3]) / PAD_H_M


def arrow_at(x, y):
    """Which arrow is at pad position (x, y)? The pad is split into thirds."""
    column = 0 if 0 <= x < 1 / 3 else 1 if x <= 2 / 3 else 2 if x <= 1 else None
    row = 0 if 0 <= y < 1 / 3 else 1 if y <= 2 / 3 else 2 if y <= 1 else None
    return {(0, 1): "L", (2, 1): "R", (1, 2): "U", (1, 0): "D"}.get((column, row))


def open_port(port="auto"):
    ports = [port] if port != "auto" else sorted(
        glob.glob("/dev/cu.usbserial*") + glob.glob("/dev/cu.wchusbserial*")
        + glob.glob("/dev/cu.SLAB_USBtoUART*"))
    if len(ports) != 1:
        sys.exit(f"Say which port anchor1 is on. Found: {ports or 'none'}")
    return arrows.open_port(ports[0])


def watch(fd):
    pending, latest, counts, other = b"", {}, {}, None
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
                if position:
                    tag, x, y = position
                    latest[tag] = (x, y)
                    counts[tag] = counts.get(tag, 0) + 1
                elif line:
                    other = line
        now = time.monotonic()
        if now - since < 0.5:
            continue
        for tag in sorted(latest):
            x, y = latest[tag]
            rate = counts.get(tag, 0) / (now - since)
            name = NAMES.get(arrow_at(x, y), "no arrow")
            print(f"{tag}  x={x:5.2f} y={y:5.2f}  {name:8}  {rate:4.1f} readings/s")
        if not any(counts.values()):
            print(f"no positions. anchor1 last said: {other or 'nothing'}")
        counts, since = {}, now


if __name__ == "__main__":
    try:
        watch(open_port(sys.argv[1] if len(sys.argv) > 1 else "auto"))
    except KeyboardInterrupt:
        pass
