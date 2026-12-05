# buckler/: everything for the Buckler (nRF52)

| Folder | What | Whose |
|---|---|---|
| `coords/` | App for the **driving** robot: shows its position, broadcasts it, shows the other robot's. | ours |
| `receiver/` | App for a robot that only **receives and displays**. | ours |
| `serial_hello/` | Link test: prints the robot's `HELLO` lines. | ours |
| `common/` | The Bluetooth packet format, shared by our apps. | ours |
| `software/` | The course's Buckler code and the Nordic SDK, which our apps build against. | copied |
| `hardware/rev_c/buckler.pdf` | Buckler schematic. | copied |

Build and flash any app the same way, from its folder (nRF DK's USB plugged in):

```bash
source ~/eecs149-ddr/buckler-blink/paths.txt
cd ~/eecs149-ddr/buckler/coords && make flash
cd ~/eecs149-ddr/buckler/software/apps/hello_world && make flash
```

Flashing an app replaces whatever app was on that DK.

## What is in `software/`, and where it came from

- <https://github.com/lab11/buckler> at commit `91bbbba` (2021-09-10), MIT license
  (`software/LICENSE`).
- Its `nrf52x-base` submodule at commit `6ca5df7` (2019-09-26, branch `class`), MIT license
  (`software/nrf52x-base/LICENSE`).
- Inside that, Nordic's **nRF5 SDK 15.3.0** (`software/nrf52x-base/sdk/nrf5_sdk_15.3.0`). The
  SDK and the SoftDevice are **Nordic's**, under Nordic's terms, not MIT: see the SoftDevice's
  license agreement next to it in `components/softdevice/s132/hex/`, and the notices in the
  source files.
- `apps/hello_world/` is **not** part of the course repo. It was added from our own clone.

Left out: the course repo's second SDK copy (`nrf5_sdk_15.3.0_thread`, about 370 MB, used by
none of our apps), build output, and the rest of the hardware design files and media.

Useful places in `software/`:

| Path | What |
|---|---|
| `apps/display/`, `apps/hello_world/` | How the display is driven. |
| `apps/ble_adv_template/`, `ble_adv_listen_template/`, `ble_robot_adv/` | Bluetooth examples our code is built on. |
| `libraries/` | Display, Kobuki and sensor libraries. |
| `boards/buckler_revC/buckler.h` | Every Buckler pin name and number. |
| `nrf52x-base/lib/simple_ble/` | The `simple_ble` library (`simple_ble.h` is the API). |
| `nrf52x-base/make/` | The build system and `sdk_config.h`. |

Treat `software/` as a library: if you change something there, say so in the commit message.
