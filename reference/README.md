# reference/: course code, to read (not to build)

Three folders are called `buckler`; do not mix them up:

| Folder | What |
|---|---|
| `~/buckler` (your home folder) | Your own clone of the course repo. **Our apps build against this.** |
| `../buckler/` (top of this repo) | **Our** Buckler apps: `coords`, `receiver`, `common`, `serial_hello`. |
| `reference/buckler/` (here) | A read-only copy of the course code, without the SDK. |

`buckler/` (in this folder) is a snapshot of the course's Buckler repo, so you can read the examples
without leaving this repo:

- <https://github.com/lab11/buckler> at commit `91bbbba` (2021-09-10), MIT licensed
  (see `buckler/LICENSE`)
- its `software/nrf52x-base` submodule at commit `6ca5df7` (2019-09-26, branch `class`), also MIT

## Where to look

| Path under `buckler/software/` | What |
|---|---|
| `apps/hello_world/` | The course's hello world (our own link test is `buckler/serial_hello/`). |
| `apps/display/` | How the display is set up (our apps copy this SPI setup). |
| `apps/ble_adv_template/`, `ble_adv_listen_template/`, `ble_robot_adv/` | The Bluetooth advertise and listen examples our Bluetooth code is built on. |
| `apps/kobuki*/`, `robot_template/`, `romi_template/` | Robot driving examples (for the Kobuki and Romi, not our TI chassis). |
| `libraries/` | Course libraries (display, Kobuki, sensors, ...). |
| `boards/buckler_revC/buckler.h` | **Every Buckler pin name and number.** |
| `nrf52x-base/lib/simple_ble/` | The `simple_ble` library our Bluetooth code uses (`simple_ble.h` is the API). |
| `nrf52x-base/make/` | The build system and the `sdk_config.h` the apps compile with. |

## What is not here, and why

- **The Nordic nRF5 SDK** (`nrf52x-base/sdk/`, about 500 MB). It has its own license and every
  teammate already has it through their own clone of the course repo.
- Build output, the hardware design files (24 MB) and the course's media folder. Get them from the
  link above if you need them.

## This copy cannot build

Without the SDK the makefiles here have nothing to compile against. To build anything, use your
own clone of the course repo, as described in [../docs/SETUP.md](../docs/SETUP.md): our apps
(`buckler/coords`, `buckler/receiver`, ...) build against `~/buckler`, not against this folder.
Treat this folder as read-only documentation: if you change a file here, nothing you build will
notice.
