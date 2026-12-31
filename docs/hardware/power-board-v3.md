# Power board v3

v3 is the low-cost integrated board. v1 is the complex integrated board. v2 is the simple carrier. v4 is the simplified USB-PD board. All four designs stay in the repository. None is fabricated, and Phase 1 wiring stays in force.

v3 takes 20 V from an on-board USB-C sink, keeps both bucks off until that contract exists, and makes a 5.12 V buck rail for the Pi and 6.0 V for the MDD3A. The 5.12 V setpoint keeps the OVLO trip near 6.0 V. A back-to-back load switch blocks back-feed onto the input. GPIO17 enables the motor rail. The motor rail defaults off. Use a short 5 A e-marked cable from J2 to the Pi, and set `PSU_MAX_CURRENT=5000`.

The project, BOM, pinout, calculations, bring-up checklist, and accepted risks are in [`hardware/power-board-v3/README.md`](https://github.com/FetaCheese420/nomad/tree/main/hardware/power-board-v3).

Set `PSU_MAX_CURRENT=5000` on the Pi 5 before using the 5 A rail. That setting skips USB-PD and assumes 5 A. J2 still advertises 3 A. Use a short 5 A e-marked cable. J2 plugs into the Pi USB-C power inlet, so the Pi is powered only through J2 while that cable is connected.

Open `hardware/power-board-v3/nomad-power-board-v3.kicad_pro` in KiCad 10.0.x.
