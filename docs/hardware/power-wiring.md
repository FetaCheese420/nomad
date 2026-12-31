# Power and wiring

Two energy sources are on hand: 3S LiPo packs for the motors, and an Anker 737 for the Pi. A later phase runs the Pi from a buck on the same pack. The motor-voltage limit applies to both phases.

!!! warning "3S is above the motor rating"

    The MDD3A accepts 4–16 V on VB (Cytron MDD3A datasheet, Rev 1.0, March 2019). The ROB0128 motors are published at 6 V rated and 2–7.5 V operating (DFRobot listing, repeated by BerryBase). A 3S LiPo sits near 12.6 V full and near 11.1 V nominal: inside the driver, outside the motors.

    Phase 1 still feeds that pack into the MDD3A. `nomad_motor_driver` enforces a hard 50% PWM duty cap, a 0.50 duty/s slew, and a 0.5 s `cmd_vel` watchdog. At 50% the average is about 5.6 V on a nominal pack and about 6.3 V on a full pack. The pulses are still pack voltage. This is the bench policy, not a series regulator. The MDD3A test buttons command full duty and bypass the cap. Do not use them while a 3S pack is connected. A regulator that holds the terminals inside 2–7.5 V is still unselected.

    Stall current published at 6 V is 2.3 A per motor. Do not scale that number up to 3S and treat the result as a design current. Measure.

!!! danger "Do not power the Pi from MDD3A 5VO"

    5VO is a 5 V output rated 200 mA. A Pi 5 will not run from it, and the pin is not a logic reference to tap. Leave 5VO open. Pi power enters through USB-C.

ROB0128 published motor data, for the limit above. These are listing figures, not a measurement of the motors in this kit.

| Parameter | Published value |
| --- | --- |
| Rated voltage | 6 V |
| Operating range | 2–7.5 V |
| Gear ratio | 45:1 |
| No-load | 133 rpm, 0.13 A at 6 V |
| Stall | 4.5 kg·cm, 2.3 A at 6 V |

MDD3A published power limits, same datasheet:

| Parameter | Published value |
| --- | --- |
| VB | 4–16 V |
| Motor current | 3 A continuous per channel, 5 A peak for less than 5 s |
| 5VO | 5 V, 200 mA maximum |

At the published 6 V stall (2.3 A) one channel is inside the 3 A continuous rating. That statement is not a thermal test and it is not valid at a higher terminal voltage.

## 3S LiPo handling

Later USB-PD power-board designs are described in [Power board v1](power-board.md), [Power board v2](power-board-v2.md), [Power board v3](power-board-v3.md), and [Power board v4](power-board-v4.md). They are not the Phase 1 wiring.

The pack's own empty cutoff, capacity, C-rating, and connector are TBD until measured. Until then, treat these as bench rules, not as a substitute for the pack label:

- Inspect the pack before every session. A puffed, torn, or hot pack stays disconnected and goes to a fire-safe container.
- Measure pack voltage at the main leads with the meter on DC volts, pack otherwise disconnected. A full 3S is about 12.6 V. Do not connect a pack whose cell alarm is already sounding.
- Fit a cell-voltage alarm on the balance lead. Write the threshold in the [build log](../build-log/index.md). Typical 3S practice is to stop near 3.5 V per cell (about 10.5 V pack). Confirm against the pack label. The alarm is not a fuse.
- Storage charge for a 3S LiPo is about 3.8 V per cell (about 11.4 V pack). Do not leave a full or empty pack on the chassis overnight.
- Charge only with a LiPo charger, on a non-flammable surface, attended. Do not charge through the MDD3A.
- The inline fuse on the positive lead is the pullable disconnect. Keep it in reach whenever the pack is connected.
- Cap the pack connector whenever the pack is off the vehicle.

## Supply phases

=== "Phase 1 — Anker 737 + 3S LiPo"

    Bring-up configuration. The bank feeds only the Pi. The pack feeds only the MDD3A through an inline fuse. The LD19 connects through its kit **CP2102 USB-UART adapter** plugged into a Pi 5 USB-A port, which supplies both 5 V (~180 mA, inside the 600 mA Anker 737 USB cap) and `/dev/ld19` serial. The 40-pin header UART is unused.

    | Rail | Path |
    | --- | --- |
    | Compute | Anker 737 USB-C → Pi 5 |
    | Lidar | Pi 5 USB-A → CP2102 USB-UART adapter → LD19 P5V (~180 mA) and `/dev/ld19` serial (40-pin header UART unused) |
    | Motors | 3S LiPo → 5–7.5 A inline fuse → MDD3A VB, PWM duty capped at 50% |
    | Logic | Pi 5 RP1 hardware PWM0 (3.3 V, 20 kHz): GPIOs 12, 13, 18, 19 (header pins 32, 33, 12, 35) → 1 kΩ series resistors → M1A, M1B, M2A, M2B, with external 10 kΩ pull-downs to GND on the MDD3A side |

    The official Pi 5 supply is 5.1 V / 5 A. The Anker 737 boots the board and the login banner reports the supply cannot provide 5 A, so the USB ports share 600 mA. That is expected on this bank (5 V at 3 A maximum) and still leaves headroom for the LD19 (~180 mA over USB-A). Do not set `usb_max_current_enable=1` on it. Read `vcgencmd get_throttled` before treating Phase 1 as adequate. On Ubuntu 26.04 that binary is `/usr/bin/vcgencmd` from `raspi-utils-core`, which the raspi server image already installs. `libraspberrypi-bin` in Resolute is only a transitional package. A missing command is not a pass. The pass value is `throttled=0x0`.

    ```mermaid
    %%{init: {"flowchart": {"useMaxWidth": true, "padding": 8}, "themeVariables": {"fontSize": "16px"}}}%%
    flowchart LR
      bank["Anker 737"] --> pi["Pi 5 USB-C"]
      pi -->|"USB-A 5 V ~180 mA + /dev/ld19"| usb["CP2102 USB-UART"]
      usb --> ld["LD19 P5V, GND, TX"]
      pack["3S LiPo"] --> fuse["5–7.5 A inline fuse"]
      fuse --> mdd["MDD3A VB"]
      mdd --> mot["Motors, 50% duty cap"]
    ```

=== "Phase 2 — one 3S pack + 5 V / 5 A buck"

    Not built. One pack. A buck that has not been selected makes 5 V for the Pi. The motor path is still the MDD3A on the 3S pack, with the same 50% duty cap, ramp, and watchdog. The buck does not fix the motor rail.

    | Buck requirement | Value |
    | --- | --- |
    | Input | 3S LiPo. Design for 9.0–12.6 V, then confirm the pack's own empty cutoff. |
    | Output | 5 V at 5 A continuous, into Pi USB-C |
    | Motor current | Does not pass through this buck |
    | Part | TBD |

    Do not back-feed the GPIO 5 V pins while USB-C is also connected. After a 5 V / 5 A buck is fitted, `usb_max_current_enable=1` and `PSU_MAX_CURRENT=5000` become relevant. They are not Phase 1 settings.

    ```mermaid
    %%{init: {"flowchart": {"useMaxWidth": true, "padding": 8}, "themeVariables": {"fontSize": "16px"}}}%%
    flowchart LR
      pack["3S LiPo"] --> buck["5 V / 5 A buck, part TBD"]
      pack --> fuse["5–7.5 A inline fuse"]
      fuse --> mdd["MDD3A VB"]
      buck --> pi["Pi 5 USB-C"]
      pi -->|"USB-A 5 V ~180 mA + /dev/ld19"| usb["CP2102 USB-UART"]
      usb --> ld["LD19 P5V, GND, TX"]
      mdd --> mot["Motors, 50% duty cap"]
    ```

## Common ground and rails

Tie Pi GND to the MDD3A logic GND before any PWM wire is attached. The datasheet connection diagram uses that GND pin as the controller return and VB− as the pack return. Confirm continuity between GND and VB− on the received board. The dotted link on the diagram is that check, not a net that has been traced.

The LD19 connects through its kit **CP2102 USB-UART adapter** plugged into a Pi 5 USB-A port, supplying 5 V (~180 mA, within the 600 mA Anker 737 USB cap), common ground through USB, and one-way 3.3 V serial TX into the adapter RX (`/dev/ld19`). There is no lidar RX (leave adapter TX open), and the Pi 40-pin header UART (GPIO 14/15) is unused. See [Pinout and interfaces](pinout-interfaces.md#ld19) and [Stage 4](../runbook/stage-4.md).

Motor inputs (`M1A`, `M1B`, `M2A`, `M2B`) are driven by Pi 5 RP1 4-channel hardware PWM (`rp1_pwm0`, 20 kHz) on BCM GPIOs 12, 13, 18, and 19 (header pins 32, 33, 12, and 35; verify ~1 kΩ end-to-end before enabling). Fit a **1 kΩ inline series protection resistor** on each PWM line (protecting the 3.3 V RP1 GPIOs from 5 V back-feed if an MDD3A manual test button is bumped) and external **10 kΩ pull-down resistors** from M1A–M2B (MDD3A side) to GND so the driver inputs stay low whenever pins are unmuxed or high-Z. Confirm each pull-down with an unpowered ohmmeter check (≤ 10 kΩ to MDD3A GND with the Pi disconnected). Because RP1 hardware PWM keeps driving its last waveform in silicon after an abrupt crash (`SIGKILL`, OOM kill, or kernel hang), keep the chassis bench-tethered with a single-action physical kill path in reach until a hardware watchdog or regulated 6 V motor rail is added (see [hardware PWM fail-safe note](pinout-interfaces.md#hardware-pwm-fail-safe-note)).

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true, "padding": 8}, "themeVariables": {"fontSize": "16px"}}}%%
flowchart TB
  packPos["3S LiPo +"] --> fuse["Inline fuse 5–7.5 A"]
  fuse --> vbPos["MDD3A VB+"]
  packNeg["3S LiPo −"] --> vbNeg["MDD3A VB−"]
  vbPos --> motors["Motor terminals"]
  vbNeg --> motors
  bank["Phase 1 bank or Phase 2 buck"] --> pi["Pi 5 USB-C"]
  pi -->|"USB-A 5 V ~180 mA, /dev/ld19"| usb["CP2102 USB-UART"]
  usb -->|"P5V + GND"| ld["LD19 ZH1.5, PWM to GND"]
  ld -->|"3.3 V TX to adapter RX"| usb
  pi -->|"RP1 PWM0 GPIO 12/13/18/19 + 1 kΩ series + 10 kΩ pull-downs"| pwm["M1A M1B M2A M2B"]
  piGnd["Pi GND"] --- mddGnd["MDD3A GND"]
  piGnd --- usbGnd["USB-UART / LD19 GND"]
  mddGnd -.->|"confirm continuity"| vbNeg
```

MDD3A 5VO stays off this diagram because it stays unconnected.

## Power-up and power-down

Phase 1 order. Stages 0–4 never need the pack. Stage 5 and Stage 6 do.

**Power-up**

1. Pack connector capped, or fuse pulled. Meter checks from Stage 2 already passed.
2. Pi from the Anker 737. Wait for SSH.
3. LD19 USB after the sensor PWM pin is at GND.
4. Launch with `dry_run:=true` until Stage 5 live PWM.
5. Tracks raised or chocked. Fuse in last, and only when a live motor command is about to run.

**Power-down**

1. Stop `/cmd_vel` publishers. Confirm `/nomad_motor_driver/duty` is zeros.
2. Pull the pack fuse. Confirm the tracks are still.
3. Stop the launch (`Ctrl-C`).
4. `sudo shutdown -h now`. Wait until the Pi LED returns to red.
5. Unplug the Anker 737. Cap the pack. Store the pack at storage voltage if the session is done for the day.

Never unplug the Pi USB-C while motors are live. Never leave a connected pack on an unattended chassis.

## Pre-power-on checklist

Run this with a meter before the first time any rail is energized. Ticks stay in this browser. The [build log](../build-log/index.md) is the record.

- [ ] Pack inspected: no puff, no torn wrap, connector capped until this checklist says otherwise.
- [ ] Pack voltage measured at the main leads and written down. Cell alarm fitted on the balance lead.
- [ ] Voltage measured at the MDD3A input and written down. Stop if VB is outside 4–16 V.
- [ ] VB+ and VB− polarity checked at the terminal, not assumed from lead color.
- [ ] Continuity checked between MDD3A GND and VB−. Pi GND then tied to MDD3A GND. No PWM wire fitted before that.
- [ ] MDD3A 5VO is open. It is not tied to the Pi 5 V rail or to USB-C.
- [ ] LD19 will be powered through its kit CP2102 USB-UART adapter on a Pi 5 USB-A port (~180 mA, within the 600 mA Anker 737 USB cap; not from 5VO and not from the 40-pin header).
- [ ] LD19 adapter pinout checked against the sensor ZH1.5 connector before 5 V is applied. Wire colors are not trusted.
- [ ] LD19 PWM is at GND for internal speed control. The pin is not floating.
- [ ] LD19 TX lands on the CP2102 USB-UART adapter RX only (adapter TX stays open; Pi 40-pin header UART GPIO 14/15 is unused).
- [ ] MDD3A inputs (M1A–M2B) are driven by 3.3 V Pi 5 RP1 PWM0 outputs (GPIOs 12, 13, 18, 19 — header pins 32, 33, 12, 35) through **1 kΩ inline series protection resistors**, not 5 V, with external **10 kΩ pull-down resistors** to GND fitted on the MDD3A side.
- [ ] Unpowered pull-down ohm check passed: with Pi and motor power disconnected, each of M1A, M1B, M2A, and M2B measures **≤ 10 kΩ** to MDD3A GND.
- [ ] Both tracks are clear of the bench and free to spin. The chassis cannot walk off the table.
- [ ] An inline automotive blade or fast-blow fuse (5–7.5 A, ≥ 32 V DC; see [Stage 2.4](../runbook/stage-2.md#step-2-fuse)) is fitted in the pack positive lead and serves as a pullable disconnect in reach.
- [ ] Phase 1 motor commands come only from `nomad_motor_driver` with `max_duty_cycle` at 0.50. The MDD3A test buttons stay unused on a 3S pack.
- [ ] Pi supply is the Anker 737 or the Phase 2 buck, into USB-C. `usb_max_current_enable=1` is not set on the Anker 737.
- [ ] Armor Fan Case fan inlet is clear, and header pins 12, 32, 33, 35 (GPIOs 18, 12, 13, 19) plus a Pi GND pin are physically accessible for continuity checks.
