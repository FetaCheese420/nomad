# Dashboard

Optional view after Stage 4. `dry_run` stays true. Tracks stay off the ground if you drive. The dashboard is a LAN or Tailscale tool. Do not port-forward port 8787 and do not expose it to the internet.

Reference: [Software](../software/index.md#dashboard), [security](../security.md), [quick reference](../quick-reference.md).

Prefer Tailscale. WireGuard already encrypts that path. Plain `http://nomad.local:8787/` is allowed on the bench; anyone who can sniff that Wi-Fi can see the pairing exchange. Details: [Dashboard security](../security.md#transport).

## Launch

```bash
source /opt/ros/lyrical/setup.bash
source ~/nomad/ros2_ws/install/setup.bash
ros2 launch nomad_bringup bringup.launch.py dry_run:=true use_lidar:=true use_slam:=false use_dashboard:=true
```

The launch log does not print a token. Pair each browser once.

On the Mac or the phone, same Wi-Fi or Tailscale:

```text
http://nomad.local:8787/
http://<pi-ip>:8787/
http://<tailnet-host>:8787/
```

If you open the Tailscale name, start the dashboard with `dashboard_origins:=http://<tailnet-host>:8787`.

## Pair the Mac

1. On the Pi, in a sourced shell as the same user that launched the dashboard:

```bash
ros2 run nomad_dashboard pair
```

2. The CLI prints a pairing code such as `A1B2-C3D4`, valid for 120 seconds, single use. If `python3-qrcode` is installed (`sudo apt install python3-qrcode`), it also prints a terminal QR of that code only, not a URL. Do not paste the code into the build log.
3. On the Mac, open `http://nomad.local:8787/`. Enter device name `Mac` and the pairing code. Tap **Pair this device**.
4. The page should show connection, DRY RUN, observer, Pi temperature, Wi-Fi RSSI, battery as not measured, a top-down scan, and the diagnostic lamps.

## Pair the phone

1. Run `ros2 run nomad_dashboard pair` again on the Pi. Each code pairs one browser.
2. On the phone, open `http://nomad.local:8787/` or `http://<pi-ip>:8787/`.
3. Enter device name `phone` and the new code. After pairing, a reload reconnects without a new code until you revoke the device or tap **Forget this browser**. **Forget this browser** only clears the credential stored in that browser. Use `devices revoke` to drop the Pi record.

## List and revoke

```bash
ros2 run nomad_dashboard devices list
ros2 run nomad_dashboard devices revoke <device-id>
```

`list` prints id, name, created, and last-seen. After revoke, that browser's next reconnect fails authentication and the pairing form returns. A socket that is already open, including a passive observer that sends no frames, drops on the next 2 s revocation poll. The page clears the stored credential and returns to the pairing gate.

## Confirm lockout

Run this on the Pi. It uses loopback, so a lockout does not block the Mac or the phone. `python3-aiohttp` is already on the Pi because the dashboard depends on it.

```bash
python3 - <<'PY'
import asyncio, json
from aiohttp import ClientSession

async def main():
    url = "http://127.0.0.1:8787/ws"
    origin = "http://127.0.0.1:8787"
    async with ClientSession() as session:
        for i in range(6):
            try:
                ws = await session.ws_connect(url, headers={"Origin": origin})
            except Exception as exc:
                print(i, "handshake", type(exc).__name__, exc)
                continue
            await ws.send_str(json.dumps({"type": "auth", "credential": "nope"}))
            msg = await ws.receive()
            print(i, msg.data)
            await ws.close()

asyncio.run(main())
PY
```

The sixth attempt should fail with `locked out`. Wait 300 seconds before another loopback check. The Mac and phone stay usable. `~/.config/nomad/dashboard/audit.log` should show `auth_fail` and `lockout`. The dashboard `/diagnostics` entry `nomad_dashboard: security` is WARN while that lockout is active and returns to OK after the 300 s window. Lifetime `lockout` counts stay on the diagnostic as informational key-values.

## Confirm the Origin check

A browser always sends Origin, so this check is for a script. Run it on the Pi:

```bash
python3 - <<'PY'
import asyncio
from aiohttp import ClientSession

async def main():
    url = "http://127.0.0.1:8787/ws"
    async with ClientSession() as session:
        try:
            await session.ws_connect(url, headers={"Origin": "http://evil.example:8787"})
            print("unexpected success")
        except Exception as exc:
            print(type(exc).__name__, exc)

asyncio.run(main())
PY
```

The handshake should fail. The audit log should show `origin_denied`. Opening `http://nomad.local:8787/` in a normal browser still works after pairing.

## Drive and deadman

1. Tap **Take drive**. A second browser stays observer.
2. Hold the pad. In `dry_run`, `/nomad_motor_driver/duty` should move and the tracks should stay still.
3. Release the pad. Duty returns to zero.
4. Hold again, then hide the tab or close it. Duty returns to zero. The motor watchdog is still the 0.5 s backstop if the dashboard process dies.

## E-STOP

1. Hold the pad so duty is nonzero in dry run.
2. Tap **E-STOP**. Any paired browser may engage it. Duty goes to zero immediately. Drive diagnostics show `estop_latched=true` and WARN `E-STOP latched`. The pad is disabled while the latch is set. Further pad holds do not move duty, and the Pi rejects a `hold` with `estop latched`.
3. Tap **RELEASE** on the driver browser. Release also clears any held command. Duty stays zero until you hold the pad again. An observer sees RELEASE disabled and the note **Only the driver can release**. The Pi rejects an observer RELEASE with `only the active driver may release E-STOP`.

If the driver disconnects while E-STOP is latched, the latch stays engaged. The seat is free, and RELEASE stays unavailable until a new driver taps **Take drive**. Disconnect does not release the motor latch. Releasing the drive seat without closing the tab has the same effect: the latch stays set, and a driver must take the seat before RELEASE works. A reconnecting browser starts as an observer.

`ros2 service call /nomad_motor_driver/estop std_srvs/srv/SetBool "{data: true}"` is the same latch from a sourced shell on the Pi. That shell path is outside the dashboard driver lock.

When `nomad_motor_driver` is launched live (`dry_run:=false`), it starts with E-STOP **latched** so ambient or leftover `/cmd_vel` traffic cannot spin the tracks at startup. The dashboard picks up `estop_latched=true` from `/diagnostics`; take drive and tap **RELEASE** once before driving. (`dry_run:=true` still starts unlatched.)

## Stage 4 gate panel

With the lidar running, the Stage 4 panel passes when `/scan` has 450 bins, the rate is inside 8–12 Hz, and the four diagnostic names are OK.
