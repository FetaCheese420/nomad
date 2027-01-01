# Changelog

All notable changes to this repository are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Simplified power-board v4 under `hardware/power-board-v4/`: one USB-C PD input at 20 V, a 5.12 V Pi rail, a current-limited 6 V motor rail, input and Pi overvoltage cutoffs, and INA226 sensing on all three rails. Design decisions are in `hardware/power-board-v4/DECISIONS.md`. v1, v2, and v3 are unchanged.
- Low-cost power-board v3 under `hardware/power-board-v3/`: on-board USB-C PD sink at 20 V, a 5.12 V Pi buck rail, and a current-limited 6 V motor rail enabled by GPIO17. v1 and v2 are unchanged.
- Power-board v3 Pi protection: 5.12 V setpoint, OVLO trip at or below 6.03 V, UVLO startup margin of 0.206 V, and D4 changed to SMCJ6.5A. Q6 sits beside Q1, and D4 and D5 sit beside U4.
- Power-board v3 review fixes: RPW0010A land pattern, outward USB-C placement, Pi-rail TVS and OUT Schottky, OVLO recovery above the rail, back-to-back load switch with a 33.0 kΩ gate-source resistor, and locked LED parts.
- Power-board v3 load switch: C2 is gate-to-drain and C4 is a 220 nF gate-to-source capacitor, so an attach ramp stays below the Q1 threshold and a re-enable keeps the inrush limit.
- Simple power-board v2 carrier under `hardware/power-board-v2/`: 20 V trigger wired to J1, Pololu 5 V and 6 V modules, one INA226 input monitor, and a mechanical motor E-STOP. The existing integrated board is labeled v1 and stays at `hardware/power-board/`.
- Power-board v2 review fixes: corrected Pololu socket pin map, R5 hold-off on the Pi rail, 5 A fuse and matching clips, INA226 shunt wiring, and motor-side TVS and LED.
- Power-board cross-review fixes: CH224A 20 V sink, PD_PG-gated TPS26631 eFuse, Kelvin shunts, Eco-mode motor buck with a 6 V TVS, latched watchdog re-arm on GPIO25, debounced E-STOP, and a symbol-to-footprint pin check in the KiCad CI job.
- udev rule `99-vcio.rules` so `/dev/vcio` is group `video` mode `0660`. Stage 3 installs it and adds the login user to `video`.
- Dashboard device pairing: `ros2 run nomad_dashboard pair`, hashed per-device credentials, and `devices list` / `devices revoke`.
- WebSocket Origin allowlist, first-message auth, auth timeout, per-peer lockout, strict frame schema, security headers, and an audit log summarized on `/diagnostics`.
- `docs/security.md` threat model and ASVS 5.0 L1 checklist. Bandit in CI.
- KiCad 10 project for the NOMAD USB-PD power board v1 under `hardware/power-board/`. Design only; Phase 1 wiring is unchanged.
- Optional DNP turret sheet on that power board: a separate 6.0 V servo rail, PCA9685 at 0x41, and four servo headers. Unpopulated, the rest of the board is unchanged.
- Power-board design review: TVS2200DRV input clamp, CH224K PG on GPIO22, TPS3431 motor watchdog on GPIO23, INA226 Alert on GPIO24, E-STOP AND gate, Qwiic connector, DNP motor-rail INA226 at 0x44, and a 17.5 A motor terminal. The reverse-polarity FET is removed.
- Power-board status LEDs: green D6 for CH224K 20 V power-good, and amber D7 for the 6.0 V enable. Each LED is about 2 mA and is switched by a FET so the sense net is not loaded.
- Self-made `nomad_dashboard` (rclpy + aiohttp) with a static frontend, one-driver teleop, and a token-gated WebSocket. Off by default behind `use_dashboard`.
- Latching `/nomad_motor_driver/estop` (`std_srvs/srv/SetBool`) that zeros outputs and ignores `/cmd_vel` until release.
- Dashboard E-STOP release is limited to the active driver. Engage stays available to every authenticated client. A driver disconnect leaves the latch engaged.
- Phase-1 `/diagnostics` telemetry at 1 Hz from `nomad_ld19_driver`, `nomad_motor_driver`, and `nomad_health` in `nomad_bringup`.
- PTY-backed `ld19_node` test covering 450-bin `/scan` publish and USB-UART reconnect after hangup.
- Runtime LifecycleNode launch test for the bring-up configure → inactive → activate chain.
- Privacy detectors for RFC 1918 addresses, concrete Wi-Fi SSIDs, and street or postal patterns.
- Safety case, ADR-001 through ADR-004, pre-commit hooks, pull-request and issue templates, `SECURITY.md`, and this changelog.
- Nightly external link check. `mypy` on `scripts/` and `nomad_motor_driver`. Script to copy the Dockerfile image digest into `ci.yml`.

### Changed

- Power-board v4 review fixes: TVS2200DRVR input clamp, lower-resistance Pi OVP FET, input OVP turn-off and cold-trip resistors, motor-enable level shift, and updated inlet, clamp, and bring-up notes. v1 and v3 are unchanged.
- Power-board v4 independent-review fixes: ATL431 Pi OVP reference, regenerated JLC placement file, CASE 511AB Q8 land, shunt lands with Kelvin taps, a second Pi-buck input capacitor, and bring-up limits for the input TVS and the buck temperatures. v1 and v3 are unchanged.
- Power-board v4 round-2 placement fixes: shunt lands keep the datasheet pads and take Kelvin traces from the inner pad edges, Q8 drain pads drop the overlapping paste, U2 stitching vias sit on the PGND and input-capacitor grounds, and L1, L2, R73, R36, and R33 move beside the parts they serve. v1 and v3 are unchanged.
- Software docs: LD19 stale-scan ERROR fires when scan age is `>= serial_timeout_ms`. Nav2 must set `enable_stamped_cmd_vel: false` because the motor driver subscribes to unstamped `Twist`.
- Stage 3 and the current software summary list the five workspace packages, including `nomad_dashboard`.
- Dashboard authentication no longer uses a shared launch token or a `?token=` query parameter.
- Ubuntu 26.04 PWM overlay install uses `os_prefix` / `current/overlays/` and persists the `.dtbo` under `/etc/flash-kernel/dtbs/overlays/`.
- `ros2-apt-source` is pinned to 1.3.0 and checksum-verified.
- LD19 `LaserScan` stamps the first ray and sets `time_increment` from `scan_bins - 1`.
- `MotorNode` rejects Phase-1 slew and watchdog values above 0.50 duty/s and 0.5 s.
- `check_params.py` requires `scan_bins == 450` and every declared `ld19.yaml` key.
- Non-ROS CI jobs now run on Python 3.14. Ruff and mypy keep a 3.12 syntax target.
- Pages artifact upload is a `main`-only job. `zensical` runs with `contents: read`.
- `main` CI runs are not cancelled mid-deploy. External lychee is no longer a pull-request or deploy gate.
- `/cmd_vel` uses reliable depth-1 QoS. `description.launch.py` resolves `xacro` with `FindExecutable`.
- ROS CI skips `slam_toolbox` Ceres/Qt/Mesa packages and caches apt archives plus rosdep metadata.
- Ruff now selects `B`, `S`, and `SIM` in addition to `E`, `F`, `I`, and `UP`.

### Fixed

- Dashboard stylesheet link is relative (`app.css`) so the nightly lychee check can resolve it next to `index.html`. The page is still served at `/`, so the browser still loads `/app.css`.
- Power-board v4 schematic now includes mounting holes H1–H4, matching the PCB. KiCad CI runs `--schematic-parity` on the placed v3 and v4 boards.
- v4 D-13 now records DZ1 cathode on `Q7_B`. Pinout and quick-reference docs name the v3 and v4 GPIO17, I2C, and Alert connections, including the v4 10.0 kΩ GPIO17 resistor.
- v3 and v4 JLCPCB upload uses `jlc-bom.csv` with JLC headers and no `TOTAL` row. The costing `bom.csv` keeps the cost summary.
- `nomad_health: pi5_host` reports WARN with `throttled_hex=unavailable` when `vcgencmd get_throttled` cannot be read, including a missing binary or a `/dev/vcio` permission error. An unreadable flag is no longer treated as healthy.
- Ubuntu `/dev/vcio` is reachable by the unprivileged health node after the `video` udev rule. Runbooks no longer treat `sudo vcgencmd` as the permission fix.
- LD19 `/diagnostics` returns to OK after a reconnect once scans are healthy again. `reconnect_count` stays a lifetime key-value. Disconnects and failed reconnects remain ERROR.
- Stage 0 netplan templates set `auth.key-management: "psk"` so Ubuntu 26.04/`brcmfmac` does not default WPA2-PSK APs to WPA3-SAE.
- `ld19_node` reconnects after USB-UART `POLLHUP`/`EOF` instead of calling `rclcpp::shutdown()`.
- `publish_scan()` uses `first_ray_stamp_ns()` so the first-ray stamp stays in integer nanoseconds.
- Synthetic LD19 bag `time_increment` is `scan_time / 449`.
- `scripts/setup-pi5.sh` reads the normal-boot `os_prefix` from `[all]` / `[pi5]` and ignores the Ubuntu 26.04 `[tryboot]` slot.
- Runbook `localStorage.setItem` no longer throws in private mode or over quota.
- Gate logs in the Actions step summary use a 4-tilde fence.
- Dashboard revocation now polls every 2 s even when a client sends no frames, and a revoked browser returns to the pairing gate after the session has opened.
- Dashboard E-STOP engage and release both halt a held drive command. `hold` is rejected while the latch is set, and the phone pad stays disabled until the driver releases.
- `ld19_node` stays up and retries when `/dev/ld19` is absent at startup.
- The motor driver exits cleanly when `SIGINT` races an incoming subscription message, and it still raises that conversion error while the context is alive.
- Privacy checks now catch Tailscale `*.ts.net` names, CGNAT tailnet addresses, and commit names or messages in the checked range.
- Pairing-code hashing no longer holds the session store lock, and an active driver's E-STOP is not delayed by a revocation disk read on every frame.
- Dashboard teleop coalesces pad motion to 20 Hz and sends one hold frame per heartbeat tick, so a phone or mouse stays under the 50 message/s cap.
- E-STOP engage blocks `hold` as soon as the request starts, including while the motor service call is in flight, and a CLI latch stops a held drive command.

## [2026-12-20]

### Added

- Hardware-manual docs theme, quick-reference sheet, and pinout figure ([#12](https://github.com/FetaCheese420/nomad/pull/12)).
- Parameter YAML validator, checksum-verified `actionlint`, fail-closed SIL, and packaged Pi 5 PWM overlay ([#13](https://github.com/FetaCheese420/nomad/pull/13)).

## [2026-12-19]

### Added

- Privacy and commit-email hygiene gate ([#10](https://github.com/FetaCheese420/nomad/pull/10)).
- Native `nomad_ld19_driver`, lifecycle `slam_toolbox`, and Pi provisioning fixes ([#11](https://github.com/FetaCheese420/nomad/pull/11)).

### Changed

- Motor driver: 50% cap, slew, watchdog, fail-closed twists, 20 kHz RP1 sysfs PWM ([#9](https://github.com/FetaCheese420/nomad/pull/9)).

## [2026-12-18]

### Added

- Stage 0 record of the Pi 5 Ubuntu 26.04.1 bring-up ([#8](https://github.com/FetaCheese420/nomad/pull/8)).

## [2026-12-17]

### Added

- Second Wi-Fi site in Stage 0 ([#6](https://github.com/FetaCheese420/nomad/pull/6)).
- Stage 0 Imager flash and first boot ([#7](https://github.com/FetaCheese420/nomad/pull/7)).

## [2026-12-14]

### Added

- MkDocs Material docs and GitHub Pages workflow ([#1](https://github.com/FetaCheese420/nomad/pull/1)).
- ROS 2 Lyrical workspace and Pi 5 bring-up notes ([#2](https://github.com/FetaCheese420/nomad/pull/2)).
- Strict CI for the stack and docs ([#3](https://github.com/FetaCheese420/nomad/pull/3)).
- Node 24 Actions majors and Dependabot ([#4](https://github.com/FetaCheese420/nomad/pull/4)).
- arm64 ROS CI, SIL smoke test, and supply-chain pins ([#5](https://github.com/FetaCheese420/nomad/pull/5)).
