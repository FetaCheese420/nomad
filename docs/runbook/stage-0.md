# Stage 0 — Bench prep and Ubuntu 26.04 SD flash

Image the Pi before the chassis is wired. The Anker 737 feeds the Pi. The 3S pack stays disconnected. Reference: [architecture](../architecture/index.md), [bring-up](../bringup/index.md).

### 0.1 Tools and meter { #step-0-tools .nomad-step data-stage="0" data-step="tools" }

On the bench: the ROB0128 kit tools, a Mac (or another laptop) with [Raspberry Pi Imager](https://www.raspberrypi.com/software/), the Samsung EVO Select 128 GB microSD card (A2, V30), a USB-C cable, and a multimeter that reads continuity and DC volts to 20 V. Step 0.3 installs Imager and names the image. Step 0.4 writes the card.

Prove the meter before it is trusted with a pack.

```text
Continuity range. Short the probes together, then separate them.
```

!!! success "Expected result"

    The meter beeps with the probes shorted and is silent with the probes apart. The volts range can display a known source such as a USB port near 5 V.

??? failure "If this fails…"

    - **Symptom.** The continuity range never beeps, or it beeps with the probes apart.
    - **Cause.** A dead battery, the wrong jack, or a blown fuse inside the meter.
    - **Fix.** Replace the meter battery and the internal fuse. Do not start Stage 2 with a meter that cannot show an open circuit.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.1 passed</label></p>

### 0.2 Bench safety { #step-0-safety .nomad-step data-stage="0" data-step="safety" }

Clear the bench of loose metal. The 3S pack connector is capped. The MDD3A is not in the circuit. The Pi is the only thing that will be powered in this stage, and only after the card is flashed.

!!! success "Expected result"

    The pack cannot be plugged in by mistake. There is no motor wire on the bench that can land on a battery lead.

??? failure "If this fails…"

    - **Symptom.** The pack leads are bare, or the MDD3A is already sitting on the pack connector.
    - **Cause.** Assembly started before the image exists.
    - **Fix.** Cap the pack. Unplug the MDD3A. Finish this stage with only the Pi, the card, and the Anker 737.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.2 passed</label></p>

### 0.3 Ubuntu 26.04 Server image { #step-0-image .nomad-step data-stage="0" data-step="image" }

The target is Ubuntu 26.04 LTS Server, arm64, codename Resolute. Desktop is not the image. The Pi has 4 GB and will run `ros-lyrical-ros-base`.

Install Imager from the official pages, then pick the server image. The owner flashes from a Mac, so that path is first.

- Download: [Raspberry Pi software](https://www.raspberrypi.com/software/)
- Imager, including install and OS customisation: [Raspberry Pi Imager](https://www.raspberrypi.com/documentation/computers/imager.html)
- Card, power, and first boot: [Getting started](https://www.raspberrypi.com/documentation/computers/getting-started.html)
- Ubuntu on the Pi: [ubuntu.com/download/raspberry-pi](https://ubuntu.com/download/raspberry-pi) and the [Raspberry Pi install chapter](https://ubuntu.com/hardware/docs/boards/how-to/ubuntu_supported/raspberry-pi/)

1. Install Imager 1.8.1 or newer. [Imager 1.8.0](https://github.com/raspberrypi/rpi-imager/releases) (18 October 2023) renamed Advanced options to OS customisation and added the device picker. 1.8.1 (19 October 2023) is the first public build of that picker with Raspberry Pi 5 in the device list. The clicks below are the [Imager 2 wizard](https://www.raspberrypi.com/news/a-new-raspberry-pi-imager/). The software page serves that current build. On a Mac, open Raspberry Pi Imager, then About Raspberry Pi Imager, and read the version. Refuse 1.7 or older.
    - **macOS.** Download the `.dmg` from the software page. Open it and drag Raspberry Pi Imager into Applications. Launch it from Applications.
    - **Windows.** Download the installer from the same page. Run it. Launch Imager from the Start menu.
    - **Linux.** Download the AppImage from the same page. In the directory that contains it, with `<version>` replaced by the version in the file name:

        ```bash
        chmod +x imager_<version>_amd64.AppImage
        sudo ./imager_<version>_amd64.AppImage
        ```

2. In the Device tab choose **Raspberry Pi 5**, then Next. In the OS tab open **Other general-purpose OS**, then **Ubuntu**, then **Ubuntu Server 26.04.1 (64-bit)**. That is the catalog row for this LTS as of the list published for Imager. Its description is "Server OS for RPi Zero 2W/3/4/400/5", and its `init_format` is `cloudinit`, which is what lets Imager preconfigure Ubuntu. There is no separate row named "Ubuntu Server 26.04 LTS (64-bit)". A later 26.04 point release in that same Ubuntu folder is the right server image if 26.04.1 has been replaced. Refuse Ubuntu Desktop (its `init_format` is `none`), Ubuntu Core, Ubuntu 26.10, and Raspberry Pi OS.

3. If that server row is missing, download the preinstalled image and check it before **Use custom**. The file that matches the catalog row is `ubuntu-26.04.1-preinstalled-server-arm64+raspi.img.xz`. The same directory also carries the original `ubuntu-26.04-preinstalled-server-arm64+raspi.img.xz`. Use 26.04.1 unless you deliberately want that original point. On the Mac:

    ```bash
    cd ~/Downloads
    curl -fsSL -O https://cdimage.ubuntu.com/ubuntu/releases/resolute/release/SHA256SUMS
    curl -fsSL -O https://cdimage.ubuntu.com/ubuntu/releases/resolute/release/ubuntu-26.04.1-preinstalled-server-arm64+raspi.img.xz
    grep 'ubuntu-26.04.1-preinstalled-server-arm64+raspi.img.xz$' SHA256SUMS | shasum -a 256 -c
    ```

    `shasum` prints `OK` only when the file bytes match [SHA256SUMS](https://cdimage.ubuntu.com/ubuntu/releases/resolute/release/SHA256SUMS). The release directory is [resolute/release](https://cdimage.ubuntu.com/ubuntu/releases/resolute/release/). In Imager's OS tab, at the bottom of the list, choose **Use custom** and select that `.img.xz`. Imager 2 does not open the Customisation tab for a file picked this way, because a local file declares no `init_format`. Finish the write in step 0.4, then put the hostname, user, and SSH key into `user-data` on `system-boot` before the first boot, using the [Ubuntu headless seed](https://ubuntu.com/hardware/docs/boards/how-to/special_hardware/headless-usage/). Step 0.5 still adds the second access point to `network-config`.

!!! success "Expected result"

    About shows Imager 1.8.1 or newer. The chosen image is Ubuntu Server 26.04.1 (64-bit), or a later 26.04 server point release in that Ubuntu folder. A custom file has printed `OK` from `shasum`.

??? failure "If this fails…"

    - **Symptom.** The OS list has Ubuntu 24.04 and no 26.04 server row.
    - **Cause.** The catalog cache is old, or Ubuntu's sublist did not load.
    - **Fix.** Quit Imager and open it again so it refetches the OS list. If the row is still absent, use the checksum path above. Refuse a 24.04 card. This stack is Lyrical on Resolute.
    - **Symptom.** `shasum` does not print `OK`.
    - **Cause.** The download is short, or the grep selected a different file name.
    - **Fix.** Delete the `.img.xz` and download it again. The grep must be the same file name you saved. Do not write a file that failed the check.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.3 passed</label></p>

### 0.4 Flash hostname, SSH key, and Wi-Fi { #step-0-flash .nomad-step data-stage="0" data-step="flash" }

Write the card only after OS customisation. On Ubuntu Server, Imager stores those settings in `user-data` and `network-config` on the boot partition. cloud-init applies them on first boot and does not apply them again. The [customisation section](https://www.raspberrypi.com/documentation/computers/imager.html#customise-your-operating-system) is the field list. Skip customisation only on the Use custom path in step 0.3, and then edit the seed by hand before boot.

1. Insert the Samsung EVO Select 128 GB card (A2, V30) in the Mac's reader. In the Storage tab select that card. Match it by the 128 GB size. Leave **Exclude system drives** selected. Next opens Customisation when the OS row supports it.
2. Fill the customisation subtabs. `nomad` is the login this runbook uses. It is not a person's name.

    | Subtab | Value |
    | --- | --- |
    | Hostname | `nomad` |
    | Localisation | Capital city Berlin. Time zone `Europe/Berlin`. Keyboard German (`de`) if Imager offers another layout. The city sets the Wi-Fi regulatory domain to DE. On Imager 1.8, a separate Wi-Fi country field is also DE. |
    | User | Username `nomad`. The password is for a local console only. Do not write it into this repo. |
    | Wi-Fi | Site A SSID and passphrase. Clear a network Imager prefilled from the Mac if it is not Site A. Site B is step 0.5. |
    | Remote access | Enable SSH. Choose public-key authentication. Password authentication stays off. Leave Raspberry Pi Connect off. |

3. On the Mac, print an existing ed25519 public key, or create one. Paste the single line that starts with `ssh-ed25519` into the key field. Imager may prefill a key. Confirm it is that line.

    ```bash
    test -f ~/.ssh/id_ed25519.pub && cat ~/.ssh/id_ed25519.pub
    ```

    If that prints nothing:

    ```bash
    ssh-keygen -t ed25519 -C "nomad-bench" -f ~/.ssh/id_ed25519
    cat ~/.ssh/id_ed25519.pub
    ```

4. Next, then Write. Confirm **I understand, erase and write**. Let verification finish. The Done tab is the pass. Skip verification is not a pass.
5. Leave the boot partition mounted. If Imager ejected the card, unplug the reader and plug it in again. On the Mac the volume is `system-boot`, at `/Volumes/system-boot`. Finder shows the same name. That volume holds `user-data`, `network-config`, and `meta-data`. Step 0.5 edits `network-config` on this volume before the first boot. Eject only after that edit.

!!! success "Expected result"

    Imager's Done tab is up after verification. Hostname `nomad`, user `nomad`, SSH public-key login, Berlin, `Europe/Berlin`, regulatory domain DE, and the Site A Wi-Fi were set before the write. `/Volumes/system-boot/network-config` is on the card for step 0.5.

??? failure "If this fails…"

    - **Symptom.** Imager does not list the card, or the write fails at verify.
    - **Cause.** A failing card, a bad reader, the Mac sleeping mid-write, or another disk selected.
    - **Fix.** Try another reader, then another card. Keep Exclude system drives on. Write again. Do not boot a card that failed verification.
    - **Symptom.** Customisation was skipped on a catalog image.
    - **Cause.** Next was pressed past an empty Customisation tab.
    - **Fix.** Erase and write again with the table filled in. A serial console is the recovery path, and this stage does not assume one is fitted.
    - **Symptom.** Use custom wrote the image and `system-boot` still has the stock `ubuntu` user.
    - **Cause.** Imager 2 does not customise a local file.
    - **Fix.** Edit `user-data` and `network-config` on `system-boot` before boot, as step 0.3 says. Do not boot the stock user.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.4 passed</label></p>

### 0.5 Second Wi-Fi network { #step-0-sites .nomad-step data-stage="0" data-step="sites" }

The rover moves between Site A and Site B. Imager writes one access point. Add the second one as well. The Pi uses DHCP on `wlan0`. Reach it as `nomad.local`. Do not write an address into the netplan file or into this repo.

Preferred path, before the first boot. Leave the card in the reader after step 0.4. Open `network-config` on the boot partition, the first FAT partition. Ubuntu labels that volume `system-boot`. After boot the Pi mounts it at `/boot/firmware`. Current Raspberry Pi Imager and the Ubuntu 26.04 (Resolute) seed use a top-level `network:` key. Add the second SSID under `wifis.wlan0.access-points`. Set `dhcp4: true` and `regulatory-domain: DE` on `wlan0`. Keep `eth0` and `optional: true`. Use spaces. Cloud-init applies this file on first boot and does not apply it again later. It writes `/etc/netplan/50-cloud-init.yaml`.

```yaml
network:
  version: 2
  ethernets:
    eth0:
      dhcp4: true
      optional: true
  wifis:
    wlan0:
      dhcp4: true
      optional: true
      regulatory-domain: DE
      access-points:
        "site-a":
          password: "site-a-passphrase"
        "site-b":
          password: "site-b-passphrase"
```

`site-a` stands in for the SSID from step 0.4. `site-b` stands in for the other site. Replace both placeholders. If the Site A `password` is already a long hex string, leave it. Imager stores a PSK that way.

Alternative path, after the first boot. Use this when the card has already booted. A later edit of `network-config` is ignored. Stop cloud-init from rewriting netplan, then add the second SSID to the netplan file it wrote. Ubuntu Server 26.04 leaves the renderer unset, so systemd-networkd stays in charge and starts `netplan-wpa-wlan0.service` for `wlan0`.

```bash
echo 'network: {config: disabled}' | sudo tee /etc/cloud/cloud.cfg.d/99-disable-network-config.cfg
```

Open `/etc/netplan/50-cloud-init.yaml` (`ls /etc/netplan` if the name differs). Add `site-b` under `wifis.wlan0.access-points`, with `dhcp4: true` and `regulatory-domain: DE`, in the same shape as the YAML above. Keep a single `wlan0` block. Then lock both files and try the config:

```bash
sudo chmod 600 /etc/cloud/cloud.cfg.d/99-disable-network-config.cfg /etc/netplan/50-cloud-init.yaml
sudo netplan try
```

`chmod 600` is the mode netplan's security note asks for on a YAML file that holds a Wi-Fi passphrase. On Ubuntu 26.04 a world-readable file still applies, and netplan prints `Permissions for /etc/netplan/50-cloud-init.yaml are too open`. `netplan try` applies `/etc/netplan` and waits 120 seconds, the timeout on the Resolute man page. Press Enter to keep the new file. If the SSH session drops, you cannot confirm, and the previous configuration returns when the timer ends. Read `iw dev wlan0 link` again before you reboot. A reboot uses whatever is still on disk.

`nomad.local` is mDNS. Ubuntu Server 26.04 does not install `avahi-daemon`. `scripts/setup-pi5.sh` installs it when Stage 3 runs. Until that script has run, install it from the shell you already have:

```bash
sudo apt-get update
sudo apt-get install -y avahi-daemon
systemctl is-active avahi-daemon
```

`active` means the Pi is advertising `nomad.local`. The next login uses that name.

ROS 2 needs no change in this repo. The laptop and the Pi share `ROS_DOMAIN_ID` and sit on the same subnet. Unset on both sides is domain 0. Lyrical's default middleware is Fast DDS, and discovery is multicast on that LAN. Tailscale on the Pi is an optional SSH path for when you are at neither site. Multicast does not cross it. Topic discovery over Tailscale needs extra DDS peer configuration, which this step does not add.

Run the pass commands after step 0.7, once per site. `iw` runs on the Pi. `ssh` and `ros2 topic list` run on the laptop. Source the laptop's ROS 2 environment before `ros2 topic list`. A signal stronger than -70 dBm means the number on the `signal:` line is greater than -70.

```bash
# Site A. On the Pi, then from the laptop. Expect SSID site-a.
iw dev wlan0 link
ssh nomad@nomad.local
ros2 topic list
```

```bash
# Site B. On the Pi, then from the laptop. Expect SSID site-b.
iw dev wlan0 link
ssh nomad@nomad.local
ros2 topic list
```

!!! success "Expected result"

    At Site A, `iw dev wlan0 link` shows SSID `site-a` and a signal stronger than -70 dBm, and `ssh nomad@nomad.local` logs in. At Site B the same checks show `site-b` and log in. Tick this step when both sites have passed those two checks. After Stage 3 has a node running, `ros2 topic list` on the laptop shows the Pi's topics while both machines are on that site's LAN. Stage 1 does not wait on that command.

??? failure "If this fails…"

    - **Symptom.** `iw dev wlan0 link` reports `Not connected`, or the SSID is not the one for this site.
    - **Cause.** A typo in the SSID or passphrase, `regulatory-domain` missing so a 5 GHz channel stays disabled, or the access point is 5 GHz only while the radio is still in the world domain.
    - **Fix.** Set `regulatory-domain: DE` on `wlan0`. `iw reg get` shows `country DE`. Read `journalctl -u netplan-wpa-wlan0` and `journalctl -u systemd-networkd`. On this image netplan starts wpa_supplicant as `netplan-wpa-wlan0.service`. `journalctl -u wpa_supplicant` is empty unless a separate `wpa_supplicant.service` was enabled. If `iw` itself is missing, `sudo apt-get install -y iw`.
    - **Symptom.** `ssh: Could not resolve hostname nomad.local`.
    - **Cause.** `avahi-daemon` is not active, or the laptop has no mDNS client.
    - **Fix.** `systemctl is-active avahi-daemon` prints `active`. Install it with the commands above if it does not. `scripts/setup-pi5.sh` installs the same package at Stage 3. Until the name resolves, read the lease on the router's DHCP client list and `ssh nomad@ADDRESS` once. Leave that address out of netplan.
    - **Symptom.** SSH works, and `ros2 topic list` on the laptop does not show the Pi's topics.
    - **Cause.** The access point isolates clients, the Pi is on a guest network, `ROS_DOMAIN_ID` differs between the two shells, or a firewall drops multicast. A Tailscale session is not the LAN.
    - **Fix.** Use the same LAN subnet for the laptop and the Pi. `echo "$ROS_DOMAIN_ID"` on both. An empty value is domain 0. Change it only when both sides change together. Guest Wi-Fi and client isolation are access-point settings. DDS multicast stays on the LAN. It does not cross Tailscale without extra peer configuration, and this step does not add any.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.5 passed</label></p>

### 0.6 First boot { #step-0-boot .nomad-step data-stage="0" data-step="boot" }

The card is finished, including step 0.5. Power is still disconnected. The [getting started](https://www.raspberrypi.com/documentation/computers/getting-started.html) hardware order is card, then power. This boot is headless. No monitor is required.

1. Turn the Pi 5 over. The microSD slot is on the underside. Slide the card in with the label facing away from the board, so the contacts face the board (up, toward the PCB). On Pi 3 and later, including the Pi 5, the card slides in and stops. It does not click. Pull it straight out to remove it.
2. Leave the Armor Fan Case and its fan off. Stage 1 fits them. The slot and the USB-C power port stay reachable for this boot.
3. Plug the Anker 737 into the USB-C port marked for power. The Pi 5 asks for 5 V at 5 A over USB Power Delivery. A 5 V at 3 A source still boots the board. The firmware then limits the USB ports to 600 mA together, and Raspberry Pi documents an operating-system warning that peripheral current is restricted to 600 mA. This stage plugs nothing into a USB-A port, so that cap is acceptable. Do not set `usb_max_current_enable=1` to hide it. Ubuntu Server has no desktop dialog for the warning. After SSH works, `vcgencmd get_config usb_max_current_enable` prints `0` while the cap is in force and `1` when a 5 V at 5 A profile was negotiated. The 3S pack stays disconnected. Do not feed the Pi from MDD3A `5VO`.
4. The Pi powers on when the cable is connected, unless the EEPROM was changed to wait for the power button. The status LED is the bi-colour LED beside that button. It lights red when power is applied, turns green as the firmware starts, and stays green while the system runs. It blinks off during microSD activity. After a shutdown it returns to red. cloud-init is still working for about 2 to 5 minutes after the LED goes green. Do not pull power because the first SSH attempt failed at 30 seconds. Step 0.7 is the login.

!!! success "Expected result"

    The card is seated contacts toward the board. The case is still off. The bank is the only supply. The status LED has gone green and stayed green, with activity blinks, for the cloud-init wait.

??? failure "If this fails…"

    - **Symptom.** The LED stays off and the bank is negotiating a low-power USB-C profile.
    - **Cause.** The 737 did not offer a 5 V profile the Pi will boot from.
    - **Fix.** Try the bank's USB-C port that advertises 5 V. Record the result. A missing boot is not a pass.
    - **Symptom.** Five minutes after power-on, `ping nomad.local` from step 0.7 fails and the router's DHCP client list has no `nomad`.
    - **Cause.** The Site A SSID or passphrase is wrong, the regulatory domain is not DE so a 5 GHz channel is disabled, or the access point is 5 GHz only while the radio is still in the world domain.
    - **Fix.** Power off. Check `network-config` on `system-boot` (step 0.5). Re-flash from step 0.4 if that file is wrong. If Wi-Fi still fails, plug Ethernet from the Pi to the same router. `eth0` stays on DHCP in the seed. Find the lease in the router's DHCP client list and continue at step 0.7 with `ssh nomad@ADDRESS` once.
    - **Symptom.** The LED repeats a pattern of long flashes, then short flashes, with a pause of about two seconds.
    - **Cause.** The bootloader is reporting a fault, not a slow first boot.
    - **Fix.** Count the long flashes and the short flashes. Compare them with the [LED warning flash codes](https://www.raspberrypi.com/documentation/computers/configuration.html#led-warning-flash-codes). A green LED that merely blinks off during card activity is normal and is not one of those codes.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.6 passed</label></p>

### 0.7 SSH and hostname { #step-0-ssh .nomad-step data-stage="0" data-step="ssh" }

From the Mac, on Site A's Wi-Fi. Wait out the 2 to 5 minutes in step 0.6 before treating a miss as a failure.

```bash
ping -c 3 nomad.local
ssh nomad@nomad.local
hostname
lsb_release -cs
cloud-init status --long
```

`cloud-init status --long` prints `status: done` when the seed has been applied. If it prints `status: error`, read the log and do not treat the login as a finished boot:

```bash
sudo tail -n 80 /var/log/cloud-init-output.log
```

!!! success "Expected result"

    `hostname` prints `nomad`. `lsb_release -cs` prints `resolute`. The login user is `nomad`. `cloud-init status --long` prints `status: done`. The SSH session accepted the public key and did not ask for a password.

??? failure "If this fails…"

    - **Symptom.** `ping: cannot resolve nomad.local`.
    - **Cause.** mDNS is blocked, `avahi-daemon` is not installed yet, or the Pi never joined Wi-Fi.
    - **Fix.** Find `nomad` on the router's DHCP client list and `ssh nomad@ADDRESS` once. Install `avahi-daemon` as in step 0.5 so the next login uses `nomad.local`. If no lease exists, go back to the five-minute branch in step 0.6. Do not guess at a serial console you have not fitted.
    - **Symptom.** SSH warns that the host key has changed, or `REMOTE HOST IDENTIFICATION HAS CHANGED`.
    - **Cause.** `known_hosts` still has the previous card.
    - **Fix.** `ssh-keygen -R nomad.local`, then connect again. Confirm you meant to replace the card.
    - **Symptom.** SSH asks for a password.
    - **Cause.** The public key was not written into customisation, or password authentication was left on.
    - **Fix.** Re-flash with the contents of `id_ed25519.pub` and public-key authentication selected. Do not enable password login to get past this step.
    - **Symptom.** `cloud-init status --long` prints `status: error` or still prints `status: running`.
    - **Cause.** The seed failed, or the first boot is not finished.
    - **Fix.** If it is still running, wait and run the status command again. If it is an error, read `/var/log/cloud-init-output.log` before changing the card.
    - **Symptom.** The codename is `noble` or anything other than `resolute`.
    - **Cause.** The card is Ubuntu 24.04 or another release.
    - **Fix.** Stop. Stage 3's script refuses any codename but `resolute`. Flash 26.04 again.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.7 passed</label></p>

### 0.8 Stage gate { #step-0-gate .nomad-step .nomad-step--gate data-stage="0" data-step="gate" }

Tick this only when 0.1 through 0.7 are passed. The next stage is mechanical. Power the Pi down before you fit the case if the fan and header are easier to reach that way. The 3S pack stays disconnected.

!!! success "Expected result"

    You can open a new terminal and `ssh nomad@nomad.local` without a password prompt. `lsb_release -cs` is `resolute`. No motor rail exists yet.

??? failure "If this fails…"

    - **Symptom.** SSH works only after you repair `user-data` on the card in another machine.
    - **Cause.** Customisation did not stick.
    - **Fix.** Treat that as a failed flash. Repeat 0.4. The `network-config` edit in step 0.5 is the second access point, not a substitute for customisation. Do not open Stage 1 on a Pi you cannot reach headless.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Stage 0 gate passed</label></p>
