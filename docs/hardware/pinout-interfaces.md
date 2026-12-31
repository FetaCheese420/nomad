# Pinout and interfaces

LD19 electrical and UART data below are from the order and from the LD19 development manual (ZH1.5 connector, 230400 8N1, PWM-grounded internal speed). MDD3A input behaviour is from the Cytron MDD3A datasheet, Rev 1.0, March 2019. The Seeed Studio MAKER MDD3A is that board.

Assigned motor PWM pins are GPIOs 12, 13, 18, and 19. They are not wired yet. Continuity-check each wire in [Stage 5](../runbook/stage-5.md) before writing channel indices into `motor_driver.yaml`. The Pi GND pin used for MDD3A logic ground is still TBD. Nothing on this vehicle has been wired.

## Master map

| Function | Pi 5 | Other end | Status |
| --- | --- | --- | --- |
| Compute power | USB-C | Anker 737 | Stage 0 done |
| Lidar USB | USB-A | CP2102 → `/dev/ld19` | Adapter ID unconfirmed |
| M1A PWM | GPIO 12, pin 32, channel 0 | MDD3A M1A | Assigned, not wired |
| M1B PWM | GPIO 13, pin 33, channel 1 | MDD3A M1B | Assigned, not wired |
| M2A PWM | GPIO 18, pin 12, channel 2 | MDD3A M2A | Assigned, not wired |
| M2B PWM | GPIO 19, pin 35, channel 3 | MDD3A M2B | Assigned, not wired |
| Logic ground | Pi GND, pin TBD | MDD3A GND | Not wired |
| Motor pack | — | 3S → fuse → VB+/VB− | Not connected |
| 5VO | — | leave open | Do not connect |
| Header UART | GPIO 14/15 | unused | LD19 is USB |
| Power-board I2C | GPIO 2/3 | v1: INA226 at 0x40, PCA9685 at 0x41 only if the turret section is fitted, DNP motor-rail INA226 at 0x44, and J11 Qwiic on the same bus. v2: INA226 module at 0x40 through J8 pins 3 and 4. v3: no I2C. v4: J4 pin 3 SDA and pin 4 SCL. INA226 devices at 0x40, 0x41, and 0x44. | Power-board design, not Phase 1 wiring |
| Motor-rail enable request | GPIO 17, pin 11 | v1: J4 pin 5. The 6.0 V rail also needs the J10 E-STOP closed and the watchdog latch armed. The amber LED lights only when the 6.0 V enable pin is high. v2: J8 pin 5. GPIO17 high enables the motor buck. The J6 E-STOP is a mechanical contact and does not use this pin. v3: J4 pin 1, with GND on pin 2. GPIO17 high enables the motor rail through R32 at 1 kΩ. v4: J4 pin 5. GPIO17 high enables the motor buck through R32 at 10.0 kΩ. The rail is off when the pin floats. | Power-board design, not Phase 1 wiring |
| Turret OE | GPIO 27, pin 13 | v1 J5, only if the turret section is fitted. Pulled high, outputs off. Firmware must set PCA9685 OUTNE to high-impedance before driving OE low. v2, v3, and v4 have no turret. | Power-board design, not Phase 1 wiring |
| USB-PD power-good | GPIO 22, pin 15 | v1 J4 pin 7. CH224A PG, active low, pulled up on the board. The yellow-green PD LED is driven by a FET from that same net and does not replace the pull-up. v2, v3, and v4 do not use this pin. | Power-board design, not Phase 1 wiring |
| Watchdog heartbeat | GPIO 23, pin 16 | v1 J4 pin 8. TPS3431 WDI. Firmware toggle is a follow-up. v2, v3, and v4 do not use this pin. | Power-board design, not Phase 1 wiring |
| Input Alert | GPIO 24, pin 18 | v1 J4 pin 6. INA226 Alert, active low. Use as a bus-undervoltage warning. v2 and v3 do not use this pin. v4 J4 pin 6. The three INA226 Alert pins are wire-ORed onto this one GPIO. | Power-board design, not Phase 1 wiring |
| Watchdog re-arm | GPIO 25, pin 22 | v1 J4 pin 9. A rising edge re-arms the motor watchdog latch after the heartbeat is healthy. Firmware pulse is a follow-up. v2, v3, and v4 do not use this pin. | Power-board design, not Phase 1 wiring |

## Pi 5 40-pin header

Pin 1 is the 3V3 pin nearest the SD card end on a Pi 5. Odd pins are one row, even pins the other. Confirm orientation on the board before probing. Blue cells are the assigned RP1 PWM pins. Dark cells are GND. Red cells are 3V3 or 5 V and are not motor signals. The Pi GND pin for MDD3A logic ground is still TBD.

<div class="nomad-pin-legend">
  <span class="nomad-pin nomad-pin--pwm"><b>PWM</b><span>GPIO 12/13/18/19</span></span>
  <span class="nomad-pin nomad-pin--gnd"><b>GND</b><span>header ground</span></span>
  <span class="nomad-pin nomad-pin--pwr"><b>PWR</b><span>3V3 or 5 V</span></span>
</div>

<div class="nomad-pinout">
  <div class="nomad-pin nomad-pin--pwr"><b>1</b><span>3V3</span></div>
  <div class="nomad-pin nomad-pin--pwr"><b>2</b><span>5V</span></div>
  <div class="nomad-pin"><b>3</b><span>GPIO 2 · power-board I2C SDA</span></div>
  <div class="nomad-pin nomad-pin--pwr"><b>4</b><span>5V</span></div>
  <div class="nomad-pin"><b>5</b><span>GPIO 3 · power-board I2C SCL</span></div>
  <div class="nomad-pin nomad-pin--gnd"><b>6</b><span>GND</span></div>
  <div class="nomad-pin"><b>7</b><span>GPIO 4</span></div>
  <div class="nomad-pin"><b>8</b><span>GPIO 14 UART TX, unused</span></div>
  <div class="nomad-pin nomad-pin--gnd"><b>9</b><span>GND</span></div>
  <div class="nomad-pin"><b>10</b><span>GPIO 15 UART RX, unused</span></div>
  <div class="nomad-pin"><b>11</b><span>GPIO 17 · motor-rail enable request</span></div>
  <div class="nomad-pin nomad-pin--pwm"><b>12</b><span>GPIO 18 · M2A · pwm0 ch 2</span></div>
  <div class="nomad-pin"><b>13</b><span>GPIO 27 · v1 turret OE if fitted</span></div>
  <div class="nomad-pin nomad-pin--gnd"><b>14</b><span>GND</span></div>
  <div class="nomad-pin"><b>15</b><span>GPIO 22 · v1 power-board PG</span></div>
  <div class="nomad-pin"><b>16</b><span>GPIO 23 · v1 watchdog heartbeat</span></div>
  <div class="nomad-pin nomad-pin--pwr"><b>17</b><span>3V3</span></div>
  <div class="nomad-pin"><b>18</b><span>GPIO 24 · v1 INA226 Alert · v4 wire-ORed Alert</span></div>
  <div class="nomad-pin"><b>19</b><span>GPIO 10</span></div>
  <div class="nomad-pin nomad-pin--gnd"><b>20</b><span>GND</span></div>
  <div class="nomad-pin"><b>21</b><span>GPIO 9</span></div>
  <div class="nomad-pin"><b>22</b><span>GPIO 25 · v1 watchdog re-arm</span></div>
  <div class="nomad-pin"><b>23</b><span>GPIO 11</span></div>
  <div class="nomad-pin"><b>24</b><span>GPIO 8</span></div>
  <div class="nomad-pin nomad-pin--gnd"><b>25</b><span>GND</span></div>
  <div class="nomad-pin"><b>26</b><span>GPIO 7</span></div>
  <div class="nomad-pin"><b>27</b><span>GPIO 0 ID_SD</span></div>
  <div class="nomad-pin"><b>28</b><span>GPIO 1 ID_SC</span></div>
  <div class="nomad-pin"><b>29</b><span>GPIO 5</span></div>
  <div class="nomad-pin nomad-pin--gnd"><b>30</b><span>GND</span></div>
  <div class="nomad-pin"><b>31</b><span>GPIO 6</span></div>
  <div class="nomad-pin nomad-pin--pwm"><b>32</b><span>GPIO 12 · M1A · pwm0 ch 0</span></div>
  <div class="nomad-pin nomad-pin--pwm"><b>33</b><span>GPIO 13 · M1B · pwm0 ch 1</span></div>
  <div class="nomad-pin nomad-pin--gnd"><b>34</b><span>GND</span></div>
  <div class="nomad-pin nomad-pin--pwm"><b>35</b><span>GPIO 19 · M2B · pwm0 ch 3</span></div>
  <div class="nomad-pin"><b>36</b><span>GPIO 16</span></div>
  <div class="nomad-pin"><b>37</b><span>GPIO 26</span></div>
  <div class="nomad-pin"><b>38</b><span>GPIO 20</span></div>
  <div class="nomad-pin nomad-pin--gnd"><b>39</b><span>GND</span></div>
  <div class="nomad-pin"><b>40</b><span>GPIO 21</span></div>
</div>

Do not land 5 V on a GPIO. Pi GPIO is 3.3 V and is not 5 V tolerant. Do not power the Pi from header 5 V pins while USB-C is connected. When a power board is connected, never power the Pi from its own USB-C. On v1, J2 is the Pi supply. On v2, J5 is the Pi supply, and J8 carries 3V3, GND, SDA, SCL, and GPIO17. On v3, J2 is the Pi supply and J4 carries GPIO17 and GND. On v4, J2 is the Pi supply and J4 carries 3V3, GND, SDA, SCL, GPIO17, and ALERT.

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

`nomad_ld19_driver` converts LD19 clockwise housing angles to ROS REP-103 counter-clockwise radians and publishes a fixed 450-bin `LaserScan` from `-pi` to `pi - 2*pi/450`. With `laser_yaw` 0, the beam at 0 rad is `ranges[225]`.

### Pi connection

| LD19 | Pi 5 | Status |
| --- | --- | --- |
| TX | USB-UART. Symlink `/dev/ld19` for CP2102 `10c4:ea60`. Header UART is not used. | Rule written. Adapter ID not confirmed with `lsusb`. |
| PWM | GND, for internal 10 Hz | Land during bring-up |
| GND | Adapter ground, common with Pi GND through USB | Not metered |
| P5V | 5 V from the adapter's USB supply, if the board is wired that way. Confirm before power. | Not metered |
| No RX pin | Adapter TX stays open | Do not connect |

The kit includes a USB-UART adapter. Bring-up uses that adapter, not GPIO14/15. `udev/99-ld19-lidar.rules` symlinks a CP2102 (`10c4:ea60`) to `/dev/ld19`, mode `0660`, group `dialout`, and sets `ID_MM_DEVICE_IGNORE=1` so ModemManager does not probe the lidar UART. Confirm the ID with `lsusb` on this adapter before trusting the symlink. Other Silicon Labs devices share that ID. The sensor-side wire colors are still unchecked against the ZH1.5 table.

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

The datasheet's forward and back labels follow the motor leads. Swapping the leads on the output terminal reverses the track. Record the sign at the [smoke test](../bringup/index.md). `invert_left` and `invert_right` flip one side after that test. Both default to false. M1 is left and M2 is right in the driver until the test says otherwise. If a side runs backward, either swap that motor's two leads **or** set the invert flag. Do not do both. If left and right tracks are swapped, swap the M1 and M2 motor connectors. Invert flags do not fix a left/right swap.

Four inputs need four independent 20 kHz PWM signals (`50,000 ns` period, the MDD3A maximum). Phase 1 uses the Raspberry Pi 5 RP1 4-channel hardware PWM controller (`rp1_pwm0`, `pwm@98000` / `1f00098000.pwm`, compatible `raspberrypi,rp1-pwm`) through Linux sysfs (`/sys/class/pwm/pwmchip*`). `motor_driver.yaml` leaves `pwm_m1a`, `pwm_m1b`, `pwm_m2a`, and `pwm_m2b` at `-1` (unset) until header continuity is verified, and sets `pwm_chip: -1` to auto-detect the 4-channel RP1 header controller while rejecting the cooling-fan PWM (`rp1_pwm1` / `pwm@9c000`) and any mismatched chip. `dry_run` defaults to `true` and does not open `/sys/class/pwm`. Motor control does not use `gpiod` or software PWM.

### Pi connection

| MDD3A | Function | RP1 `pwm0` channel | Pi 5 BCM GPIO | Header pin | RP1 alt | Status |
| --- | --- | --- | --- | --- | --- | --- |
| M1A | Motor 1 PWM A | Channel 0 (`pwm0`) | GPIO 12 | 32 | `a0` | Assigned, not wired |
| M1B | Motor 1 PWM B | Channel 1 (`pwm1`) | GPIO 13 | 33 | `a0` | Assigned, not wired |
| M2A | Motor 2 PWM A | Channel 2 (`pwm2`) | GPIO 18 | 12 | `a3` | Assigned, not wired |
| M2B | Motor 2 PWM B | Channel 3 (`pwm3`) | GPIO 19 | 35 | `a3` | Assigned, not wired |
| GND | Logic ground | — | Pi GND | TBD | — | Not wired |
| 5VO | 5 V / 200 mA output | — | Leave open | — | — | Do not connect |
| VB+ / VB− | Pack input | — | 3S LiPo, after the motor voltage limit | — | — | Not connected |
| Motor 1 terminal | M1A / M1B screws | — | Left or right track, TBD | — | — | Not connected |
| Motor 2 terminal | M2A / M2B screws | — | The other track, TBD | — | — | Not connected |

Signal ground, pack polarity, and the 5VO prohibition are checklist items on [Power and wiring](power-wiring.md).

### Pi 5 4-channel RP1 PWM overlay and udev permissions

The stock `dtoverlay=pwm-2chan` overlay enables `&rp1_pwm0` (exposing all four channels in sysfs) but only pin-muxes two GPIOs (`18` and `19` by default). Repeating `dtoverlay=pwm-2chan` twice does not work because both entries target the same `pinctrl-0` property on `&rp1_pwm0`. On Ubuntu 26.04 / Pi 5, compile a 4-channel overlay (`pwm-4chan-pi5.dtbo`) that enables `&rp1_pwm0` and muxes GPIOs 12, 13, 18, and 19 to `pwm0` with internal pull-downs.

The overlay source is `hardware/overlays/pwm-4chan-pi5.dts`. It targets the Pi 5 labels `gpio` (`&rp1_gpio`) and `&rp1_pwm0`, muxes BCM GPIOs 12, 13, 18, and 19 to `pwm0`, and sets `bias-pull-down`. `scripts/setup-pi5.sh` installs `device-tree-compiler`, compiles that source with `dtc -@ -I dts -O dtb`, and installs the `.dtbo` into the active firmware overlay directory. On Ubuntu 26.04 that directory is `/boot/firmware/current/overlays/` because `config.txt` sets `os_prefix=current/`. The script also copies the `.dtbo` to `/boot/firmware/new/overlays/` when that slot exists and to `/etc/flash-kernel/dtbs/overlays/` so `flash-kernel` / `piboot-try` keep it across kernel updates. It adds `dtoverlay=pwm-4chan-pi5` under `[pi5]` in `/boot/firmware/config.txt` if it is missing, and fails if the compile or the active-slot install fails. Confirm the layout with `grep os_prefix /boot/firmware/config.txt`. Stage 5 still verifies the overlay after reboot, then continuity-checks the header.

```dts
/dts-v1/;
/plugin/;

/ {
	compatible = "brcm,bcm2712";

	fragment@0 {
		target = <&gpio>;
		__overlay__ {
			nomad_pwm0_pins: nomad_pwm0_pins {
				function = "pwm0";
				pins = "gpio12", "gpio13", "gpio18", "gpio19";
				bias-pull-down;
			};
		};
	};

	fragment@1 {
		target = <&rp1_pwm0>;
		__overlay__ {
			pinctrl-names = "default";
			pinctrl-0 = <&nomad_pwm0_pins>;
			status = "okay";
		};
	};
};
```

On the Pi, pack fuse open, if the overlay must be rebuilt by hand:

```bash
sudo apt-get install -y device-tree-compiler
dtc -@ -I dts -O dtb -o /tmp/pwm-4chan-pi5.dtbo hardware/overlays/pwm-4chan-pi5.dts
grep os_prefix /boot/firmware/config.txt
sudo install -d -m 0755 /boot/firmware/current/overlays /etc/flash-kernel/dtbs/overlays
sudo install -m 0644 /tmp/pwm-4chan-pi5.dtbo /boot/firmware/current/overlays/pwm-4chan-pi5.dtbo
sudo install -m 0644 /tmp/pwm-4chan-pi5.dtbo /etc/flash-kernel/dtbs/overlays/pwm-4chan-pi5.dtbo
sudo install -m 0644 ~/nomad/udev/99-nomad-pwm.rules /etc/udev/rules.d/99-nomad-pwm.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=pwm
```

In `/boot/firmware/config.txt`, under an existing `[pi5]` section or a new one at the end of the file:

```ini
[pi5]
dtoverlay=pwm-4chan-pi5
```

Reboot. After reboot, verify pin muxing (`a0` on GPIOs 12–13, `a3` on GPIOs 18–19) and sysfs discovery (`1f00098000.pwm`, `npwm` = `4`):

```bash
pinctrl get 12,13,18,19
ls -l /sys/class/pwm/pwmchip*/device
cat /sys/class/pwm/pwmchip*/npwm
groups    # must include gpio
```

`udev/99-nomad-pwm.rules` grants group `gpio` read/write on `/sys/class/pwm/pwmchip*` after export. `scripts/setup-pi5.sh` adds the user to `gpio`. A session started before that change cannot write sysfs PWM.

### Hardware PWM fail-safe note

RP1 hardware PWM runs autonomously in silicon once enabled. Clean shutdown (`SIGINT`, `SIGTERM`, or `SIGHUP`) stops and disables all four channels, but an abrupt process crash (`SIGKILL`, OOM kill, or kernel hang) leaves hardware PWM driving its last duty cycle until power is removed or another process disables the channels. Wire each of M1A, M1B, M2A, and M2B with:

- a **1 kΩ inline series protection resistor** between the Pi 5 GPIO pin and the MDD3A input, and
- an external **10 kΩ pull-down resistor** from the MDD3A input (MDD3A side of the 1 kΩ resistor) to GND.

The 10 kΩ pull-downs hold all four inputs low whenever Pi pins are unmuxed, booting, or high-Z; verify them with an unpowered ohmmeter check (≤ 10 kΩ from each of M1A–M2B to MDD3A GND with the Pi disconnected). The 1 kΩ series resistors form a 10:11 divider (~3.0 V at the MDD3A input, well above its 1.7 V logic-high threshold) while limiting fault current to ~1.7 mA if an MDD3A manual test button is accidentally pressed and back-feeds 5 V onto an input line. Keep the chassis **bench-tethered** (chassis raised, single-action physical kill path in hand). The v1 power-board design adds a regulated 6 V motor rail and a hardware watchdog. The v2 carrier adds a regulated 6 V motor rail and a mechanical E-STOP, without a watchdog. v3 and v4 add a regulated 6 V motor rail enabled by GPIO17, without a hardware watchdog. None of these boards is built, so Phase 1 still uses this tethered procedure.
