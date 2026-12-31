# NOMAD { .nomad-home-title }

<div class="nomad-hero">
  <p class="nomad-kicker">Hardware manual · ROS 2 Lyrical</p>
  <p>Navigation &amp; Odometry Mobile Autonomous Demonstrator. Tracked base for ROS 2 localization on real hardware: Raspberry Pi 5 (4 GB), LD19 360° DToF lidar, DFRobot Devastator chassis, Seeed Studio MAKER MDD3A.</p>
  <ul class="nomad-specs">
    <li><strong>OS</strong>Ubuntu Server 26.04.1 LTS</li>
    <li><strong>ROS</strong>Lyrical Luth, LTS to May 2031</li>
    <li><strong>Motors</strong>20 kHz RP1 PWM, 50% cap</li>
    <li><strong>Lidar</strong><code>nomad_ld19_driver</code>, 450 bins</li>
    <li><strong>Owner</strong><a href="https://github.com/FetaCheese420">FetaCheese420</a></li>
  </ul>
</div>

**TBD** means this build has not measured or assigned the value. Vendor and datasheet figures are labeled as such. They are not measurements of the received parts. The only mass treated as given is the LD19 at 47 g.

Commission in the [runbook](runbook/index.md). Keep the [quick reference](quick-reference.md) open at the bench.

## Build status

Current summary — see the [build log](build-log/index.md) for the dated bench record and measurements.

| Area | State |
| --- | --- |
| Mechanical | Chassis and Armor Fan Case assembly not yet recorded in the build log. Mounts not designed. |
| Compute | Pi 5 received; Ubuntu Server 26.04.1 LTS (Resolute) flashed and Stage 0 bench bring-up run on the Anker 737 (see [2026-12-17](build-log/index.md#2026-12-17)). Stage 3 bench verification on 2026-12-20: kernel `7.0.0-1024-raspi aarch64`, Python 3.14.4, ROS 2 Lyrical Luth (see [2026-12-20](build-log/index.md#2026-12-20)). |
| Sensing | LD19 on hand since 2026-12-12. Not yet powered. CP2102 USB-UART adapter not yet confirmed with `lsusb`. Driver is native `nomad_ld19_driver`. Next gate is Stage 4 LD19 USB-UART bring-up. |
| Actuation | MDD3A not yet powered or wired. Assigned RP1 PWM pins: GPIOs 12, 13, 18, 19. `motor_driver.yaml` channel indices stay `-1` until Stage 5 continuity checks. 2026-12-20 Stage 3: `pwm-4chan-pi5.dtbo` compiled and installed; `[pi5] dtoverlay=pwm-4chan-pi5` active; post-reboot `pwmchip0` is `1f00098000.pwm` (`npwm=4`). |
| Power | Anker 737 boots the Pi 5 (600 mA USB peripheral cap active). 3S motor pack not yet connected. Phase 1 uses a hard 50% PWM duty cap, 0.50 duty/s slew, and 0.5 s watchdog. A motor regulator is still unselected. |
| Software | Five packages in `ros2_ws/src` (`nomad_description`, `nomad_ld19_driver`, `nomad_motor_driver`, `nomad_dashboard`, `nomad_bringup`) built natively on the Pi on 2026-12-29 in 47 s; `colcon test --python-testing pytest` reported 311 tests and 0 failures. Dual-SSID Wi-Fi `key-management: "psk"` verified on Site A and Site B. The 2026-12-20 Stage 3 record is the earlier four-package build. |

## Sections

<div class="nomad-cards">
  <a class="nomad-card" href="runbook/"><strong>Runbook</strong><span>Ordered stages, entry criteria, pass/fail gates, browser-local ticks.</span></a>
  <a class="nomad-card" href="quick-reference/"><strong>Quick reference</strong><span>Pin map, topics, TF, launch args, and the commands used at the bench.</span></a>
  <a class="nomad-card" href="architecture/"><strong>Architecture</strong><span>Block diagram, BOM, power budget, mass, open items.</span></a>
  <a class="nomad-card" href="architecture/safety-case/"><strong>Safety case</strong><span>Phase 1 invariants, FMEA, and the verification matrix.</span></a>
  <a class="nomad-card" href="hardware/power-wiring/"><strong>Power and wiring</strong><span>Phase 1 vs Phase 2, common ground, LiPo safety, power order.</span></a>
  <a class="nomad-card" href="hardware/power-board/"><strong>Power board v1</strong><span>Complex KiCad 10 USB-PD design, with a latched motor safe-state, status LEDs, and an optional DNP turret sheet. Not fabricated. Phase 1 wiring stays in force.</span></a>
  <a class="nomad-card" href="hardware/power-board-v2/"><strong>Power board v2</strong><span>Simple carrier for a 20 V trigger wired to the board, with 5 V and 6 V modules and a mechanical motor E-STOP. Not fabricated.</span></a>
  <a class="nomad-card" href="hardware/power-board-v3/"><strong>Power board v3</strong><span>Low-cost integrated USB-PD board with a 5.12 V Pi buck rail and a current-limited 6 V motor rail. Not fabricated.</span></a>
  <a class="nomad-card" href="hardware/power-board-v4/"><strong>Power board v4</strong><span>Simplified USB-PD board with a 5.12 V Pi rail, a current-limited 6 V motor rail, and INA226 sensing. Not fabricated.</span></a>
  <a class="nomad-card" href="hardware/pinout-interfaces/"><strong>Pinout and interfaces</strong><span>LD19 USB-UART, MDD3A RP1 PWM, overlay and udev.</span></a>
  <a class="nomad-card" href="hardware/mounts-cad/"><strong>Mounts and CAD</strong><span>Fan-case clearance, scan plane, 0° lidar arrow, glTF preview.</span></a>
  <a class="nomad-card" href="bringup/"><strong>Bring-up</strong><span>Ubuntu 26.04, Lyrical, lidar bench check, motor smoke test.</span></a>
  <a class="nomad-card" href="software/"><strong>Software</strong><span>Packages, 50% cap, lifecycle SLAM, TF tree, bags.</span></a>
  <a class="nomad-card" href="build-log/"><strong>Build log</strong><span>Dated bench record. Measurements live here, not in the ticks.</span></a>
</div>

Published docs: <https://fetacheese420.github.io/nomad/>
