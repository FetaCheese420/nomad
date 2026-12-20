## Summary

<!-- What changed and why. Keep owner identity as FetaCheese420. -->

## Safety

- [ ] Phase 1 motor limits stay in force: 50% duty cap, 0.50 duty/s slew, 0.5 s `cmd_vel` watchdog, `dry_run: true` default
- [ ] Fail-closed paths still stop on `NaN` / `Inf` / `1e308` and on SIGTERM / write failure
- [ ] RP1 PWM still refuses the fan chip and unset channels
- [ ] No MDD3A test-button or full-duty path on a raw 3S pack

## Privacy

- [ ] No personal name, personal email, Wi-Fi SSID, password, LAN IP, or street address
- [ ] Commit author and committer emails are GitHub noreply addresses

## Verification

- [ ] `ruff check .` and `ruff format --check .`
- [ ] `mypy`
- [ ] `python3 scripts/check_params.py` and unit tests
- [ ] `python3 scripts/check_privacy.py`
- [ ] `python3 scripts/check_supply_chain.py`
- [ ] `zensical build --strict`
- [ ] Motor / SIL tests if actuation or bring-up changed
