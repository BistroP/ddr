"""Print the upcoming tap groups sent by StepMania on this Mac."""

import asyncio
import json
import sys

from websockets.exceptions import ConnectionClosed
from websockets.legacy.server import serve


async def receive(socket):
    print("StepMania connected. Waiting for upcoming arrows.", flush=True)
    count = arrows = 0
    try:
        async for message in socket:
            event = json.loads(message)
            sent = event["song_ms"] / 1000
            due = event["hit_ms"] / 1000
            directions = " + ".join(event["arrows"])
            count += 1
            arrows += len(event["arrows"])
            print(
                f'#{event["seq"]:02}  Song {sent:6.3f}s   {directions:<13} '
                f'due {due:6.3f}s   lead {due - sent:.3f}s',
                flush=True,
            )
    except ConnectionClosed:
        pass
    finally:
        print(f"Connection closed. Received {count} groups, {arrows} arrows.", flush=True)


async def main():
    async with serve(receive, "127.0.0.1", 9149, origins=["ws://127.0.0.1:9149"], max_size=4096):
        print("Listening on 127.0.0.1:9149. Play RSLK Practice or RSLK Duet in StepMania.", flush=True)
        await asyncio.Future()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    except OSError as error:
        sys.exit(f"Could not start the receiver: {error}")
