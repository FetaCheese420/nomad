# Power and wiring

Two energy sources are on hand: 3S LiPo packs for the motors, and an Anker 737 for the Pi. A later phase runs the Pi from a buck on the same pack. The motor-voltage limit applies to both phases.

!!! warning "3S is above the motor rating"

    The MDD3A accepts 4–16 V on VB (Cytron MDD3A datasheet, Rev 1.0, March 2019). The ROB0128 motors are published at 6 V rated and 2–7.5 V operating (DFRobot listing, repeated by BerryBase). A 3S LiPo sits near 12.6 V full and near 11.1 V nominal: inside the driver, outside the motors.

    Phase 1 still feeds that pack into the MDD3A. `nomad_motor_driver` enforces a hard 50% PWM duty cap, a slew-rate ramp, and a `cmd_vel` watchdog (0.5 s). At 50% the average is about 5.6 V on a nominal pack and about 6.3 V on a full pack. The pulses are still pack voltage. This is the bench policy, not a series regulator. The MDD3A test buttons command full duty and bypass the cap. Do not use them while a 3S pack is connected. A regulator that holds the terminals inside 2–7.5 V is still unselected.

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

## Supply phases

=== "Phase 1 — Anker 737 + 3S LiPo"

    Bring-up configuration. The bank feeds only the Pi. The pack feeds only the MDD3A through an inline fuse. The LD19 connects through its kit **CP2102 USB-UART adapter** plugged into a Pi 5 USB-A port, which supplies both 5 V (~180 mA, inside the 600 mA Anker 737 USB cap) and `/dev/ld19` serial. The 40-pin header UART is unused.

    | Rail | Path |
    | --- | --- |
    | Compute | Anker 737 USB-C → Pi 5 |
    | Lidar | Pi 5 USB-A → CP2102 USB-UART adapter → LD19 P5V (~180 mA) and `/dev/ld19` serial (40-pin header UART unused) |
    | Motors | 3S LiPo → 5–7.5 A inline fuse → MDD3A VB, PWM duty capped at 50% |
    | Logic | Pi 5 RP1 hardware PWM0 (3.3 V, 20 kHz): GPIOs 12, 13, 18, 19 (header pins 32, 33, 12, 35) → M1A, M1B, M2A, M2B, with external 10 kΩ pull-downs to GND |

    The official Pi 5 supply is 5.1 V / 5 A. The Anker 737 boots the board and the login banner reports the supply cannot provide 5 A, so the USB ports share 600 mA. That is expected on this bank (5 V at 3 A maximum) and still leaves headroom for the LD19 (~180 mA over USB-A). Do not set `usb_max_current_enable=1` on it. Read `vcgencmd get_throttled` before treating Phase 1 as adequate. On Ubuntu 26.04 that binary is `/usr/bin/vcgencmd` from `raspi-utils-core`, which the raspi server image already installs. `libraspberrypi-bin` in Resolute is only a transitional package. A missing command is not a pass. The pass value is `throttled=0x0`.

    ```mermaid
    flowchart LR
      bank["Anker 737"] --> pi["Pi 5 USB-C"]
      pi -->|"USB-A (5 V ~180 mA + /dev/ld19)"| usb["CP2102 USB-UART adapter"]
      usb --> ld["LD19 (P5V, GND, TX)"]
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

    Do not back-feed the GPIO 5 V pins while USB-C is also connected.

    ```mermaid
    flowchart LR
      pack["3S LiPo"] --> buck["5 V / 5 A buck, part TBD"]
      pack --> fuse["5–7.5 A inline fuse"]
      fuse --> mdd["MDD3A VB"]
      buck --> pi["Pi 5 USB-C"]
      pi -->|"USB-A (5 V ~180 mA + /dev/ld19)"| usb["CP2102 USB-UART adapter"]
      usb --> ld["LD19 (P5V, GND, TX)"]
      mdd --> mot["Motors, 50% duty cap"]
    ```

## Common ground and rails

Tie Pi GND to the MDD3A logic GND before any PWM wire is attached. The datasheet connection diagram uses that GND pin as the controller return and VB− as the pack return. Confirm continuity between GND and VB− on the received board. The dotted link on the diagram is that check, not a net that has been traced.

The LD19 connects through its kit **CP2102 USB-UART adapter** plugged into a Pi 5 USB-A port, supplying 5 V (~180 mA, within the 600 mA Anker 737 USB cap), common ground through USB, and one-way 3.3 V serial TX into the adapter RX (`/dev/ld19`). There is no lidar RX (leave adapter TX open), and the Pi 40-pin header UART (GPIO 14/15) is unused. See [Pinout and interfaces](pinout-interfaces.md#ld19) and [Stage 4](../runbook/stage-4.md).

Motor inputs (`M1A`, `M1B`, `M2A`, `M2B`) are driven by Pi 5 RP1 4-channel hardware PWM (`rp1_pwm0`, 20 kHz) on BCM GPIOs 12, 13, 18, and 19 (header pins 32, 33, 12, and 35; continuity-check before enabling). Fit external **10 kΩ pull-down resistors** from M1A–M2B to GND so the driver inputs stay low whenever pins are unmuxed or high-Z. Because RP1 hardware PWM keeps driving its last waveform in silicon after an abrupt crash (`SIGKILL`, OOM kill, or kernel hang), keep the chassis bench-tethered with the pack disconnect in reach until a hardware watchdog or regulated 6 V motor rail is added (see [hardware PWM fail-safe note](pinout-interfaces.md#hardware-pwm-fail-safe-note)).

```mermaid
flowchart TB
  packPos["3S LiPo +"] --> fuse["Inline fuse (5–7.5 A)"]
  fuse --> vbPos["MDD3A VB+"]
  packNeg["3S LiPo −"] --> vbNeg["MDD3A VB−"]
  vbPos --> motors["Motor terminals"]
  vbNeg --> motors
  bank["Phase 1 bank or Phase 2 buck"] --> pi["Pi 5 USB-C"]
  pi -->|"USB-A (5 V ~180 mA, /dev/ld19)"| usb["CP2102 USB-UART adapter"]
  usb -->|"P5V + GND"| ld["LD19 (ZH1.5, PWM→GND)"]
  ld -->|"3.3 V TX → adapter RX"| usb
  pi -->|"RP1 PWM0: GPIO 12/13/18/19 + 10 kΩ pull-downs"| pwm["M1A M1B M2A M2B"]
  piGnd["Pi GND"] --- mddGnd["MDD3A GND"]
  piGnd --- usbGnd["USB-UART / LD19 GND"]
  mddGnd -.->|"confirm continuity"| vbNeg
```

MDD3A 5VO stays off this diagram because it stays unconnected.

## Pre-power-on checklist

Run this with a meter before the first time any rail is energized. Ticks stay in this browser. The [build log](../build-log/index.md) is the record.

- [ ] Voltage measured at the MDD3A input and written down. Stop if VB is outside 4–16 V.
- [ ] Phase 1 motor commands come only from `nomad_motor_driver` with `max_duty_cycle` at 0.50. The MDD3A test buttons stay unused on a 3S pack.
- [ ] VB+ and VB− polarity checked at the terminal, not assumed from lead color.
- [ ] Continuity checked between MDD3A GND and VB−. Pi GND then tied to MDD3A GND. No PWM wire fitted before that.
- [ ] MDD3A 5VO is open. It is not tied to the Pi 5 V rail or to USB-C.
- [ ] LD19 is powered and connected through its kit CP2102 USB-UART adapter on a Pi 5 USB-A port (~180 mA, within the 600 mA Anker 737 USB cap; not from 5VO and not from the 40-pin header).
- [ ] LD19 adapter pinout checked against the sensor ZH1.5 connector before 5 V is applied. Wire colors are not trusted.
- [ ] LD19 PWM is at GND for internal speed control. The pin is not floating.
- [ ] LD19 TX lands on the CP2102 USB-UART adapter RX only (adapter TX stays open; Pi 40-pin header UART GPIO 14/15 is unused).
- [ ] MDD3A inputs (M1A–M2B) are driven by 3.3 V Pi 5 RP1 PWM0 outputs (GPIOs 12, 13, 18, 19 — header pins 32, 33, 12, 35), not 5 V, with external 10 kΩ pull-down resistors to GND fitted.
- [ ] Both tracks are clear of the bench and free to spin. The chassis cannot walk off the table.
- [ ] An inline automotive blade or fast-blow fuse (5–7.5 A, ≥ 32 V DC; see [Stage 2.3](../runbook/stage-2.md#step-2-fuse)) is fitted in the pack positive lead and serves as a pullable disconnect in reach.
- [ ] Pi supply is the Anker 737 or the Phase 2 buck, into USB-C.
- [ ] Armor Fan Case fan inlet is clear, and header pins 12, 32, 33, 35 (GPIOs 18, 12, 13, 19) plus a Pi GND pin are physically accessible for continuity checks.
