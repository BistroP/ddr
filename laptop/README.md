# Arrow demo: the robot drives to the arrow you press

Status: built and tested on a laptop with stand-ins for the hardware. **Not yet run on the robot.**

Start the robot on the **centre** of the pad, **facing the up arrow**. The arrow positions are
`ARROW_X_MM`, `ARROW_UP_MM` and `ARROW_DOWN_MM` in `msp432/arrows/arrows.c` (31 x 32 inch play area split into thirds).

| Section | Files |
|---|---|
| 1. Arrow keys drive the robot | `msp432/arrows/arrows.c`, `link.c`, `link.h`; `buckler/arrows/main.c`; `laptop/arrows.py` |
| 2. Presses and timing | `laptop/main.py`, plus the robot and Buckler files above |
| Distance sensors | `PositionData149DDR/` (separate repo): `examples/PositionCode/`, `flash.sh` |

Source the tools first in each terminal: `source ~/eecs149-ddr/buckler-blink/paths.txt`

## Step 1: over the USB cable

Tests the driving. No Buckler or Bluetooth involved, nothing to install. Keep the robot **on
blocks** the first time.

    cd ~/eecs149-ddr/msp432/arrows && make flash                  # LaunchPad USB, chassis on
    python3 ~/eecs149-ddr/laptop/arrows.py --usb               # same cable

**Turning only:** run `make APP=turn flash` there instead. Left and right arrows turn the robot 90
degrees on the spot (`msp432/arrows/turn.c`); it does not drive. The laptop commands are the same.

## Step 2: over Bluetooth

    cd ~/eecs149-ddr/buckler/arrows && make flash              # nRF DK USB
    pip install bleak                               # once
    python3 ~/eecs149-ddr/laptop/arrows.py                     # no cables to the robot

macOS asks once to let the terminal use Bluetooth. The Buckler shows `laptop linked` when
connected. Flashing this replaces `coords` on that DK.

Keys: arrows, `c` centre, space stop, `z` robot is back on the centre facing up, `q` quit.

## Section 2: presses and timing

On arriving at an arrow the robot sends `PRESS`, the Buckler shows `PRESS!`, and `main.py` prints
PASS if it was the arrow due within 1 s, otherwise NP. Flash the robot and Buckler as in steps 1
and 2, then run `main.py` **instead of** `arrows.py`:

    python3 ~/eecs149-ddr/laptop/main.py --slow 2              # robot over Bluetooth
    python3 ~/eecs149-ddr/laptop/main.py --usb --slow 2        # robot on the USB cable

Put the robot on the centre facing up, press `z`, then `g`. The laptop sends each arrow itself,
2.4 s before it is due (`LEAD_S`). Space stops the song. `--manual` lets you drive with the arrow
keys instead. Moves took 2.0 to 2.9 s, so at full speed (arrows 2 s apart) it cannot keep up.
Without sensors the position is the robot's own wheel estimate, so PASS only means the robot
*believes* it got there.

With the distance sensors, add `--uwb`. Plug `anchor1` into the laptop, power the other anchors
and `tag1`, and close any serial monitor:

    cd ~/eecs149-ddr/PositionData149DDR
    ./flash.sh anchor1        # likewise anchor2, anchor3, tag1; only needed once
    python3 ~/eecs149-ddr/laptop/main.py --slow 2 --uwb

Check the sensors on their own first with `python3 ~/eecs149-ddr/laptop/sensors.py`. How the
pieces connect, and where the anchors are assumed to be, is in [INTEGRATION.md](INTEGRATION.md).

### The DDR-style view

Add `--view` and `main.py` opens a page in the browser that shows the song like DDR / StepMania:
arrows scroll up to the receptors, the pad on the right shows where the robot is (green dot =
sensors, amber = wheels only), each press is judged on screen, and a miss says what the sensors
and the wheels each thought. Keys in the page: `+` / `-` scroll speed, `c` arrow colours, `f`
fullscreen. The page reconnects by itself and catches up if you reload it mid-song.

    python3 ~/eecs149-ddr/laptop/main.py --uwb --slow 3 --view

To work on the look without the robot, `python3 ~/eecs149-ddr/laptop/view.py --demo` plays a
made-up song through the real `Game` with a simulated robot (mostly on time, sometimes late,
wrong or stuck). `view.py` serves the page on `localhost` only; all drawing is in `view.html`,
and `main.py` only calls `Game.emit(...)` (events are listed at the top of `view.py`).

## If it does not work

- `No robot answered` with `--usb`: flash `msp432/arrows`, switch the chassis on, and check the
  RXD and TXD jumpers on the LaunchPad's J101 are fitted.
- Works over USB but not Bluetooth: check P0.08 to P3.2 (commands), P0.06 to P3.3 (replies), GND.
- `ERR stall`, `ERR noturn`, `ERR drift`: the encoders do not show the expected motion.
- Lands in the wrong place: check `COUNTS_PER_REV` in `msp432/drive/odom.c` (per robot).
  Error also builds up over many moves; put the robot on the centre and press `z`.

## Connecting the game later

The game already has a place for this: `Coordinator::send` in `149Mania/src/Coordinator.h`
hands out each arrow with its robot number and deadline. The robot's `AT <arrow> <ms>` reply
is the travel time a planner needs.
