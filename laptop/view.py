#!/usr/bin/env python3
"""A DDR / StepMania style view of the song, in the browser: arrows scroll up to the receptors,
the pad shows where the robot is, and every press is judged on screen.

    python3 laptop/main.py --uwb --slow 3 --view    the real thing: main.py opens the view itself
    python3 laptop/view.py --demo                   a made-up song with no robot, to try the look
    python3 laptop/view.py --demo --slow 3 --port 8150

main.py calls Viewer.emit(kind, **data) for each thing that happens. The Viewer serves view.html
and streams those events to the browser (Server-Sent Events, so there is nothing to install).
The browser does all the drawing, so changing the look means editing view.html only.

The events (all also carry "type"):
    song    began (wall clock, ms), slow, window (s), lead (s), song [{arrow, due}] (due in s)
    pos     x, y (pad position 0..1), source ("sensors" or "wheels"), arrow (zone letter or None)
    go      idx: the laptop just sent that arrow to the robot
    press   idx (song index, None if nothing was due), t (s into the song), x, y, source, arrow
    result  idx, ok; and when ok: late (s, + is late), source
    wrong   idx, pressed (what the judge saw: zone letter or None), wheels (what the wheels said),
            source: a press that was judged but was not the arrow due
    end     passed, total
    stop    the song was stopped with space
"""
import argparse
import asyncio
import json
import os
import random
import time
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 8149
KEEPALIVE_S = 10


class Viewer:
    """Serves view.html on localhost and streams the game's events to every open browser."""

    def __init__(self):
        self.clients = set()   # one queue per open browser
        self.song = None       # the last "song" event and what happened after it, replayed to a
        self.history = []      # browser that opens (or reloads) in the middle of a song
        self.last_pos = None
        self.url = None

    def emit(self, kind, **data):
        event = {"type": kind, **data}
        if kind == "song":
            self.song, self.history = event, []
        elif kind == "pos":
            self.last_pos = event
        else:
            self.history.append(event)
            del self.history[:-1000]
        for queue in self.clients:
            queue.put_nowait(event)

    async def serve(self, port=PORT):
        """Start listening on this machine only. Takes the next port up if one is busy."""
        for p in range(port, port + 10):
            try:
                self.server = await asyncio.start_server(self._handle, "127.0.0.1", p)
            except OSError:
                continue
            self.url = f"http://localhost:{p}/"
            return self.url
        raise OSError(f"ports {port}-{port + 9} are all busy")

    def open_browser(self):
        webbrowser.open(self.url)

    async def _handle(self, reader, writer):
        try:
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 5)
            path = head.split(b" ", 2)[1].decode(errors="replace").split("?")[0]
            if path == "/events":
                await self._stream(writer)
            elif path in ("/", "/index.html"):
                with open(os.path.join(HERE, "view.html"), "rb") as page:
                    self._reply(writer, "200 OK", "text/html; charset=utf-8", page.read())
            else:
                self._reply(writer, "404 Not Found", "text/plain", b"not found")
            await writer.drain()
        except (asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError,
                IndexError, OSError):
            pass  # a browser that went away, or something that was not a browser
        finally:
            writer.close()

    @staticmethod
    def _reply(writer, status, kind, body):
        writer.write(f"HTTP/1.1 {status}\r\nContent-Type: {kind}\r\nContent-Length: {len(body)}\r\n"
                     f"Cache-Control: no-store\r\nConnection: close\r\n\r\n".encode() + body)

    async def _stream(self, writer):
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-store\r\n"
                     b"Connection: keep-alive\r\n\r\nretry: 1000\n\n")
        queue = asyncio.Queue()
        for event in ([self.song] if self.song else []) + self.history + (
                [self.last_pos] if self.last_pos else []):
            queue.put_nowait({**event, "replay": True})
        self.clients.add(queue)
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), KEEPALIVE_S)
                    writer.write(b"data: " + json.dumps(event).encode() + b"\n\n")
                except asyncio.TimeoutError:
                    writer.write(b": keep-alive\n\n")
                await writer.drain()
        finally:
            self.clients.discard(queue)


async def demo(slow, port, open_it):
    """Play a made-up song forever through the real Game, so the view can be tried without a robot.
    A simulated robot drives to each arrow it is sent: mostly on time and on the arrow, sometimes
    late, sometimes on the wrong arrow, sometimes it never gets there."""
    import main
    from sensors import PLAY_H_M, PLAY_W_M

    viewer = Viewer()
    url = await viewer.serve(port)
    print(f"DDR view: {url}   (demo, --slow {slow:g})")
    if open_it:
        viewer.open_browser()
    game = main.Game(slow=slow, say=print, emit=viewer.emit)
    spots = {"U": (0.5, 0.84), "D": (0.5, 0.15), "L": (0.16, 0.5), "R": (0.84, 0.5)}

    def robot_says(word, x, y, now):
        """What the robot reports: its wheel estimate, in mm from the centre."""
        game.robot_line(f"{word} {round((x - 0.5) * PLAY_W_M * 1000)} "
                        f"{round((y - 0.5) * PLAY_H_M * 1000)}", now)

    while not viewer.clients:
        await asyncio.sleep(0.2)
    await asyncio.sleep(1.5)
    pos, move, restart_at, last_sensor, last_pos = [0.5, 0.5], None, None, 0.0, 0.0
    game.start(time.monotonic())
    while True:
        now = time.monotonic()
        if move:
            arrow, t0, dur, a, b, mode = move
            k = min(1.0, (now - t0) / dur)
            ease = k * k * (3 - 2 * k)
            pos = [a[0] + (b[0] - a[0]) * ease, a[1] + (b[1] - a[1]) * ease]
            if k >= 1.0:
                move = None
                if mode != "stall":
                    robot_says("PRESS", *pos, now)
        if now - last_sensor >= 0.08:  # about 12 sensor readings a second, a little noisy
            last_sensor = now
            x, y = pos[0] + random.gauss(0, 0.02), pos[1] + random.gauss(0, 0.02)
            game.uwb, game.uwb_at = (x, y), now
            game.readings = (game.readings + [(now, x, y)])[-40:]
        if now - last_pos >= 0.1:
            last_pos = now
            robot_says("POS", *pos, now)
        game.tick(now)
        command = game.next_command(now)
        if command:
            roll = random.random()
            mode = "ok" if roll < 0.78 else "late" if roll < 0.88 else "wrong" if roll < 0.95 else "stall"
            target = spots[command if mode != "wrong" else random.choice(
                [a for a in spots if a != command])]
            dur = random.uniform(3.9, 4.8) + (2.5 if mode == "late" else 0)
            move = (command, now, dur, tuple(pos), target, mode)
        if game.began is None:
            if restart_at is None:
                restart_at = now + 8
            elif now >= restart_at:
                restart_at, pos, move = None, [0.5, 0.5], None
                game.start(now)
        await asyncio.sleep(0.02)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--demo", action="store_true", help="play a made-up song, no hardware")
    parser.add_argument("--slow", type=float, default=3.0, help="stretch the demo song")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--no-open", action="store_true", help="do not open the browser")
    args = parser.parse_args()
    if not args.demo:
        parser.error("run main.py --view for the real thing, or add --demo here")
    try:
        asyncio.run(demo(args.slow, args.port, not args.no_open))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
