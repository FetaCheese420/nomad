# Pinout and interfaces

LD19 electrical and UART data below are from the order and from the LD19 development manual (ZH1.5 connector, 230400 8N1, PWM-grounded internal speed). MDD3A input behaviour is from the Cytron MDD3A datasheet, Rev 1.0, March 2019. The Seeed Studio MAKER MDD3A is that board.

Every Pi header pin is **TBD**. Nothing has been wired. Fill the tables during bring-up after a continuity check, and correct this page in the same change.

## LD19

| Parameter | Value | Basis |
| --- | --- | --- |
| Range | 0.02–12 m | Order data |
| Sampling | 4500 Hz | Order data |
| Scan rate | 10 Hz | Order data. Development manual: 10 ± 0.1 Hz with PWM grounded. This unit has not been measured. |
| Angular resolution | 0.8° | Order data. 360 / 0.8 = 450 samples per turn, and 4500 Hz / 10 Hz = 450. The vendor figures agree. Not a bench count. |
| Pitch | 0–2° | Order data. The mount cannot assume a level beam. |
| Supply | 5 V nominal | Order data. Manual: 4.5–5.5 V at P5V. |
| UART | 230400 baud, 8 data bits, 1 stop bit, no parity, no flow control | Order data and development manual. Transmission is one way. |
| Logic | 3.3 V | Order data. Manual: TX high typical 3.3 V, maximum 3.5 V. |
| Mass | 47 g | Vendor figure. The adapter has not been weighed on its own. |

Derived sample count is arithmetic on the vendor figures, not a captured scan.

### Sensor connector

Housing on the sensor side is ZH1.5T-4P (development manual). The kit includes a USB-UART adapter. Whether that board already ties PWM to GND, and which wire is which on the ZH1.5 pigtail, is unchecked until the cable is metered against this table.

| Pin | Name | Direction | Electrical |
| --- | --- | --- | --- |
| 1 | TX | Output | Scan data. 3.3 V typical, 3.5 V maximum. |
| 2 | PWM | Input | Speed pin. Tie to GND for internal control. Do not leave it floating. |
| 3 | GND | Power return | 0 V |
| 4 | P5V | Power | 4.5–5.5 V, 5 V typical |

External speed control is a different mode (development manual: a 20–50 kHz PWM, entered only inside a narrow duty band, and it latches until power is cycled). Bring-up does not use it. Ground PWM.

Frames on the wire start with `0x54`. That byte is the bench check that the UART is the lidar and not a mis-set baud. The rest of the packet layout stays in the manual; it is not copied here.

### Pi connection

Pi GPIO is 3.3 V and is not 5 V tolerant. LD19 TX at 3.3 V can land on a Pi RX pin. A 5 V UART must not.

| LD19 | Pi 5 | Status |
| --- | --- | --- |
| TX | USB-UART. Symlink `/dev/ld19` for CP2102 `10c4:ea60`. Header UART is not used. | Rule written. Adapter ID not confirmed with `lsusb`. |
| PWM | GND, for internal 10 Hz | Land during bring-up |
| GND | Adapter ground, common with Pi GND | Not metered |
| P5V | 5 V from the adapter's USB supply, if the board is wired that way. Confirm before power. | Not metered |
| No RX pin | Pi TX stays open | Do not connect |

The kit includes a USB-UART adapter. Bring-up uses that adapter, not GPIO14/15. `udev/99-ld19-lidar.rules` symlinks a CP2102 (`10c4:ea60`) to `/dev/ld19`. Confirm the ID with `lsusb` on this adapter before trusting the symlink. Other Silicon Labs devices share that ID. The sensor-side wire colors are still unchecked against the ZH1.5 table.

## MDD3A

Control is two PWM inputs per motor, not a DIR pin plus one PWM.

| Parameter | Published value |
| --- | --- |
| Logic low | 0–0.5 V |
| Logic high | 1.7–12 V. A 3.3 V GPIO high is in range. |
| PWM frequency | DC to 20 kHz. The output follows the input frequency. |
| Inputs | M1A, M1B, M2A, M2B |
| 5VO | 5 V, 200 mA maximum. Leave open. See [power](power-wiring.md). |

| Input A (M1A or M2A) | Input B (M1B or M2B) | Bridge |
| --- | --- | --- |
| Low | Low | Brake |
| PWM high | Low | One direction. Duty sets speed. |
| Low | PWM high | The other direction. Duty sets speed. |
| High | High | Brake |

The datasheet's forward and back labels follow the motor leads. Swapping the leads on the output terminal reverses the track. Record the sign at the [smoke test](../bringup/index.md). `invert_left` and `invert_right` flip one side after that test. Both default to false. M1 is left and M2 is right in the driver until the test says otherwise.

Four inputs need four PWM signals. The Pi 5 hardware PWM overlay exposes two channels, so Phase 1 uses lgpio `tx_pwm` at 20 kHz, the MDD3A maximum, on four GPIOs. The header pins are TBD. `motor_driver.yaml` leaves `gpio_m1a`, `gpio_m1b`, `gpio_m2a`, and `gpio_m2b` at `-1`. That value means unset. `dry_run` does not open GPIO. `gpio_chip` defaults to 4, the Pi 5 RP1 header on current kernels. Confirm with `ls /dev/gpiochip*` on the image before `dry_run:=false`.

### Pi connection

| MDD3A | Function | Pi 5 | Status |
| --- | --- | --- | --- |
| M1A | Motor 1 PWM A | TBD | Not wired |
| M1B | Motor 1 PWM B | TBD | Not wired |
| M2A | Motor 2 PWM A | TBD | Not wired |
| M2B | Motor 2 PWM B | TBD | Not wired |
| GND | Logic ground | Pi GND, pin TBD | Not wired |
| 5VO | 5 V / 200 mA output | Leave open | Do not connect |
| VB+ / VB− | Pack input | 3S LiPo, after the motor voltage limit | Not connected |
| Motor 1 terminal | M1A / M1B screws | Left or right track, TBD | Not connected |
| Motor 2 terminal | M2A / M2B screws | The other track, TBD | Not connected |

Signal ground, pack polarity, and the 5VO prohibition are checklist items on [Power and wiring](power-wiring.md).
