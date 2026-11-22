# Pins cheat sheet

Everything here was read from the source, so it matches what the firmware really does. Pin
names are `P<port>.<bit>` on the MSP432 and `P0.<n>` on the nRF52832.

## The wires between the boards (4 jumpers through the adapter)

| LaunchPad (MSP432) | Buckler (nRF52) | Carries |
|---|---|---|
| **P3.3** (UCA2TXD) | **P0.06** | robot to Buckler: `POS`, `ERR`, ... lines (115200 8N1) |
| **P3.2** (UCA2RXD) | **P0.08** | Buckler to robot (wired, unused so far) |
| 3.3 V | J8 VCC | |
| GND | GND | |

The nRF receives on P0.06, the reverse of the Kobuki library's `BUCKLER_UART_RX/TX` names.
The DK's USB serial port shares P0.06/P0.08: do not open it in a terminal.

## MSP432 pins in use

### Motors (DRV8838 drivers on the chassis)

| Function | Left | Right |
|---|---|---|
| PWM (speed), Timer_A0 | P2.7 (CCR4) | P2.6 (CCR3) |
| Direction | P5.4 | P5.5 |
| nSLEEP (high = awake; awake at 0% duty brakes) | P3.7 | P3.6 |

PWM is 1 kHz from the 3 MHz SMCLK; power is capped at 60% in `motor.c`.

### Encoders

| Signal | Left | Right | Notes |
|---|---|---|---|
| B (interrupt on every edge, counted) | P5.2 | P5.0 | port 5 interrupt |
| A (read for direction only) | P10.5 | P10.4 | |

### Other chassis and LaunchPad pins

| Pin | Use |
|---|---|
| P4.0, P4.2, P4.3, P4.5, P4.6, P4.7 | Bump switches BMP0 to BMP5, active low, internal pull-ups. Any press = emergency stop. |
| P1.0 | LaunchPad red LED (status; blinks fast on a bump stop, slowly on an error) |
| P2.0 / P2.1 / P2.2 | LaunchPad RGB LED (red / green / blue). `hello` toggles green. |
| P3.2 / P3.3 | UART to the Buckler (above) |
| P2.2 / P2.3 | UART to an ESP32, **only if** `USE_ESP 1` (P2.2 receive, P2.3 transmit). Off. Note P2.2 is also the blue LED. |

Not used by our code but used by the chassis: QTR line sensors P7.0 to P7.7.

## nRF52832 pins (Buckler revC)

| Pin | Use |
|---|---|
| P0.06 | UART RX from the robot (`LINK_RX_PIN`) |
| P0.08 | UART TX to the robot (`LINK_TX_PIN`) |
| P0.17 / P0.16 / P0.15 / P0.18 | Display SPI: SCLK / MISO / MOSI / CS (SPI instance 1, mode 2, 4 MHz) |
| P0.19 / P0.20 | Sensor I2C SCL / SDA (not used by our apps) |

## ESP32 wiring (fallback radio, never run)

| LaunchPad | ESP32 (WROOM dev board) |
|---|---|
| P2.3 (transmit) | GPIO16 (RX2) |
| P2.2 (receive) | GPIO17 (TX2) |
| GND | GND |

Power the ESP32 separately (USB power bank), **no** power wire from the LaunchPad. GPIO16/17 are
free on a WROOM module but used by memory on a WROVER module. The LaunchPad header positions for
P2.2 and P2.3 were **not** checked against TI's pin table: read the labels printed on the board.

## Gotchas

- Buckler to LaunchPad UART: cross the wires (one side's TX to the other's RX).
- Both sides are 3.3 V logic: no level shifter needed.
- Remove the LaunchPad's **J101 +5 V jumper** when it sits on the chassis (TI warns of damage).
