# Power board v2

v2 is the simple carrier. v1 is the complex integrated board. Both designs stay in the repository. Neither is fabricated, and Phase 1 wiring stays in force.

The carrier takes 20 V from a USB-C PD trigger wired to J1, fuses and clamps that input, and measures it with an INA226 and a Kelvin shunt on the board. A Pololu D36V50F5 makes 5 V for the Pi. R5 holds that rail off while the input is still 5 V. J5 is a USB-C receptacle, and a short cable carries that 5 V to the Pi USB-C port. A Pololu D36V50F6 makes 6 V for the MDD3A. GPIO17 enables the motor buck, and that buck defaults off. A normally closed E-STOP opens the motor supply with no logic in that path.

The outline is 86 mm × 56 mm. The footprints are placed. The copper is not routed. J5 is an HRO TYPE-C-31-M-17 USB-C receptacle. D1 and D4 are SMC TVS diodes.

The project, BOM, pinout, power budget, layout notes, bring-up checklist, and accepted risks are in [`hardware/power-board-v2/README.md`](https://github.com/FetaCheese420/nomad/tree/main/hardware/power-board-v2).

J5 advertises 3 A with one 10 kΩ pull-up on each CC pin. Set `usb_max_current_enable=1` on the Pi. Never power the Pi from a second supply while J5 is connected.

Open `hardware/power-board-v2/nomad-power-board-v2.kicad_pro` in KiCad 10.0.x.
