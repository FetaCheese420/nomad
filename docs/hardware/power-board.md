# Power board

A KiCad 10 design for a USB-PD power board lives in the repository at [`hardware/power-board/`](https://github.com/FetaCheese420/nomad/tree/main/hardware/power-board). It is not fabricated, and it does not replace the Phase 1 wiring.

Phase 1 still powers the Pi from the Anker 737 and the motors from the 3S pack, with the 50% duty cap, the 0.50 duty/s slew, and the 0.5 s watchdog. See [Power and wiring](power-wiring.md).

The board design takes 20 V from a USB-C sink, monitors that input with an INA226, and makes 5.1 V for the Pi and 6.0 V for the MDD3A. A green LED lights when CH224K reports 20 V power-good. An amber LED lights only when the 6.0 V enable pin is high. The motor rail defaults off. It turns on only when GPIO17 is high, the normally closed E-STOP on J10 is closed, and the TPS3431 watchdog sees a heartbeat on GPIO23. An optional turret sheet adds a DNP 6.0 V servo rail, a PCA9685 at 0x41, and four servo headers. A DNP second INA226 on the motor rail is address 0x44. J11 is a Qwiic connector on I2C1. The camera does not connect to this board. Design notes, the power budget, the GPIO map, and the KiCad review commands are in the project README.

Never power the Pi from its own USB-C while this board is connected. J2 is the Pi supply.

Open `hardware/power-board/nomad-power-board.kicad_pro` in KiCad 10.0.x.
