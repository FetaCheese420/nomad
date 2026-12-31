# Power board v1

Four KiCad 10 designs live in the repository. None is fabricated, and none replaces the Phase 1 wiring.

- **v1** is the complex integrated board in [`hardware/power-board/`](https://github.com/FetaCheese420/nomad/tree/main/hardware/power-board).
- **v2** is the simple carrier in [`hardware/power-board-v2/`](https://github.com/FetaCheese420/nomad/tree/main/hardware/power-board-v2). See [Power board v2](power-board-v2.md).
- **v3** is the low-cost integrated board in [`hardware/power-board-v3/`](https://github.com/FetaCheese420/nomad/tree/main/hardware/power-board-v3). See [Power board v3](power-board-v3.md).
- **v4** is the simplified USB-PD board in [`hardware/power-board-v4/`](https://github.com/FetaCheese420/nomad/tree/main/hardware/power-board-v4). See [Power board v4](power-board-v4.md).

Phase 1 still powers the Pi from the Anker 737 and the motors from the 3S pack, with the 50% duty cap, the 0.50 duty/s slew, and the 0.5 s watchdog. See [Power and wiring](power-wiring.md).

## v1

The v1 design takes 20 V from a USB-C sink, monitors that input with an INA226, and makes 5.1 V for the Pi and 6.0 V for the MDD3A. CH224A requests 20 V. A TVS sits at J1, then a 7 A fuse, then a PD_PG-gated eFuse, so the connector sees less than 10 µF at attach. A yellow-green LED lights when CH224A reports 20 V power-good. An amber LED lights only when the 6.0 V enable pin is high. The motor rail defaults off. It turns on only when GPIO17 is high, the normally closed E-STOP on J10 is closed, and the watchdog latch is armed. The TPS3431 watchdog pulse clears that latch. GPIO25 re-arms it after the GPIO23 heartbeat is running. An optional turret sheet adds a DNP 6.0 V servo rail, a current-limited servo bulk switch, a PCA9685 at 0x41, and four servo headers. A DNP second INA226 on the motor rail is address 0x44. J11 is a Qwiic connector on I2C1. The camera does not connect to this board. Design notes, the power budget, the GPIO map, and the KiCad review commands are in the project README.

Never power the Pi from its own USB-C while this board is connected. J2 is the Pi supply.

Firmware for the heartbeat, the watchdog re-arm, and PCA9685 output setup is a follow-up. Until that firmware exists, the motor rail stays off and servos should stay unplugged.

Open `hardware/power-board/nomad-power-board.kicad_pro` in KiCad 10.0.x.
