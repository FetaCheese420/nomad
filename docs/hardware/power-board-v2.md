# Power board v2

v2 is the simple carrier. v1 is the complex integrated board. v3 is the low-cost integrated board. All three designs stay in the repository. None is fabricated, and Phase 1 wiring stays in force.

The carrier takes 20 V from a USB-C PD trigger wired to J1, fuses and clamps that input, and measures it with one INA226 module. A Pololu D36V50F5 makes 5 V for the Pi. R5 holds that rail off while the input is still 5 V. A Pololu D36V50F6 makes 6 V for the MDD3A. GPIO17 enables the motor buck, and that buck defaults off. A normally closed E-STOP opens the motor supply with no logic in that path.

The project, BOM, pinout, power budget, layout notes, bring-up checklist, and accepted risks are in [`hardware/power-board-v2/README.md`](https://github.com/FetaCheese420/nomad/tree/main/hardware/power-board-v2).

Never power the Pi from its own USB-C while J5 is feeding the Pi header.

Open `hardware/power-board-v2/nomad-power-board-v2.kicad_pro` in KiCad 10.0.x.
