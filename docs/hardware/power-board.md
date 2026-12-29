# Power board

A KiCad 10 design for a USB-PD power board lives in the repository at [`hardware/power-board/`](https://github.com/FetaCheese420/nomad/tree/main/hardware/power-board). It is not fabricated, and it does not replace the Phase 1 wiring.

Phase 1 still powers the Pi from the Anker 737 and the motors from the 3S pack, with the 50% duty cap, the 0.50 duty/s slew, and the 0.5 s watchdog. See [Power and wiring](power-wiring.md).

The board design takes 20 V from a USB-C sink, monitors that input with an INA226, and makes 5.1 V for the Pi and 6.0 V for the MDD3A. The motor rail defaults off. An optional turret sheet adds a DNP 6.0 V servo rail, a PCA9685 at 0x41, and four servo headers. The camera does not connect to this board. Design notes, the power budget, the I2C address map, and the KiCad review commands are in the project README.

Open `hardware/power-board/nomad-power-board.kicad_pro` in KiCad 10.0.x.
