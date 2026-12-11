# Playing the RSLK charts with live announcements

On the configured Mac, double-click **Listen for arrows.command** and leave its Terminal window open. In StepMania, select **RSLK Practice** (Beginner) to test six single taps or **RSLK Duet** (Easy) to test simultaneous arrows. Play at the normal 1× music rate using the keyboard or pad. The receiver stays open between rounds. Press Control-C in Terminal to stop it.

Both charts start the shared `charts/announce.lua` at beat zero through their `#FGCHANGES` entry. The script reads the selected chart’s tap groups and the live song clock. On the first game update within three song seconds of a hit, it sends one JSON text message over a local WebSocket. Arrows due together share a message. A new round opens a new connection and restarts the sequence numbers.

```json
{"seq":5,"song_ms":15295,"hit_ms":18294,"arrows":["DOWN","UP"]}
```

Both times are milliseconds on StepMania’s song clock. The receiver prints their difference as the lead at send time. It listens on `127.0.0.1:9149` and reads no chart files. A complete Duet round produces 21 groups and 26 arrows. If the receiver starts late, it can receive upcoming groups after connection, and elapsed hits are skipped.

## Setting up another Mac

1. Use the project's StepMania `5_1-new` build with the original Goin’ Under song installed. Copy the contents of `charts/` into `~/Library/Application Support/StepMania/Songs/RSLK/`. Place `announce.lua` beside the two song folders.
2. With StepMania closed, add `127.0.0.1` to the comma-separated `HttpAllowHosts` setting in `~/Library/Preferences/StepMania/Preferences.ini`. Keep the existing entries and ensure `HttpEnabled=1`.
3. Use Python with `websockets==12.0`. Run `python receiver.py` from this folder. If updating either chart, reload songs and courses in StepMania before playing.
