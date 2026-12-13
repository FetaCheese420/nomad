# Build log

Newest entry first. Bench measurements go here. Vendor figures stay on the [architecture](../architecture/index.md) and hardware pages.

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
