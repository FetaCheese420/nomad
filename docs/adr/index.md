# Architecture decisions

Settled Phase 1 choices. Each record states the context, the decision, and the consequence. Open items stay on [Architecture](../architecture/index.md).

| ID | Decision |
| --- | --- |
| [ADR-001](001-motor-rail.md) | 3S LiPo with a hard 50% PWM cap, not a 6 V buck, for Phase 1 |
| [ADR-002](002-rp1-hardware-pwm.md) | RP1 4-channel 20 kHz sysfs PWM on GPIOs 12/13/18/19 |
| [ADR-003](003-native-ld19-driver.md) | Native C++17 `nomad_ld19_driver` with a fixed 450-bin scan |
| [ADR-004](004-scan-matching-slam.md) | Scan-matching SLAM without wheel encoders |
