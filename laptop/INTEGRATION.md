# How the pieces connect

The laptop is the middle of everything. There is one main program, `laptop/main.py`.

    tag1, tag2  ))radio((  anchor1, anchor2, anchor3
                                  |
                          anchor1 --USB, text lines--> main.py --Bluetooth--> Buckler --wire--> robot
                                                          ^  |
                                                          |  v   (not built yet)
                                                         DDRobots game

## Sensors to main.py (built, not yet tried with the real sensors)

The anchors measure distances. `anchor1` collects all three, works out x and y itself and
prints one line of text per position on its USB port:

    Found position for tag1 - x: 0.53 y: 0.41

So the laptop needs no radio code and no wiring to the ESP32s: plug `anchor1` in and read lines.
`sensors.py` turns a line into a pad position and then into an arrow.

Try it alone first: `python3 laptop/sensors.py`. Then put a tag on each arrow and check that
the name matches. It also prints how many readings arrive per second.

**Pad positions.** x and y run (0, 0) -> (1, 1) over the white play area: (0, 0) is its bottom-left
corner, (1, 1) the top-right, and the top edge is the top of the up-arrow area, not the end of the
mat (the last ~4.4 in towards sensors 2 and 3 is not play area). A position is where the TAG (the
robot's middle) is, so with the robot's wheel on the edge the tag is still `TAG_MARGIN` in.

**Calibration.** The sensors read short, so what anchor1 prints ("raw" x, y) is squeezed (raw y
only spans about 0.45..0.72 over the whole pad). `sensors.py` turns the raw numbers into pad
positions with `X_POINTS` and `Y_POINTS` (low edge, middle, high edge; straight lines between),
plus `Y_BOW`, a small correction because the raw y dips toward the left and right sides.
To redo a point, run `python3 laptop/sensors.py`, put the robot there and read the `(raw x y)`
printed on the tag line. `PAD_W_M` and `PAD_H_M` stay 1; the real size is `PLAY_W_M` and
`PLAY_H_M`, used for the robot's wheel estimate and the "should be" check.

**Close range.** A sensor reads 0.00 m when the tag is closer than roughly 0.3-0.4 m to it
(anchor1 reads 0.00 even at the pad centre), and the position is then less accurate. This is
worst for the down arrow, which is close to anchor1. The calibration cannot recover it.

**Anchor positions in the firmware.** `Anchor1.ino` has the anchors' positions in **metres**
(`position_self` = anchor1, `position_B` = anchor2, `position_C` = anchor3). anchor1 solves the raw
position from those. After editing them, reflash anchor1 (`./flash.sh anchor1`) and redo the
calibration points. `ANCHORS` in `sensors.py` (pad fractions, a rough guess) is only used by the
`sensors.py C` "should be" check.

## main.py to robot (built; turning has been run on the robot)

One letter over Bluetooth (`U D L R C S Z`). The Buckler sends the robot `GO L` and passes its
replies back: `GOING L`, `AT L 2140`, `PRESS x y`.

## main.py and the game (not built)

The game already has the two places to connect (`149Mania/src`):

- `Round::sensor(lane, time, state)`: tell the game a square is occupied. It forgets after
  250 ms (`themes/settings.lua`), so this has to be repeated while the robot stays there.
- `Coordinator::send`: called with each arrow 3 s before it is due (robot, lane, time).

The simplest join is small text messages between the two programs on the same laptop:

    main.py -> game    OCC <lane> <0 or 1>
    game -> main.py    GO <robot> <lane> <seconds until due>

Sending "seconds until due" means the two programs never have to agree on a clock.

## Unknowns to measure

- **Sensor error.** An arrow square is about 26 x 27 cm. If readings wander more than about
  10 cm, presses near an edge will be wrong.
- **Sensor rate.** The game needs a reading at least every 250 ms.
- **Travel time.** The `AT` reply gives it. The game warns 3 s ahead.
