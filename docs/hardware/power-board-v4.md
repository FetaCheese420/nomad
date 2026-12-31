# Power board v4

v4 is the simplified USB-PD board. v1, v2, and v3 stay in the repository. None is fabricated, and Phase 1 wiring stays in force.

v4 takes 20 V from one USB-C sink, keeps the bucks off VBUS until that contract exists, and makes a 5.12 V rail for the Pi and a 6.0 V rail for the MDD3A. GPIO17 enables the motor rail. Three INA226 devices measure the input, the Pi rail, and the motor rail. The Pi inlet budget at 5 A is 4.687 V at 25 °C and 4.663 V hot, both above the 4.63 V warning. The BOM has 78 parts and totals 17.6941 USD, about 16.60 EUR. Use a short 5 A cable from J2 to the Pi, and set `PSU_MAX_CURRENT=5000`.

The project, BOM, pinout, calculations, and bring-up checklist are in [`hardware/power-board-v4/README.md`](https://github.com/FetaCheese420/nomad/tree/main/hardware/power-board-v4). Each design decision is in [`hardware/power-board-v4/DECISIONS.md`](https://github.com/FetaCheese420/nomad/blob/main/hardware/power-board-v4/DECISIONS.md).

Open `hardware/power-board-v4/nomad-power-board-v4.kicad_pro` in KiCad 10.0.x.
