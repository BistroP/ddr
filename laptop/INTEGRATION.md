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
`sensors.py` turns a line into a pad position (0..1 each way) and then into an arrow.

Try it alone first: `python3 laptop/sensors.py`. Then put a tag on each arrow and check that
the name matches. It also prints how many readings arrive per second.

**Assumed anchor positions**, from the numbers in `Anchor1.ino` with x = right and y = up:

| Anchor | Position | On the pad |
|---|---|---|
| anchor1 | 0, 0 | bottom-left corner |
| anchor2 | 0, 32 in | top-left corner |
| anchor3 | 42 in, 17 in | off the right side, halfway up |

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
