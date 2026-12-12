# DDRobots

DDRobots is a macOS build of [StepMania](https://github.com/stepmania/stepmania/tree/7cbaff8ce2dcbede32dd3d6f3f2d8fafeafd674e) for the EECS 149 two-robot dance demo. The game plays the song, announces upcoming targets to an in-process coordinator and judges the squares you toggle. The entire demo runs in one app. No robot, UWB board, pad, Python process or network connection is needed during play.

## Run on macOS

The repository contains the source. Check the [build prerequisites](#build-prerequisites) first. From the root of your clone, run the following after your first checkout or after pulling updates.

```bash
cd 149Mania
./build.sh
./launch.sh
```

For later runs, use `./launch.sh` or double-click `149Mania/build/149Mania.app` in Finder. The launcher only builds if the app is missing. Quit the app before rebuilding to pick up changes to code, settings or charts.

The app displays **DDRobots**. The project folder, bundle path and Mac settings directory keep the original `149Mania` name. Look for **Robot Mode** and **Keyboard Mode** on the title screen. Click the window once if another app is active. StepMania uses keyboard navigation. Clicking a menu label only focuses the window.

| Where | Keys | Effect |
| --- | --- | --- |
| Title | Up / Down, Return | Highlight Robot Mode or Keyboard Mode, then open chart selection |
| Title | Esc | Quit |
| Select Chart | Left / Right | Choose **RSLK Duet** or **RSLK Practice** |
| Select Chart | Return / Esc | Play the highlighted chart / go back |
| Robot | A, S, W, D | Toggle LEFT, DOWN, UP, RIGHT independently |
| Robot | Space | Clear all squares immediately |
| Robot | P, R, Esc | Pause or resume, restart, return to the menu |
| Keyboard | Arrow keys | Tap on the beat with StepMania timing. Hold Esc to leave early. |
| Results | Return | Return to the menu after the transition |

**Try Practice first.** Press Return on Robot Mode. Use Right to switch from Duet to **RSLK Practice**, then press Return. Once the arrows appear, tap A once before 9 s and release the key. LEFT stays lit. The first two LEFT notes at about 9.15 and 13.72 s should both hit. Tap Space after the second and leave the board empty. Expect 2 hits, 4 misses and a best combo of 2.

**Showcase Duet.** Press Return on Robot Mode and again on **RSLK Duet**. The duration is measured to the last note, near 54.9 s. On the left, each robot has a target, a countdown and a deadline in song seconds. A plus sign indicates additional queued targets. Follow the moving notes in the middle. Only your key presses light the pad on the right. Gold squares are occupied. Watch the first DOWN + UP at about 18.29 s. Tap S but leave W off to see a partial hit. Before the LEFT + RIGHT at 27.44 s, clear the field and tap A and D. Both robots should share the deadline and both arrows should hit. Leave other squares empty to demonstrate misses. The game continues even if life runs out.

**Play by hand.** Press Down on the title to highlight Keyboard Mode, then press Return. Choose a chart with Left or Right and press Return. Use the arrow keys as the notes reach the targets. The pad on the right lights while you hold each key. The game uses StepMania's regular tap timing and scoring.

The hit times above are approximate. StepMania incorporates the local machine's timing offset. The on-screen values use the actual clock.

## Build prerequisites

Use macOS with Apple Command Line Tools (including Swift), Git, CMake, NASM, Python 3.9+ and a C++17 compiler. This project was tested on Apple silicon. The first build downloads StepMania and its dependencies from GitHub. If needed, install the Apple tools and use Homebrew for the other prerequisites.

```bash
xcode-select --install
brew install cmake nasm python
```

`build.sh` fetches the exact [upstream revision](upstream/revision) and submodules from the official StepMania repository, configures a native Release build, and signs the app locally. Subsequent runs reuse the checkout and compiled objects. Use `JOBS=3 ./build.sh` to reduce parallelism. An optional `STEPMANIA_SOURCE=/absolute/path/to/stepmania ./build.sh` can seed a first build from a local clone containing that commit and its initialized submodules. Only Git objects are used. Edits in that checkout are ignored.

Keep source changes here. Everything under `build/` is disposable and Git-ignored. The app has its own bundle identifier, preferences, logs and song cache. The original StepMania installation remains separate. This is an ad-hoc signed local development build, with no notarization or installer.

## Verify

```bash
./test.sh
./test.sh --gameplay
```

The quick suite compiles a standalone C++ test, checks both chart fixtures, release timing, delayed frames, assignment conflicts, stale and missing observations, early and late switches, partial pairs, repeats and lifecycle resets. It requires no GUI or engine download.

Quit DDRobots before the second command. It runs the quick suite, builds, opens the native game with sound and exercises the title, chart selection, pause, resume, restart, cancel, both Robot charts and Keyboard Practice. It exits after about four minutes. The game sends synthetic Mac key events only to its own window. During this test only, those events can run in the background and real gameplay keys are ignored. Screenshots use StepMania's F13 handler and land in `~/Library/Caches/149Mania Screenshots/`. The verifier reads `build/gameplay.log`. This covers AppKit event handling, key translation and StepMania's input filter and bindings. Verify physical key delivery with the Practice walkthrough above.

| Default test round | Groups | Commands | Pairs completed | Arrow hits | Misses | Best combo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Robot Practice | 6 | 6 | 0 of 0 | 2 | 4 | 2 |
| Robot Duet | 21 | 26 | 4 of 5 | 21 | 5 | 14 |
| Keyboard Practice | — | — | — | 1 | 5 | 1 |

The tests target the two supplied charts and default settings. If you change their notes, ordering or timing, update the test expectations. New songs are easiest to test with the controls above.

## Source map

| File | Role |
| --- | --- |
| [build.sh](build.sh), [launch.sh](launch.sh), [test.sh](test.sh) | Build, launch and verify from this directory |
| [upstream/revision](upstream/revision), [tools/overlay.py](tools/overlay.py) | Pin the engine and apply checked edits to pristine files in the generated tree |
| [tools/package.py](tools/package.py) | Assemble the bundle, install themes and charts, supply three missing English sort labels, copy attribution and check the signature |
| [charts/](charts/) | Two original project stepcharts referencing the upstream Goin' Under audio by NegaRen |
| [tools/artwork.swift](tools/artwork.swift) | Render the DDRobots wordmark, bitmap fonts, arrows and receptor outlines locally with AppKit |
| [themes/](themes/) | Presentation, controls and settings for the showcase screens |
| [src/MacInput.inc](src/MacInput.inc) | Forward keyboard events from the active game window to StepMania's input filter |
| [src/Session.h](src/Session.h), [src/Bindings.inc](src/Bindings.inc) | Share one game-thread session and expose mode selection and a display snapshot to Lua |
| [src/Load.inc](src/Load.inc), [src/Input.inc](src/Input.inc), [src/Judge.inc](src/Judge.inc) | Read real note rows, timestamp manual switches and submit tap results to StepMania |
| [src/Round.h](src/Round.h), [src/Coordinator.h](src/Coordinator.h), [src/Occupancy.h](src/Occupancy.h) | Own release and judgment cursors, robot queues and independent square histories |
| [tests/](tests/) | Standalone C++ suite, optional native test keystrokes and gameplay log verifier |

### Timing and scoring

The build starts at StepMania `5_1-new` commit `7cbaff8ce2dcbede32dd3d6f3f2d8fafeafd674e`. The overlay changes product identity and the bundle resource root, connects the Mac window keyboard, adds hooks to Player.cpp and ScreenGameplay.cpp, logs native results from ScreenEvaluation.cpp and enables the optional input test in StepMania.cpp.

StepMania still runs its title, music wheel, stage intro, gameplay and evaluation screens. The Lua theme presents these as a two-mode demo. The engine handles navigation, audio preview, scrolling notes and judgments. Both modes use the same centered note field. Robot Mode shows commands on the left and independently observed squares on the right. It consumes ordinary step input and marks its runs ineligible for normal high scores. Keyboard Mode keeps StepMania's tap timing and scoring.

- [menu.lua](themes/menu.lua), [metrics.ini](themes/metrics.ini), [title.lua](themes/title.lua) and [choice.lua](themes/choice.lua) implement the two title choices. [music.lua](themes/music.lua) shows the current chart, duration, note counts and keys.
- [stage.lua](themes/stage.lua) and [transition.lua](themes/transition.lua) handle the intro and fades. [lanes.lua](themes/lanes.lua) draws the lane guides. [hud.lua](themes/hud.lua) presents native scores, hit feedback, live targets and manual observations.
- [NoteSkin.lua](themes/noteskin/NoteSkin.lua) uses the same arrow artwork for the scrolling notes and pad. Receptors are outlines, notes are solid gold and a brief flash marks each hit. Other note types fall back to the upstream skin.
- [results.lua](themes/results.lua) combines StepMania's native score and max combo with per-arrow results in Robot Mode. [widgets.lua](themes/widgets.lua) supplies the shared typography, colors and controls.

1. At load, the engine reads the selected dance-single chart and applies its own beat-to-time mapping. Each playable tap row becomes a four-bit mask with one deadline. Bits 1, 2, 4 and 8 mean LEFT, DOWN, UP and RIGHT respectively.
2. On the first update with song time at least deadline minus lookahead, the scheduler releases that group once. Its private schedule and cursor stay inside Round. A slow frame releases all crossed groups in order. Pausing freezes the scheduler. A restart or new selection constructs fresh state, and cancellation clears both queues.
3. The default policy gives LEFT and DOWN to Robot 1, UP and RIGHT to Robot 2. A second target for the same robot at the same deadline is flagged as unassigned. Each robot's front command is current, later commands stay queued until due. Every command carries the robot ID, lane, original deadline in seconds and chart row. The display shows pending work only.
4. A switch records its state on StepMania's song clock using the input event timestamp. Manual readings persist until changed. The latest reading at or before each deadline decides the hit. Unknown, expired or empty readings miss. An assignment never changes occupancy. StepMania drains its input queue after player updates, so judgment waits one update for events from the frame that crossed the deadline. This allows an earlier queued press to count and excludes a later one.
5. Occupied maps to StepMania W1 (Flawless, zero timing error), otherwise Miss. StepMania calculates score and combo by row. A partially occupied pair gives one hit and one miss in the per-arrow statistics, fails the native row and breaks the combo. An occupied square can hit consecutive notes. The indicator can represent more than two occupied squares for testing, without asserting that two robots could physically do that.

Change `lookaheadMs` (default 3000), `owners` (LEFT, DOWN, UP, RIGHT) or `sensorLifetimeMs` (250, provisional for future sensor samples only) in [themes/settings.lua](themes/settings.lua). Rebuild to apply. Use the normal 1× music rate for demonstrations.

### Add a chart

Copy either song folder under `charts/` to a new uniquely named subfolder. Give the SSC a distinct subtitle and chart name. Keep the `dance-single` style, four lanes and tap-only notes for Robot Mode. Each comma divides measures and rows within one measure are evenly spaced. For example, `1001` means LEFT and RIGHT together. Avoid two simultaneous arrows owned by the same robot. Set the song BPM and offset correctly. Use a relative filename for audio placed beside your new chart, or reference the bundled audio as the two existing charts do. Use audio you can distribute.

Rebuild and reopen. Packaging installs these folders into the bundle's `Songs/RSLK/` group. Both showcase modes list just this group. Use one dance-single chart per song folder. The showcase omits difficulty selection, arcade credits and configuration menus. There is no JSON export, external receiver, or chart-specific announcement script.

### Hardware handoff

The intended field has four fixed Qorvo DWS1000 UWB anchors and a tag on each of the two TI-RSLK MAX robots. The tags poll the anchors. Mia and Alma own position estimation. We still need a sample message and a decision on whether the Mac receives data directly from tags or via an anchor. No UWB feed, estimator, navigation or robot motion is implemented here.

* For a position feed, convert tag locations to the field coordinate system and apply agreed square boundaries. For raw ranges, use the team's position estimator with surveyed anchor locations first. If both are available, agree which estimate is authoritative. Timestamp observations in song seconds and call `Round::sensor(lane, at, state)` on the game thread. Mark missing or unreliable data Unknown. Exit the manual input mode when enabling real readings.
* Agree on identifiers, units, origin, orientation, clock synchronization, update rate, uncertainty, stale timeout, calibration, robot footprint, square boundaries and rules for ambiguous or missing tags. Determine the handling of late samples before enabling hardware scoring. Already finalized notes are never rescored.
* After each `Round::start`, attach a nonblocking `Coordinator::send` callback for newly released commands. Convert deadlines to the agreed robot clock, associate messages with a round and a row, and discard stale work on cancellation. Update `Coordinator::status` on the game thread with tagged positions, observation times and acknowledged rows. Queues, callbacks and status are reset on a new round.
* A future `Coordinator::plan` callback sees the released group, song time, existing queues and robot status. It can use measured travel times, speed limits and a separate navigation planner to select owners. The current policy detects deadline conflicts only. Feasibility, collision avoidance, Bluetooth encoding, Buckler forwarding and MSP432 motion control need separate hardware work.

### Troubleshooting

* If startup fails, inspect `~/Library/Logs/149Mania/log.txt` for the screen name, Lua errors or missing resources. Preferences are in `~/Library/Preferences/149Mania/`. Inspect `149Mania release`, `judged` and `result` lines for timing. Actual playback needs no terminal.
* For missing charts, verify the SSC and music paths, quit the app, rebuild, and open the 149Mania bundle. Avoid editing files inside the signed app. The title shows DDRobots and the EECS 149 credit. If you see Game Start instead of Robot Mode, check which bundle was opened.
* If compilation fails after changing CMake, the SDK or the upstream pin, move `149Mania/build/` aside and rebuild. A failed Git download can be retried by running the build again. An overlay marker mismatch means the engine edits need review before upgrading.
* If the keyboard seems unresponsive, bring the game window forward and try Down and Up at the title. The game uses AppKit events from the active window. No Input Monitoring or Accessibility permission is required for this keyboard path. In Robot Mode only the letter keys toggle squares. Pause ignores square changes. Results accept Return after the transition. The gameplay test expects default mappings and the supplied chart ordering.

### Attribution

DDRobots is an EECS 149 customization of StepMania by the StepMania team, the spinal shark collective and contributors. The build retains the upstream source notices and packages the upstream license texts, credits, Copying.MAD and external notices in `149Mania.app/Contents/Resources/Documentation/`. The song and engine assets come from the pinned distribution.
