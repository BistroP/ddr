# Project review, 2026-12-17

Written by Claude from the code, the run logs and a short listen to the anchors. No code or
firmware was changed. Tags: **measured** (seen on hardware or in a log), **read** (in the code),
**inferred** (fits the evidence, not yet tested).

## 1. What actually runs

```
tag1 <~UWB~> anchor1, anchor2, anchor3
                 |
              anchor1 --USB--> laptop/main.py <--Bluetooth--> buckler/arrows <--wire--> msp432/arrows
                                 |  judges PASS / NP
                                 +--> laptop/view.py + view.html (the DDR screen)
```

The live path is `PositionData149DDR` (Anchor1-3, Tag1), `laptop/`, `buckler/arrows`,
`msp432/arrows`, and `board/motor/uart/encoder/odom` from `msp432/drive`.

### Measured positions (yours, 2026-12-17)

Pad coordinates: (0, 0) is the bottom-left of the white play area, (1, 1) the top-right. The area
is 31 in wide and 36 in less 11 cm tall (0.787 x 0.803 m).

| | where |
|---|---|
| anchor1 | about 8 cm from (0.5, 0); direction not stated |
| anchor2 | 4 cm in x and 17 cm in y from (0, 1), read here as left and above |
| anchor3 | the same from (1, 1), read here as right and above (assumed mirror of anchor2) |

## 2. Why it feels incoherent

- **Two games that do not talk.** `149Mania/` (StepMania, two-robot coordinator) takes no robot or
  sensor input. `laptop/main.py` is the real judge and knows one robot.
- **Old demos sit beside live code:** `msp432/drive/{demo,square,hello,wheeltest,enctest,esp}.c`,
  `msp432/blink`, `msp432/arrows/turn.c`, `buckler/{coords,receiver,serial_hello,common}`, `esp32/`.
- **Live robot code is in a demo folder** (`msp432/drive`).
- **The docs describe an earlier project.** `README.md` status is dated 11-20 and says the Buckler
  cannot send commands. `laptop/README.md` says it never ran on the robot. `HOW-IT-WORKS.md` is
  mostly about the square demo.
- **The same facts live in several places.** Anchor positions are in both `Anchor1.ino` and
  `sensors.py`, with different numbers. Pad size is repeated across laptop and robot code.
- **A fresh clone is incomplete (read).** `PositionData149DDR` is recorded as a submodule but there
  is no `.gitmodules`, so it clones as an empty folder.
- **Leftovers:** `__pycache__` is committed; `main.py` carries commented-out copies of `press()` and
  `tick()`.
- **Demo-day work is uncommitted** in both repos.

## 3. Problems, most serious first

### Position sensing

1. **Ranges read short (the "30 cm blind spot").** It is not really a blind spot: every range comes
   out roughly 20-30 cm too small, and anything that would go below zero is clamped to 0 (read).
   - With your anchor positions, the calibration points in `sensors.py` are missed by 9-10 cm rms if
     the ranges are right, and by 1.8-2.0 cm if anchor1, 2 and 3 read short by about 24-31, 31 and
     24 cm (inferred; assumes the robot sat where the calibration notes say).
   - One still reading (0.26, 0.40, 0.505 m) is consistent only if all three are 21-25 cm short, with
     the tag at pad (0.40, 0.53-0.59). Both results hold whichever way anchor1's 8 cm goes (inferred).
   - The library's range-bias correction *subtracts* 19.8 cm at our signal strength (-55 to -59 dBm,
     measured). `thotro/arduino-dw1000`, which our library (F-Army `arduino-dw1000-ng`, archived) was
     forked from, applies the same table the other way. A stronger signal stamps the arrival early,
     which makes close ranges read short, so adding distance is the direction that fits. Our copy
     has the sign wrong. Decawave's APS014, Table 3, subtracts the same kind of bias value (read).
   - anchor1-3 and tag1 still use the library example's antenna delay, 16436: never calibrated (read).
2. **Boards stall and stay stalled (measured).** anchor2 and anchor3 were silent until restarted.
   After `./flash.sh reset` all three ranged at about 9 per second with 2-3 cm noise.
   `reset_boards()` exists in `sensors.py`, but nothing calls it.
3. **A dropped USB port is never reopened (read, and seen on demo day).**
4. **The calibration tables hide problem 1.** They stretch x by about 1.4 and y by about 2.2, and
   noise is stretched with them. Redo them after fixing 1.
5. **`arrow_at` rejects anything outside 0..1.** 7 of the 9 NPs in the last full run were DOWN
   presses reading at or just below zero.
6. **The code's anchor positions differ from yours.** `sensors.py` has anchor2 and anchor3 off by
   8 and 11 cm, so its "should be" distances are wrong. The anchor spacing in `Anchor1.ino` differs
   by 6-16 cm at worst, depending on which way anchor1's 8 cm goes.

### Timing and judging

1. A full move takes 4.1-5.3 s, but arrows are sent 2.4 s early (measured from the log).
2. `MOVE_LIMIT_S` is 4.0 s, shorter than a move: at `--slow 2` or faster the next arrow cuts it off.
3. The next arrow can be sent while the last press is still being judged.
4. A repeated arrow presses the moment it is sent (about 2.3 s early): NP at `--slow 2` or faster.
5. With silent sensors, a press passes on the wheel estimate, which is essentially the target the
   robot was told to go to. It should read "unverified", not PASS.
6. Over Bluetooth the Buckler forwards `PRESS` but not `POS`, so without sensors the laptop's robot
   position (and the dot on the DDR screen) only moves at presses (read).

### Robot

1. Drive 25% and turn 20% are too slow for real tempo.
2. The firmware's millisecond clock runs about 12% slow (measured), so `AT` times and timeouts are
   off.
3. It steers by wheel encoders only. The sensors never correct it.
4. `COUNTS_PER_REV` and `ROBOT_ID` are edited by hand per robot.

## 4. Order of work

0. Commit both repos as they are and tag it "demo day".
1. **Sensors.** Run the test below, fix the correction, calibrate the antenna delay, put the
   measured anchor positions in the code, redo calibration, then add auto-restart and port
   reconnect. A median filter is a small extra: range noise is already only 2-3 cm.
2. **Tidy.** Move old demos to `legacy/`, move shared robot code out of `drive/`, add
   `.gitmodules`, untrack `__pycache__`, and write one README for the live path.
3. **Laptop.** Split `main.py` (song, judge, input/output), add tests for judging, then fix the
   timing list.
4. **Pick one game:** keep `main.py` + view, or connect `149Mania`.
5. **Robot** speed and position correction, then two robots.

## Test for the short ranges

1. No setup needed. Run `python3 laptop/sensors.py` (it prints each anchor's median range), then
   tape the straight line from each anchor's antenna to the tag's antenna. Tape minus reading is
   that anchor's error. If the tag has not moved since the reading above, it should be near pad
   (0.40, 0.55), and the tape should show about 47-51, 61-65 and 72-76 cm.
2. In `PositionData149DDR/src/DW1000NgRanging.cpp`, change `range +=` to `range -=` on lines 73,
   75 and 79, then reflash the **three anchors**, which compute the ranges. `flash.sh` builds from
   this `src/` folder. Each reading should rise by about 40 cm, ending roughly 10-20 cm long.
3. Trim with antenna delay. One tick is about 4.7 mm, and a **higher** delay reads shorter. Change
   the tag for the shared part, then single anchors.
4. Check at 0.30, 1.00 and 1.50 m, then redo `X_POINTS` and `Y_POINTS`.

## Sources for the correction sign

- https://raw.githubusercontent.com/thotro/arduino-dw1000/master/src/DW1000.cpp
- https://raw.githubusercontent.com/thotro/arduino-dw1000/master/src/DW1000.h
- https://raw.githubusercontent.com/F-Army/arduino-dw1000-ng/master/src/DW1000NgRanging.cpp
- https://arxiv.org/pdf/1902.11085 (stronger signal shifts timestamps earlier)
- https://docs.rs/crate/dw1000/latest/source/src/range_bias.rs (same table, named as the bias:
  -19.8 cm at strong signal; the page does not show how it is applied)

## Calibration log, 2026-12-17 (applied and flashed to the anchors)

The "no code or firmware was changed" note at the top no longer holds from here on.

- `DW1000NgRanging.cpp`: the range correction is now subtracted (`range -=`), on all three anchors.
- Tag1 stays at 16436 as the reference.
- anchor1, tag 0.30 m away: read 0.07 before, 0.47 after the sign fix, 0.30 with delay 16472.
- anchor2: reads 0.93 at delay 16436; waiting for a taped distance.
- anchor3: reads 1.05 at delay 16436; waiting for a taped distance.
- Still to do: check anchor1 at about 1 m, redo `X_POINTS` and `Y_POINTS` in `laptop/sensors.py` (they
  were fitted to short readings, so the game will misjudge until then), and commit.
- Scaling removed: `sensors.py` now divides anchor1's metres by the play area's size. The taped anchor
  positions are in `Anchor1.ino` (flashed) and `ANCHORS_M`; anchor1 is assumed 8 cm *below* the
  bottom edge. `X_POINTS` and `Y_POINTS` no longer exist, so there is nothing to redo there.
  Positions stay wrong until anchor2 and anchor3 are tuned: with the tag 16 cm from anchor1, the
  output was (0.18, -0.07) m.
- anchor3 delay 16436 -> 16470 (it read 15-19 cm long at four UP spots). anchor2 stays at 16436,
  anchor1 at 16472.
- Spot checks after that change (tag position, error of the reported position): right edge of RIGHT
  4 cm, left edge of UP 6 cm, left edge of LEFT 6 cm, bottom edge of DOWN 3-5 cm, bottom right of
  UP 7 cm. Anchor errors were between -6 and +12 cm. Spots taken before the change were not repeated.
