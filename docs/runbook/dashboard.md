# Dashboard

Optional view after Stage 4. `dry_run` stays true. Tracks stay off the ground if you drive. The dashboard is a LAN or Tailscale tool. Do not port-forward port 8787 and do not expose it to the internet.

Reference: [Software](../software/index.md#dashboard), [quick reference](../quick-reference.md).

## Launch

```bash
source /opt/ros/lyrical/setup.bash
source ~/nomad/ros2_ws/install/setup.bash
ros2 launch nomad_bringup bringup.launch.py dry_run:=true use_lidar:=true use_slam:=false use_dashboard:=true
```

The launch log prints a generated token unless you passed `dashboard_token:=<token>`. Copy that token. Do not paste it into the build log.

On the Mac or the phone, same Wi-Fi or Tailscale:

```text
http://nomad.local:8787/
http://<pi-ip>:8787/
```

Paste the token. The page should show connection, DRY RUN, observer, Pi temperature, Wi-Fi RSSI, battery as not measured, a top-down scan, and the four diagnostic lamps.

## Drive and deadman

1. Tap **Take drive**. A second browser stays observer.
2. Hold the pad. In `dry_run`, `/nomad_motor_driver/duty` should move and the tracks should stay still.
3. Release the pad. Duty returns to zero.
4. Hold again, then hide the tab or close it. Duty returns to zero. The motor watchdog is still the 0.5 s backstop if the dashboard process dies.

## E-STOP

1. Hold the pad so duty is nonzero in dry run.
2. Tap **E-STOP**. Duty goes to zero immediately. Drive diagnostics show `estop_latched=true` and WARN `E-STOP latched`. Further pad holds do not move duty.
3. Tap **RELEASE**. Duty stays zero until you hold the pad again.

`ros2 service call /nomad_motor_driver/estop std_srvs/srv/SetBool "{data: true}"` is the same latch from a sourced shell.

## Stage 4 gate panel

With the lidar running, the Stage 4 panel passes when `/scan` has 450 bins, the rate is inside 8–12 Hz, and the four diagnostic names are OK.
