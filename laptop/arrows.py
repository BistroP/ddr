#!/usr/bin/env python3
"""Drive the robot with the arrow keys.

    python3 laptop/arrows.py --usb   over the LaunchPad's USB cable (nothing to install)
    python3 laptop/arrows.py         over Bluetooth (needs: pip install bleak)

Keys: arrows = go to that arrow, c = centre, space = stop,
      z = "the robot is on the centre facing up now", q = quit.
"""
import argparse
import asyncio
import contextlib
import glob
import os
import select
import sys
import termios
import time
import tty

KEYS = {b"\x1b[A": "U", b"\x1b[B": "D", b"\x1b[D": "L", b"\x1b[C": "R",
        b"c": "C", b" ": "S", b"z": "Z"}
COMMAND_UUID = "5f0a0002-7d2c-4b8e-9a31-c2d4e6f81a5b"
STATUS_UUID = "5f0a0003-7d2c-4b8e-9a31-c2d4e6f81a5b"
REPLIES = ("GOING", "AT", "ERR", "STOPPED", "ZEROED", "HELLO")


def is_reply(line):
    """A message worth showing. The wire to the Buckler sometimes garbles bytes."""
    return line.split(" ")[0] in REPLIES


def parse_keys(data, keys=KEYS):
    """Turn raw terminal bytes into command letters; None means quit."""
    commands, i = [], 0
    while i < len(data):
        size = 3 if data.startswith(b"\x1b[", i) else 1
        key = data[i:i + size].lower() if size == 1 else data[i:i + size]
        i += size
        if key == b"q":
            commands.append(None)
        elif key in keys:
            commands.append(keys[key])
    return commands


@contextlib.contextmanager
def single_keys():
    """Deliver each key press at once, without waiting for Return."""
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd) if os.isatty(fd) else None
    if saved:
        tty.setcbreak(fd)
    try:
        yield fd
    finally:
        if saved:
            termios.tcsetattr(fd, termios.TCSADRAIN, saved)


# ---- USB cable ----------------------------------------------------------------------------

def open_port(path):
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    tty.setraw(fd)
    attrs = termios.tcgetattr(fd)
    attrs[2] |= termios.CLOCAL | termios.CREAD
    attrs[4] = attrs[5] = termios.B115200
    termios.tcsetattr(fd, termios.TCSANOW, attrs)
    return fd


def answers(fd):
    os.write(fd, b"GO ?\n")
    seen, until = b"", time.time() + 0.7
    while time.time() < until:
        if select.select([fd], [], [], 0.1)[0]:
            seen += os.read(fd, 1024)
            if b"HELLO arrows" in seen:
                return True
    return False


def find_robot(port):
    # Skip the nRF DK's port (J-Link serial numbers start 00068): it shares the robot's wires.
    paths = [port] if port else [p for p in sorted(glob.glob("/dev/cu.usbmodem*"))
                                 if "00068" not in p]
    for path in paths:
        try:
            fd = open_port(path)
        except OSError as error:
            print(f"{path}: {error}")
            continue
        if answers(fd):
            print(f"Robot found on {path}")
            return fd
        os.close(fd)
    sys.exit("No robot answered. Is the LaunchPad plugged in and flashed from msp432/arrows, "
             f"with chassis power on? Tried: {paths or 'no /dev/cu.usbmodem* ports'}")


def run_usb(port):
    robot = find_robot(port)
    pending = b""
    with single_keys() as keyboard:
        print(__doc__.split("Keys:")[1].strip())
        while True:
            ready = select.select([keyboard, robot], [], [])[0]
            if keyboard in ready:
                data = os.read(keyboard, 64)
                if not data:
                    return
                for command in parse_keys(data):
                    if command is None:
                        os.write(robot, b"GO S\n")
                        return
                    os.write(robot, f"GO {command}\n".encode())
                    print(f"sent {command}")
            if robot in ready:
                chunk = os.read(robot, 1024)
                if not chunk:
                    sys.exit("The robot's port closed.")
                pending += chunk
                *lines, pending = pending.split(b"\n")
                for line in lines:
                    text = line.decode(errors="replace").strip()
                    if is_reply(text):
                        print(text)


# ---- Bluetooth ----------------------------------------------------------------------------

async def run_ble(name):
    try:
        from bleak import BleakClient, BleakScanner
    except ImportError:
        sys.exit("Bluetooth needs the bleak package:  pip install bleak")

    print(f"Looking for {name} ...")
    device = await BleakScanner.find_device_by_filter(
        lambda dev, adv: adv.local_name == name, timeout=15)
    if device is None:
        sys.exit(f"{name} not found. Is the Buckler flashed with buckler/arrows and powered?")

    queue = asyncio.Queue()
    async with BleakClient(device, disconnected_callback=lambda _: queue.put_nowait(None)) as robot:
        def show(_, data):
            text = data.decode(errors="replace").strip()
            if is_reply(text):
                print(text)

        await robot.start_notify(STATUS_UUID, show)
        with single_keys() as keyboard:
            def on_key():
                data = os.read(keyboard, 64)
                for command in parse_keys(data) if data else [None]:
                    queue.put_nowait(command)

            loop = asyncio.get_running_loop()
            loop.add_reader(keyboard, on_key)
            print("Connected.", __doc__.split("Keys:")[1].strip())
            while True:
                command = await queue.get()
                if command is None:
                    break
                await robot.write_gatt_char(COMMAND_UUID, command.encode(), response=True)
                print(f"sent {command}")
            loop.remove_reader(keyboard)
            if robot.is_connected:
                await robot.write_gatt_char(COMMAND_UUID, b"S", response=True)
            else:
                print("Disconnected.")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--usb", action="store_true", help="use the LaunchPad's USB cable")
    parser.add_argument("--port", help="serial port for --usb, if not found automatically")
    parser.add_argument("--robot", type=int, default=1, help="robot number for Bluetooth")
    args = parser.parse_args()
    try:
        if args.usb:
            run_usb(args.port)
        else:
            asyncio.run(run_ble(f"DDR-Robot{args.robot}"))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
