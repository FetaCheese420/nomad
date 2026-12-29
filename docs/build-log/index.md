# Build log

Newest entry first. Bench measurements go here. Vendor figures stay on the [architecture](../architecture/index.md) and hardware pages.

## 2026-12-29

- Pi 5 rebuild of `main` on Ubuntu Server 26.04.1. `colcon build --symlink-install` built the five packages in `ros2_ws/src` (`nomad_description`, `nomad_ld19_driver`, `nomad_motor_driver`, `nomad_dashboard`, `nomad_bringup`) in 47 s. `colcon test --python-testing pytest` reported 311 tests and 0 failures.

## 2026-12-20

- Stage 3 Pi 5 bench verification. Ubuntu Server 26.04.1 LTS (64-bit, kernel `7.0.0-1024-raspi aarch64`), Python 3.14.4, ROS 2 Lyrical Luth. `pwm-4chan-pi5.dtbo` compiled and installed to `/boot/firmware/current/overlays/` and `/etc/flash-kernel/dtbs/overlays/`; `[pi5] dtoverlay=pwm-4chan-pi5` active. After reboot: `pwmchip0` → `1f00098000.pwm` (`npwm=4`), `pwmchip1` → `1f0009c000.pwm` (fan); `pinctrl` GPIO12/13=`a0`, GPIO18/19=`a3`; non-root `root:gpio` export/unexport of `pwmchip0/pwm0`; Wi-Fi power-save `off`; `dialout` and `gpio` active. All 4 ROS 2 Lyrical packages built natively in 17.7 s; 192/192 native tests passed (38 C++17 `nomad_ld19_driver`, 154 Python 3.14.4 `nomad_motor_driver`). Dual-SSID Wi-Fi `key-management: "psk"` verified on Site A and Site B. Next gate: Stage 4 LD19 USB-UART bring-up.
- Software gates now include a static ROS parameter validator, checksum-verified `actionlint`, and `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` in CI. The Pi 5 overlay source is packaged at `hardware/overlays/pwm-4chan-pi5.dts`. `scripts/setup-pi5.sh` installs `device-tree-compiler`, compiles that overlay into the active firmware overlays directory, drops unused `gpiod` / `python3-lgpio` packages, and runs `rosdep update` as the login user.
- CI keeps Pages deploys from being cancelled on `main`, moves external link checks to a nightly workflow, and adds a safety case plus ADR-001 through ADR-004. `/cmd_vel` uses reliable depth-1 QoS. No new bench measurement.

## 2026-12-19

- Software on `main` now includes 20 kHz RP1 sysfs PWM (`nomad_motor_driver`), native C++17 `nomad_ld19_driver` (450-bin `/scan`, `/dev/ld19`), lifecycle `slam_toolbox` auto-configure/activate, `use_sim_time`, and `laser_yaw`. `scripts/setup-pi5.sh` gained `--upgrade`, PWM udev, and `ID_MM_DEVICE_IGNORE` on the LD19 rule. None of that has been run on the Pi. No new bench measurement. Chassis, MDD3A, and LD19 power are unchanged from 2026-12-17.
- At that date `scripts/setup-pi5.sh` still did not install the `pwm-4chan-pi5` overlay. Stage 5 was the overlay step.

## 2026-12-17

- Stage 0 run on a Pi 5, Ubuntu Server 26.04.1 arm64, powered from the Anker 737. `nomad.local` did not resolve until `avahi-daemon` (the image ships neither that nor `iw`). Wi-Fi joined on the second power cycle. The first `apt` waited on `unattended-upgrades` (`unattended-upgrade --download-only`). Trigger processing printed a D-Bus `Transport endpoint is not connected` / `Failed to connect to system scope bus` line, then a reboot. The login banner reported the supply is not capable of 5 A. USB peripherals stay at 600 mA on this bank.
- `sudo rpi-eeprom-update` printed `BOOTLOADER: up to date`, CURRENT `Fri Sep 25 2026`, LATEST `Mon Dec 8 2025`, RELEASE `default`. The command is already on the image, from the `rpi-eeprom` package. `iw wlan0 get power_save` printed `Power save: on`. `iw reg get` showed global `country DE: DFS-ETSI` and `phy#0` `country 99: DFS-UNSET`.
- `scripts/setup-pi5.sh` has still not been run. Chassis, MDD3A, and LD19 power are unchanged from 2026-12-13.

## 2026-12-13

- Purchased BOM ordered 2026-12-10: Devastator ROB0128 (BerryBase, 79.90 €), Raspberry Pi 5 4 GB bare board RPI5-4GB (BerryBase, 123.90 €), Armor Fan Case RPI5-ARC-FA black (BerryBase, 13.90 €), youyeetoo FHL-LD19 kit with adapter (Amazon.de, 72.50 €), Seeed Studio MAKER MDD3A (OpenELAB, 20.54 € including shipping).
- LD19 kit arrived 2026-12-12. Not powered. Host side is a USB-UART adapter. `lsusb` has not confirmed the VID:PID. The udev rule assumes CP2102 `10c4:ea60`.
- MDD3A shipped 2026-12-11. Not received.
- Chassis, Pi 5, and fan case expected 2026-12-14.
- 3S LiPo packs and an Anker 737 were already on hand. Pack capacity, connector, and the bank's negotiated 5 V current are unmeasured.
- Repository initialized and the MkDocs site scaffolded. No rail has been energized.
- Target image set to Ubuntu 26.04 LTS Server (Resolute) and ROS 2 Lyrical Luth (LTS until May 2031).
- `ros2_ws/src` holds `nomad_description`, `nomad_motor_driver`, and `nomad_bringup`. `scripts/setup-pi5.sh` is the Pi provisioning script. The script has not been run. The workspace has not been built on a Pi.
- Phase 1 motor policy, because the 3S pack is above the 7.5 V motor rating: hard 50% PWM cap, slew-rate ramp, `cmd_vel` watchdog at 0.5 s. Not exercised on hardware. URDF origins are provisional until assembly.
- Phase 1 odometry is laser scan matching. No wheel encoders. No IMU. Optional later IMU is a BNO085 (UART-RVC or SPI) or an ICM-42688-P.
- Commissioning runbook added under `docs/runbook/`. Reference pages stay in place. No stage has been executed.
- Still open: GPIO assignments, motor-terminal regulator, as-built mass (LD19 remains the vendor 47 g), current under load.
