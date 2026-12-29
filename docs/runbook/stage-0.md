# Stage 0 — Bench prep and Ubuntu 26.04 SD flash

Image the Pi before the chassis is wired. The Anker 737 feeds the Pi. The 3S pack stays disconnected. Reference: [architecture](../architecture/index.md), [bring-up](../bringup/index.md), [quick reference](../quick-reference.md).

<div class="nomad-contract">
  <section>
    <h2>Enter when</h2>
    <p>The Pi, card, Anker 737, meter, and workstation are on the bench. The 3S pack is capped. The MDD3A is not in the circuit.</p>
  </section>
  <section>
    <h2>Leave when</h2>
    <p><code>ssh nomad@nomad.local</code> works on Site A, both SSIDs are in <code>/run/netplan/wpa-wlan0.conf</code>, the codename is <code>resolute</code>, <code>throttled=0x0</code>, Wi-Fi power save is off, and the bootloader is up to date.</p>
  </section>
</div>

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

    `shasum` prints `OK` only when the file bytes match [SHA256SUMS](https://cdimage.ubuntu.com/ubuntu/releases/resolute/release/SHA256SUMS). The release directory is [resolute/release](https://cdimage.ubuntu.com/ubuntu/releases/resolute/release/). In Imager's OS tab, at the bottom of the list, choose **Use custom** and select that `.img.xz`. Imager 2 does not open the Customisation tab for a file picked this way, because a local file declares no `init_format`. Finish the write in step 0.4, then put the hostname, user, and SSH key into `user-data` on `system-boot` before the first boot, using the [Ubuntu headless seed](https://ubuntu.com/hardware/docs/boards/how-to/special_hardware/headless-usage/). Step 0.7 adds the second access point over SSH after boot. Editing `network-config` before boot is the optional path in that step, not the one to use when the workstation cannot mount the card.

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
    | Wi-Fi | Site A SSID and passphrase. Clear a network Imager prefilled from the Mac if it is not Site A. Site B is added over SSH in step 0.7. |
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
5. Eject the card when Done is up. Step 0.7 adds Site B over SSH after boot and does not need the boot partition mounted. The optional pre-boot edit noted in step 0.7 is the only reason to mount `system-boot` again, and only on a machine that mounts it without offering to format it. On the Mac the volume is `system-boot`, at `/Volumes/system-boot`. If Windows says the card must be formatted before it can be used, choose Cancel. Formatting erases the image.

!!! success "Expected result"

    Imager's Done tab is up after verification. Hostname `nomad`, user `nomad`, SSH public-key login, Berlin, `Europe/Berlin`, regulatory domain DE, and the Site A Wi-Fi were set before the write. The card is ejected. Site B is not on the card yet (unless you used the optional pre-boot `network-config` seed).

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
    - **Symptom.** Windows says the card must be formatted before use.
    - **Cause.** Windows often does not mount this boot FAT volume, and the format prompt would erase the image.
    - **Fix.** Cancel. Do not format. Eject the card. Add Site B with the main SSH path in step 0.7 after first boot.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.4 passed</label></p>

### 0.5 First boot { #step-0-boot .nomad-step data-stage="0" data-step="boot" }

The card is finished. Site B is not needed yet; step 0.7 adds it over SSH after login. Power is still disconnected. The [getting started](https://www.raspberrypi.com/documentation/computers/getting-started.html) hardware order is card, then power. This boot is headless. No monitor is required.

1. Turn the Pi 5 over. The microSD slot is on the underside. Slide the card in with the label facing away from the board, so the contacts face the board (up, toward the PCB). On Pi 3 and later, including the Pi 5, the card slides in and stops. It does not click. Pull it straight out to remove it.
2. Leave the Armor Fan Case and its fan off. Stage 1 fits them. The slot and the USB-C power port stay reachable for this boot.
3. Plug the Anker 737 into the USB-C port marked for power. The Pi 5 asks for 5 V at 5 A over USB Power Delivery. The 737's USB-C output is 5 V at 3 A maximum. The board still boots. The firmware then limits the USB ports to 600 mA together. The login banner is `This power supply is not capable of supplying 5A; power to peripherals will be restricted`. That banner is expected on this supply. Ubuntu Server has no desktop dialog for it. The 600 mA cap is enough for the LD19, which draws about 180 mA through its USB-UART. Do not set `usb_max_current_enable=1` on the 737. Set that only later, with the 5 V 5 A buck, and then together with `PSU_MAX_CURRENT=5000` in the EEPROM config. After SSH works, `vcgencmd get_config usb_max_current_enable` prints `0` while the cap is in force and `1` when a 5 V at 5 A profile was negotiated. The binary comes from `raspi-utils-core` (step 0.11). The 3S pack stays disconnected. Do not feed the Pi from MDD3A `5VO`. This stage still plugs nothing into a USB-A port.
4. The Pi powers on when the cable is connected, unless the EEPROM was changed to wait for the power button. The status LED is the bi-colour LED beside that button. It lights red when power is applied, turns green as the firmware starts, and stays green while the system runs. It blinks off during microSD activity. After a shutdown it returns to red. cloud-init is still working for about 2 to 5 minutes after the LED goes green. Do not pull power because the first SSH attempt failed at 30 seconds. Step 0.6 is the login.
5. If the Pi is still absent from the router's device list after that wait, power-cycle once before you re-flash. Unplug the USB-C cable, wait ten seconds, and plug it back. On the first board, Wi-Fi came up only on the second boot.

!!! success "Expected result"

    The card is seated contacts toward the board. The case is still off. The bank is the only supply. The status LED has gone green and stayed green, with activity blinks, for the cloud-init wait. A second boot was used only if the first boot never joined the LAN.

??? failure "If this fails…"

    - **Symptom.** The LED stays off and the bank is negotiating a low-power USB-C profile.
    - **Cause.** The 737 did not offer a 5 V profile the Pi will boot from.
    - **Fix.** Try the bank's USB-C port that advertises 5 V. Record the result. A missing boot is not a pass.
    - **Symptom.** Five minutes after power-on, and again after one power-cycle, the router device list has no `nomad` and step 0.6's ARP sweep shows no Raspberry Pi prefix.
    - **Cause.** On the first board the radio stayed down until the second boot. If a second boot still shows nothing: the AP is WPA3-only or requires PMF, the SSID is 6 GHz only (the Pi 5 radio is 2.4 GHz and 5 GHz), the passphrase is wrong, the Wi-Fi country is not DE, or netplan omitted `key-management: "psk"`. On Ubuntu 26.04, a password-only access point can make netplan/`brcmfmac` default to WPA3-SAE with `ieee80211w=1`. On a WPA2-PSK AP that becomes a 1 s EAPOL loop and DHCP drops.
    - **Fix.** Offer WPA2-PSK, or mixed WPA2/WPA3, on 2.4 GHz or 5 GHz, with country DE. Put `auth: { key-management: "psk", password: ... }` on every documented access point (step 0.7). Power off and check `network-config` on `system-boot` only if you can mount that volume without formatting it (step 0.7, optional pre-boot path). Re-flash from step 0.4 if that file is wrong. If Wi-Fi still fails, plug Ethernet from the Pi to the same router. `eth0` stays on DHCP in the seed. Find the lease and continue at step 0.6 with `ssh nomad@<pi-ip>`.
    - **Symptom.** The LED repeats a pattern of long flashes, then short flashes, with a pause of about two seconds.
    - **Cause.** The bootloader is reporting a fault, not a slow first boot.
    - **Fix.** Count the long flashes and the short flashes. Compare them with the [LED warning flash codes](https://www.raspberrypi.com/documentation/computers/configuration.html#led-warning-flash-codes). A green LED that merely blinks off during card activity is normal and is not one of those codes.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.5 passed</label></p>

### 0.6 SSH and hostname { #step-0-ssh .nomad-step data-stage="0" data-step="ssh" }

From the workstation, on Site A's Wi-Fi. Wait out the 2 to 5 minutes in step 0.5 before treating a miss as a failure. `nomad.local` does not resolve on this boot. Ubuntu Server 26.04.1 does not ship `avahi-daemon`. Step 0.8 installs it. Find `<pi-ip>` first, then log in with the key.

1. On the router, open the device list and find hostname `nomad`. On a Fritz!Box that list is Heimnetz > Netzwerk.
2. Or sweep the site subnet from Windows PowerShell. `ping -n 3` is the Windows count. `ping -c 3` is macOS and Linux, and it fails here for the same reason: the name is not advertised yet. Replace `x` with the site's third octet. The `findstr` filter is Raspberry Pi MAC prefixes. The first Pi 5 answered from `98-fe-54`.

    ```powershell
    ping -n 3 nomad.local
    1..254 | % { ping -n 1 -w 100 "192.168.x.$_" > $null }
    arp -a | findstr /i "2c-cf-67 d8-3a-dd 88-a2-9e 98-fe-54"
    ```

    ```bash
    ping -c 3 nomad.local
    ```

3. Log in. The banner `This power supply is not capable of supplying 5A; power to peripherals will be restricted` is the 600 mA USB cap from step 0.5. It is expected on the Anker 737. It is not a failed boot.

    ```bash
    ssh nomad@<pi-ip>
    hostname
    lsb_release -cs
    cloud-init status --long
    ```

`cloud-init status --long` prints `status: done` when the seed has been applied. If it prints `status: error`, read the log and do not treat the login as a finished boot:

```bash
sudo tail -n 80 /var/log/cloud-init-output.log
```

Do not start `apt` in this step. Add Site B in step 0.7 from this shell, then run the first upgrade in step 0.8.

!!! success "Expected result"

    `ssh nomad@<pi-ip>` logs in as `nomad` with the public key and does not ask for a password. `hostname` prints `nomad`. `lsb_release -cs` prints `resolute`. `cloud-init status --long` prints `status: done`. `nomad.local` is not required yet. The 5 A banner may be the first lines of the login.

??? failure "If this fails…"

    - **Symptom.** `ping` says it cannot resolve `nomad.local`, on Windows (`ping -n`) or on macOS and Linux (`ping -c`).
    - **Cause.** `avahi-daemon` is not installed. That is the image default, not a failed flash.
    - **Fix.** Find `<pi-ip>` with the router list or the PowerShell sweep above, then `ssh nomad@<pi-ip>`. Step 0.8 makes `ssh nomad@nomad.local` work. If the sweep shows no Raspberry Pi prefix, use the five-minute branch in step 0.5, including one power-cycle. Do not guess at a serial console you have not fitted.
    - **Symptom.** SSH warns that the host key has changed, or `REMOTE HOST IDENTIFICATION HAS CHANGED`.
    - **Cause.** `known_hosts` still has the previous card.
    - **Fix.** `ssh-keygen -R <pi-ip>`, then connect again. Confirm you meant to replace the card.
    - **Symptom.** SSH asks for a password.
    - **Cause.** The public key was not written into customisation, or password authentication was left on.
    - **Fix.** Re-flash with the contents of `id_ed25519.pub` and public-key authentication selected. Do not enable password login to get past this step. Step 0.10 checks the running daemon.
    - **Symptom.** `cloud-init status --long` prints `status: error` or still prints `status: running`.
    - **Cause.** The seed failed, or the first boot is not finished.
    - **Fix.** If it is still running, wait and run the status command again. If it is an error, read `/var/log/cloud-init-output.log` before changing the card. Do not start step 0.7 or 0.8 while the status is `running`.
    - **Symptom.** The codename is `noble` or anything other than `resolute`.
    - **Cause.** The card is Ubuntu 24.04 or another release.
    - **Fix.** Stop. Stage 3's script refuses any codename but `resolute`. Flash 26.04 again.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.6 passed</label></p>

### 0.7 Second Wi-Fi network { #step-0-sites .nomad-step data-stage="0" data-step="sites" }

The rover moves between Site A and Site B. Imager wrote `SSID_A`. From the `ssh nomad@<pi-ip>` session opened in step 0.6 (after `cloud-init status --long` reported `done`), add `SSID_B` before starting the upgrade in step 0.8. The Pi uses DHCP on `wlan0`. Do not write an address into a netplan file or into this repo.

Ubuntu Server 26.04 leaves the renderer unset, so systemd-networkd stays in charge and starts `netplan-wpa-wlan0.service` for `wlan0`. cloud-init has already copied the boot seed to `/etc/netplan/50-cloud-init.yaml` and will not apply `network-config` again on a normal boot. A later `cloud-init clean` can still rewrite that file from the seed, which has only `SSID_A`. Stop that, then add Site B in its own file so the two access points merge.

```bash
echo 'network: {config: disabled}' | sudo tee /etc/cloud/cloud.cfg.d/99-disable-network-config.cfg
sudo tee /etc/netplan/60-site-b.yaml >/dev/null <<'EOF'
network:
  version: 2
  wifis:
    wlan0:
      dhcp4: true
      optional: true
      access-points:
        "SSID_B":
          auth:
            key-management: "psk"
            password: "SSID_B-passphrase"
EOF
sudo chmod 600 /etc/netplan/50-cloud-init.yaml /etc/netplan/60-site-b.yaml
sudo netplan generate
sudo netplan try
```

Replace `SSID_B` and `SSID_B-passphrase`. `50-cloud-init.yaml` already holds `SSID_A`, `dhcp4: true`, `optional: true`, and `regulatory-domain: DE`. If Imager wrote only `password` under `SSID_A`, add the same `auth` block there before `netplan generate`:

```yaml
        "SSID_A":
          auth:
            key-management: "psk"
            password: "SSID_A-passphrase"
```

Netplan merges the two `wlan0` mappings, so the second file only adds an access point. Both files are root-owned and mode 600 because the passphrases are plaintext. `sudo netplan generate` prints nothing. `sudo netplan try` applies `/etc/netplan` and waits 120 seconds. The SSH session may freeze while `wlan0` reconnects. If it comes back, press Enter to keep the new file. If it does not, the timer restores the previous `/etc/netplan` and `60-site-b.yaml` is gone. Reconnect with `ssh nomad@<pi-ip>` and check:

```bash
ls -l /etc/netplan/
sudo grep -E 'ssid=|key_mgmt=' /run/netplan/wpa-wlan0.conf
```

`ls` shows `60-site-b.yaml` only after Enter kept the try. The grep lists both `SSID_A` and `SSID_B`, and each network has `key_mgmt=WPA-PSK`.

A 64-hex PSK is optional. `wpasupplicant` is already on this image. `wpa_passphrase "SSID_B"` prompts for the passphrase and prints a `psk=` line of 64 hex characters. Put that hex string in `password` instead of the passphrase. Netplan writes 64 hex characters as a raw PSK. Either form is the network key, in a root-only file. If the rover is lost, rotate both site passphrases.

Optional pre-boot seed path (alternative to `60-site-b.yaml`). Use it only if you mounted `system-boot` before step 0.5 on a workstation that mounts FAT boot partitions without prompting to format (macOS mounts `/Volumes/system-boot`; Windows often prompts to format — cancel and use the SSH path above instead). Replace Imager's `network-config` with both access points so cloud-init writes both into `/etc/netplan/50-cloud-init.yaml` on first boot; if you used this path, skip creating `60-site-b.yaml` (defining `SSID_B` twice is unnecessary) and still run the `grep 'ssid='` check above.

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
        "SSID_A":
          auth:
            key-management: "psk"
            password: "SSID_A-passphrase"
        "SSID_B":
          auth:
            key-management: "psk"
            password: "SSID_B-passphrase"
```

Physical Site B field check (decoupled from the Stage 0 gate): Stage 0 does not require physically carrying the Pi to Site B before moving on to Stage 1. Step 0.8 installs `avahi-daemon` and `iw` and verifies Site A (`iw dev wlan0 link` and `ssh nomad@nomad.local`). On the rover's first visit to Site B, run the same checks there:

```bash
# Site B, on the Pi (first visit to Site B, after step 0.8). Expect SSID SSID_B, signal > -70 dBm.
iw dev wlan0 link
```

```bash
# Site B, from the workstation. Source the workstation's ROS 2 environment before ros2 topic list (after Stage 3).
ssh nomad@nomad.local
ros2 topic list
```

ROS 2 needs no change in this repo. The workstation and the Pi share `ROS_DOMAIN_ID` and sit on the same subnet. Unset on both sides is domain 0. Lyrical's default middleware is Fast DDS, and discovery is multicast on that LAN. Tailscale on the Pi is an optional SSH path for when you are at neither site. Multicast does not cross it. Topic discovery over Tailscale needs extra DDS peer configuration, which this step does not add.

!!! success "Expected result"

    `ls -l /etc/netplan/` shows mode `0600` files (including `60-site-b.yaml` on the SSH path), and `sudo grep -E 'ssid=|key_mgmt=' /run/netplan/wpa-wlan0.conf` lists both `SSID_A` and `SSID_B` with `key_mgmt=WPA-PSK`. Tick this step once the netplan configuration is confirmed and both SSIDs appear in `/run/netplan/wpa-wlan0.conf`. Step 0.8 verifies `iw dev wlan0 link` and `ssh nomad@nomad.local` at Site A; run the Site B field check above on your first visit to Site B (Stage 1 does not wait on traveling to Site B or on `ros2 topic list`).

??? failure "If this fails…"

    - **Symptom.** `sudo netplan try` never returns, and after two minutes `60-site-b.yaml` is missing.
    - **Cause.** The try was not confirmed, so netplan restored the previous `/etc/netplan`.
    - **Fix.** Write the file again. Stay on Ethernet, or press Enter as soon as SSH returns. Do not start step 0.8's upgrade in a session that `netplan try` may freeze.
    - **Symptom.** `sudo netplan generate` prints `Permissions for /etc/netplan/60-site-b.yaml are too open`.
    - **Cause.** `chmod 600` was skipped. The file still holds a passphrase.
    - **Fix.** `sudo chmod 600 /etc/netplan/50-cloud-init.yaml /etc/netplan/60-site-b.yaml`, then `sudo netplan generate` again. The second run prints nothing.
    - **Symptom.** On Site A (step 0.8) or on first visit to Site B, `iw dev wlan0 link` reports `Not connected` or the wrong SSID.
    - **Cause.** A typo in the SSID or passphrase, `regulatory-domain` missing so a 5 GHz channel stays disabled, the access point is WPA3-only or requires PMF, the SSID is 6 GHz only, or netplan omitted `auth.key-management: "psk"`. On Ubuntu 26.04 that omission can make netplan/`brcmfmac` default to WPA3-SAE with `ieee80211w=1`, which loops EAPOL about once a second and drops DHCP on a WPA2-PSK AP. The Pi 5 radio is 2.4 GHz and 5 GHz.
    - **Fix.** Set `regulatory-domain: DE` on `wlan0` in `/etc/netplan/50-cloud-init.yaml`. Put `auth: { key-management: "psk", password: ... }` on every access point. Step 0.14 checks `iw reg get`. Read `journalctl -u netplan-wpa-wlan0` and `journalctl -u systemd-networkd`. On this image netplan starts wpa_supplicant as `netplan-wpa-wlan0.service`. `journalctl -u wpa_supplicant` is empty unless a separate `wpa_supplicant.service` was enabled. Offer WPA2-PSK, or mixed WPA2/WPA3, on 2.4 GHz or 5 GHz. Confirm `sudo grep key_mgmt= /run/netplan/wpa-wlan0.conf` prints `WPA-PSK`.
    - **Symptom.** SSH works, and `ros2 topic list` on the workstation (after Stage 3) does not show the Pi's topics.
    - **Cause.** The access point isolates clients, the Pi is on a guest network, `ROS_DOMAIN_ID` differs between the two shells, or a firewall drops multicast. A Tailscale session is not the LAN.
    - **Fix.** Use the same LAN subnet for the workstation and the Pi. `echo "$ROS_DOMAIN_ID"` on both. An empty value is domain 0. Change it only when both sides change together. Guest Wi-Fi and client isolation are access-point settings. DDS multicast stays on the LAN. It does not cross Tailscale without extra peer configuration, and this step does not add any.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.7 passed</label></p>

### 0.8 Package baseline { #step-0-baseline .nomad-step data-stage="0" data-step="baseline" }

`cloud-init status` in step 0.6 is `done`, and step 0.7's netplan try has been confirmed. Upgrade, then install the two packages this image does not ship and the later steps need. `avahi-daemon` advertises `nomad.local`. `iw` is the radio tool for link checks here and for steps 0.13 and 0.14. The 26.04.1 raspi server manifest contains neither package. `scripts/setup-pi5.sh` installs both again at Stage 3, and also compiles the packaged `pwm-4chan-pi5` overlay into the active firmware overlays directory (`/boot/firmware/current/overlays/` on Ubuntu 26.04). It is idempotent. Do not run that script now. It also installs ROS, and the repo is not on the Pi yet.

```bash
sudo apt update && sudo apt full-upgrade -y && sudo apt install -y avahi-daemon iw
sudo reboot
```

From the workstation, after the Pi is back, verify mDNS SSH and the Site A Wi-Fi link (a signal stronger than -70 dBm means the number on the `signal:` line is greater than -70):

```bash
ssh nomad@nomad.local
iw dev wlan0 link
```

!!! success "Expected result"

    The apt line finishes, the Pi reboots, and `ssh nomad@nomad.local` logs in from the workstation. `systemctl is-active avahi-daemon` prints `active`. `command -v iw` prints a path. `iw dev wlan0 link` shows SSID `SSID_A` and a signal stronger than -70 dBm.

??? failure "If this fails…"

    - **Symptom.** apt stops with `Could not get lock /var/lib/dpkg/lock-frontend` and the holder name contains `unattended-upgr`.
    - **Cause.** First boot starts `apt-daily` and `unattended-upgrades`. A download-only run is normal.
    - **Fix.** Read the holder with `ps -o pid,etime,cmd -p <pid>`, using the pid from the lock error. If the command is `unattended-upgrade --download-only`, stop the units: `sudo systemctl stop apt-daily.service unattended-upgrades.service`. The notice `triggering units still active: apt-daily.timer` is harmless. Run the apt line again. Never kill dpkg. Never delete `/var/lib/dpkg/lock-frontend` or the other lock files while an install is in progress.
    - **Symptom.** The upgrade prints `Transport endpoint is not connected` or `Failed to connect to system scope bus` while it processes triggers.
    - **Cause.** A D-Bus client raced a restart during the upgrade.
    - **Fix.** Do not reinstall dbus to clear that line. Reboot, as this step already does, then pass step 0.9. A failed unit left behind is a fail of that step, not a reason to delete locks.
    - **Symptom.** After the reboot, `ssh nomad@nomad.local` cannot resolve the name.
    - **Cause.** `avahi-daemon` is not active, or the workstation has no mDNS client. On Windows the name can also be slow. Step 0.15 is that delay. A failure here is a name that never resolves.
    - **Fix.** `systemctl is-active avahi-daemon` prints `active`. If it does not, `sudo apt install -y avahi-daemon` and `sudo systemctl enable --now avahi-daemon`. Until the name works, `ssh nomad@<pi-ip>` still logs in.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.8 passed</label></p>

### 0.9 Health { #step-0-health .nomad-step data-stage="0" data-step="health" }

Run this on the Pi after the reboot in step 0.8. The upgrade must have left the package database and the boot clean.

```bash
sudo dpkg --audit
systemctl --failed
cloud-init status --long
timedatectl
```

!!! success "Expected result"

    `sudo dpkg --audit` prints nothing. `systemctl --failed` lists 0 units (`0 loaded units listed.`). `cloud-init status --long` shows `status: done` and `errors: []`. A `last_update` in 1970 is fine: the Pi 5 has no RTC battery, so the clock is the epoch until NTP, and cloud-init records that time. `timedatectl` shows `System clock synchronized: yes`.

??? failure "If this fails…"

    - **Symptom.** `sudo dpkg --audit` prints a package name.
    - **Cause.** The upgrade left a package unpacked or half-configured.
    - **Fix.** `sudo dpkg --configure -a`, then `sudo apt install -f`. If that itself reports the lock error from step 0.8, stop only `unattended-upgrades` as that step says. Do not delete lock files. Run the audit again. It must print nothing.
    - **Symptom.** `systemctl --failed` lists a unit.
    - **Cause.** A trigger or a service did not survive the upgrade. The D-Bus lines in step 0.8 are harmless only when this list is empty after the reboot.
    - **Fix.** `systemctl status <unit>` and `journalctl -u <unit> -b`. Repair that unit. Do not pass this step with a failed unit masked to hide it.
    - **Symptom.** `cloud-init status --long` shows `status: error`, or `errors:` is not `[]`.
    - **Cause.** The seed or a cloud-init module failed. A 1970 `last_update` is not this failure.
    - **Fix.** `sudo tail -n 80 /var/log/cloud-init-output.log`. Fix the reported module. Do not re-flash only because `last_update` is 1970.
    - **Symptom.** `timedatectl` shows `System clock synchronized: no`.
    - **Cause.** NTP has not stepped the clock yet, or `systemd-timesyncd` has no route.
    - **Fix.** Wait a minute and read `timedatectl` again. `systemctl is-active systemd-timesyncd` prints `active`. Confirm `ip route` has a default via the site router. A clock stuck in 1970 after the route exists is a fail.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.9 passed</label></p>

### 0.10 SSH daemon { #step-0-sshd .nomad-step data-stage="0" data-step="sshd" }

`sshd -T` prints the settings the daemon actually uses, after every file in `/etc/ssh/sshd_config.d` and after `sshd_config`. The first value it reads for a keyword wins. The 26.04.1 raspi image ships OpenSSH `1:10.2p1-2ubuntu3.5`.

```bash
sudo sshd -T | grep -E 'passwordauthentication|permitrootlogin'
```

Ubuntu cloud images ship `/etc/ssh/sshd_config.d/60-cloudimg-settings.conf` with `PasswordAuthentication no`. Imager's public-key choice makes cloud-init write the same line into `50-cloud-init.conf`. That file sorts first. If it says `yes`, it wins, and this step fails. If the `60-` file is absent on this card, the `50-cloud-init.conf` line is the one that has to say `no`. `PermitRootLogin` is not set in either drop-in. OpenSSH's default is then `prohibit-password`: root may use a key, not a password. This OpenSSH prints that current name. It does not print the deprecated alias `without-password`.

!!! success "Expected result"

    The command prints `passwordauthentication no`. It also prints `permitrootlogin prohibit-password` or `permitrootlogin no`. On this image the pair is `passwordauthentication no` and `permitrootlogin prohibit-password`. `permitrootlogin yes` is not a pass. `passwordauthentication yes` is not a pass.

??? failure "If this fails…"

    - **Symptom.** `passwordauthentication yes`.
    - **Cause.** `50-cloud-init.conf` was written with `PasswordAuthentication yes`, or a later drop-in was edited. sshd kept the first value.
    - **Fix.** `sudo grep -R PasswordAuthentication /etc/ssh/sshd_config /etc/ssh/sshd_config.d`. Set the first match to `no`. `sudo sshd -t` prints nothing when the file is valid, then `sudo systemctl reload ssh`. Run `sshd -T` again from the existing session before you close it.
    - **Symptom.** `permitrootlogin yes`.
    - **Cause.** A drop-in allows root password login. The OpenSSH default on this image is not `yes`.
    - **Fix.** Set `PermitRootLogin prohibit-password` or `PermitRootLogin no` in a drop-in that sorts first. Reload ssh as above. Do not pass on `yes`.
    - **Symptom.** `sshd -T` exits with `Missing privilege separation directory: /run/sshd` or `no hostkeys available`.
    - **Cause.** `ssh.service` is stopped, or the command was not run with sudo.
    - **Fix.** `systemctl is-active ssh` prints `active`. Run the grep with sudo.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.10 passed</label></p>

### 0.11 Power throttle flag { #step-0-throttled .nomad-step data-stage="0" data-step="throttled" }

`vcgencmd get_throttled` reads the firmware undervoltage and throttle flags. On Ubuntu 26.04 the binary is `/usr/bin/vcgencmd` from `raspi-utils-core`. The 26.04.1 raspi server image already installs `raspi-utils-core` and the `raspi-utils` metapackage. `libraspberrypi-bin` in Resolute is a transitional package that depends on `raspi-utils`. It does not contain the binary. Install it only if you are following an older note. Prefer the package that ships the tool.

Ubuntu leaves `/dev/vcio` as `crw------- root root`, so an unprivileged `vcgencmd` fails with `Can't open device file: /dev/vcio`. The repo is not on the Pi yet, so write the same rule Stage 3 later installs from `udev/99-vcio.rules`, add this login to `video`, then open a new session.

```bash
command -v vcgencmd || sudo apt install -y raspi-utils-core
echo 'KERNEL=="vcio", GROUP="video", MODE="0660"' | sudo tee /etc/udev/rules.d/99-vcio.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --name-match=vcio
sudo usermod -aG video "$USER"
```

Log out and SSH in again so `video` applies, then:

```bash
ls -l /dev/vcio
groups
vcgencmd get_throttled
```

!!! success "Expected result"

    `ls -l /dev/vcio` shows `crw-rw---- root video`. `groups` includes `video`. `vcgencmd get_throttled` prints `throttled=0x0`. Any other hex value means the firmware has seen undervoltage, a frequency cap, or throttling since boot. Record that value. It is not a pass.

??? failure "If this fails…"

    - **Symptom.** `vcgencmd get_throttled` says permission denied, or `Can't open device file: /dev/vcio`.
    - **Cause.** `/dev/vcio` is still `root:root` mode `0600`, this login is not in `video`, or the session started before `usermod`.
    - **Fix.** Reinstall the udev rule above, confirm `ls -l /dev/vcio` is group `video` mode `0660`, and log out and SSH in again. A one-off `sudo vcgencmd get_throttled` is only a manual check. The health node later runs unprivileged and cannot use sudo. The pass text is still `throttled=0x0`.
    - **Symptom.** `command -v vcgencmd` prints nothing, and apt cannot find `raspi-utils-core`.
    - **Cause.** The card is not the raspi image, or the arm64 archive is not reachable.
    - **Fix.** `lsb_release -cs` is `resolute` and `dpkg --print-architecture` is `arm64`. `apt-cache policy raspi-utils-core` shows a candidate. Do not install a generic `libraspberrypi-bin` note from an older release and call it done. A missing command is not a pass.
    - **Symptom.** `get_throttled` prints anything other than `throttled=0x0`.
    - **Cause.** The 5 V rail sagged, or the firmware has been capping the clocks. The 737's 600 mA USB cap is a separate flag (`usb_max_current_enable`, step 0.5) and does not by itself set this hex.
    - **Fix.** Reseat the USB-C cable in the port that advertises 5 V. Reboot and read the flag again. Do not clear it by ignoring a non-zero value. Do not set `usb_max_current_enable=1` on the 737 to chase this.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.11 passed</label></p>

### 0.12 Bootloader EEPROM { #step-0-eeprom .nomad-step data-stage="0" data-step="eeprom" }

`rpi-eeprom-update` compares the EEPROM timestamp with the newest image in the selected release. The command is `/usr/bin/rpi-eeprom-update` from the `rpi-eeprom` package. The 26.04.1 raspi server image already installs that package (`28.14-0ubuntu1` on the published manifest), which is why the command is present before any extra apt install. The tool sets an update only when the packaged timestamp is greater than the timestamp in the EEPROM. A factory bootloader newer than Ubuntu's package still prints up to date. It does not downgrade.

```bash
command -v rpi-eeprom-update || sudo apt install -y rpi-eeprom
sudo rpi-eeprom-update
```

On the first board the command printed `BOOTLOADER: up to date` with CURRENT `Fri Sep 25 2026`, LATEST `Mon Dec 8 2025`, and RELEASE `default`. CURRENT later than LATEST is the pass on that board, not a reason to flash.

!!! success "Expected result"

    A line `BOOTLOADER: up to date`. CURRENT may be a later date than LATEST. Do not flash the older LATEST over a newer factory EEPROM. `update available` is not a pass.

??? failure "If this fails…"

    - **Symptom.** `command -v rpi-eeprom-update` prints nothing, and `sudo apt install -y rpi-eeprom` cannot find the package.
    - **Cause.** The image is not the arm64 raspi server image, or apt has not been updated since step 0.8.
    - **Fix.** `sudo apt update` and `apt-cache policy rpi-eeprom`. The package is in Resolute main for `arm64` and `armhf`. Do not copy a bootloader binary onto the card by hand.
    - **Symptom.** The line is `BOOTLOADER: update available`.
    - **Cause.** The packaged release is newer than the EEPROM. That is a real update, not the CURRENT-newer-than-LATEST case.
    - **Fix.** Keep the 737 connected. `sudo rpi-eeprom-update -a`, reboot, and run `sudo rpi-eeprom-update` again. The pass is still `BOOTLOADER: up to date`. Do not use `-a` or `-f` to replace a CURRENT that is already newer than LATEST. That case already prints `up to date`, and the tool does not downgrade it.
    - **Symptom.** CURRENT is newer than LATEST and the first line is not `BOOTLOADER: up to date`.
    - **Cause.** The output was read from a different release track, or the command was not `sudo rpi-eeprom-update`.
    - **Fix.** Re-run with sudo. The RELEASE line should be `default`. Do not point the release at `latest` to force the dates to match.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.12 passed</label></p>

### 0.13 Wi-Fi power save { #step-0-powersave .nomad-step data-stage="0" data-step="powersave" }

`iw dev wlan0 get power_save` reads `Power save: on` on a fresh boot. That is the brcmfmac default. Netplan's `wifis:` keys have `regulatory-domain` and `wakeonwlan`. They have no power-save key, and systemd-networkd has no equivalent. Turn it off with a oneshot that runs `iw dev wlan0 set power_save off`.

The unit is `systemd/nomad-wifi-powersave-off.service` in this repo. The Pi does not have the repo yet, so write the same file now. `scripts/setup-pi5.sh` installs that repo file to the same path at Stage 3 and enables it again. The `iw` package puts the binary at `/usr/sbin/iw`. The unit guards itself with `ConditionPathExists=/sys/class/net/wlan0` and `ConditionPathExists=/usr/sbin/iw`, orders itself after `sys-subsystem-net-devices-wlan0.device` and `netplan-wpa-wlan0.service` (without `network-online.target` or `BindsTo=`, so offline or Ethernet-only boots never stall for 90–120 s), and is wanted by `multi-user.target` and the `wlan0` device unit. `PartOf=netplan-wpa-wlan0.service` re-applies the setting whenever `netplan-wpa-wlan0.service` restarts. A roam that leaves wpa_supplicant running does not reset the flag.

```bash
sudo tee /etc/systemd/system/nomad-wifi-powersave-off.service >/dev/null <<'EOF'
# netplan has no Wi-Fi power-save key. Ubuntu Server starts wpa_supplicant as
# netplan-wpa-wlan0.service. Run at boot and whenever wlan0 appears, without
# waiting on network-online.target or timing out on Ethernet-only boots.
[Unit]
Description=Disable Wi-Fi power save on wlan0
ConditionPathExists=/sys/class/net/wlan0
ConditionPathExists=/usr/sbin/iw
After=sys-subsystem-net-devices-wlan0.device netplan-wpa-wlan0.service
PartOf=netplan-wpa-wlan0.service

[Service]
Type=oneshot
ExecStart=/usr/sbin/iw dev wlan0 set power_save off
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target sys-subsystem-net-devices-wlan0.device
EOF
sudo systemctl daemon-reload
sudo systemctl enable nomad-wifi-powersave-off.service
sudo systemctl start nomad-wifi-powersave-off.service
iw dev wlan0 get power_save
sudo reboot
```

After the reboot, from the workstation and then on the Pi:

```bash
ssh nomad@nomad.local
iw dev wlan0 get power_save
```

!!! success "Expected result"

    After the reboot, `iw dev wlan0 get power_save` prints `Power save: off`. `systemctl is-enabled nomad-wifi-powersave-off.service` prints `enabled`.

??? failure "If this fails…"

    - **Symptom.** `iw dev wlan0 get power_save` still prints `Power save: on` after the reboot.
    - **Cause.** The unit did not run, or it ran before `wlan0` existed and was not started again.
    - **Fix.** `systemctl status nomad-wifi-powersave-off.service` and `journalctl -u nomad-wifi-powersave-off.service -b`. `systemctl start nomad-wifi-powersave-off.service`, then read `iw dev wlan0 get power_save` again. The ExecStart path is `/usr/sbin/iw`. `command -v iw` must find it. Step 0.8 installs the `iw` package.
    - **Symptom.** `systemctl start` fails with `Unit netplan-wpa-wlan0.service not found`.
    - **Cause.** Netplan has not generated the wpa unit, or the interface is not `wlan0`.
    - **Fix.** `sudo netplan generate`. `systemctl status netplan-wpa-wlan0.service` shows the generated unit. `iw dev` must list `wlan0`. Do not rename the unit for another interface in this runbook.
    - **Symptom.** `iw dev wlan0 get power_save` says the command is not found, or permission is denied.
    - **Cause.** `iw` is missing, or this build refuses the get without root.
    - **Fix.** Step 0.8 installed `iw`. If the get is denied, `sudo iw dev wlan0 get power_save`. The pass text is still `Power save: off`.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.13 passed</label></p>

### 0.14 Regulatory domain { #step-0-regdom .nomad-step data-stage="0" data-step="regdom" }

Imager's Berlin localisation and `regulatory-domain: DE` on `wlan0` set the global regulatory domain. `iw` was installed in step 0.8.

```bash
iw reg get
```

!!! success "Expected result"

    The global section shows `country DE` (the first board printed `global` / `country DE: DFS-ETSI`). The following `phy#0` block `country 99: DFS-UNSET` is expected. brcmfmac is a firmware self-managed regulatory driver, and cfg80211 reports that phy domain as country 99. It does not mean the country is unset. The pass is the global section. `country 00` in the global section is the world domain and is not a pass.

??? failure "If this fails…"

    - **Symptom.** The global section shows `country 00` or any country other than `DE`.
    - **Cause.** Imager localisation was not Berlin, or `regulatory-domain: DE` is missing from the netplan `wlan0` that cloud-init wrote. `iw reg set DE` alone does not survive a reboot.
    - **Fix.** Put `regulatory-domain: DE` under `wifis.wlan0` in `/etc/netplan/50-cloud-init.yaml`. `sudo chmod 600` that file, `sudo netplan generate`, and `sudo netplan try` as in step 0.7. Reboot and run `iw reg get` again. The phy#0 country 99 block can stay.
    - **Symptom.** `iw reg get` says the command is not found.
    - **Cause.** Step 0.8 did not install `iw`.
    - **Fix.** `sudo apt install -y iw`, then run `iw reg get` again.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.14 passed</label></p>

### 0.15 DHCP reservation { #step-0-dhcp .nomad-step data-stage="0" data-step="dhcp" }

Reserve `<pi-ip>` on the site router for the Pi's MAC. The address is the one found in step 0.6, a `192.168.x.y` lease on that site. Site A and Site B each have their own reservation. Do not write the address into netplan. The Pi stays on DHCP, and the router hands back the same lease.

On Windows, resolving `nomad.local` on the bring-up workstation cost about 3 seconds more than SSH to the IP. An optional client alias avoids that. The file is `C:\Users\<user>\.ssh\config`:

```text
Host nomad
  HostName <pi-ip>
  User nomad
```

The alias is per site. `<pi-ip>` is the reservation for the site you are on. A second site needs another `Host` (for example `Host nomad-b`) or a different `HostName`. One `Host nomad` cannot name both leases.

!!! success "Expected result"

    The router shows a DHCP reservation for the Pi's MAC at `<pi-ip>`, and a reboot of the Pi gets that same address again. The Windows `Host` entry is optional. If you added it, `ssh nomad` logs in as `nomad` without asking for a name or a password.

??? failure "If this fails…"

    - **Symptom.** After a reboot the Pi's address changed.
    - **Cause.** The reservation is bound to the wrong MAC, or it was created on the other site's router.
    - **Fix.** Read the MAC from `ip link show wlan0` on the Pi and from the router device list. Bind the reservation to that MAC on the router for this site. Do not pin the address in `/etc/netplan`.
    - **Symptom.** `ssh nomad` from Windows reaches a different machine, or it hangs.
    - **Cause.** `HostName` is the other site's reservation, or `Host nomad` is still pointed at an old lease.
    - **Fix.** Edit `HostName` to this site's `<pi-ip>`. The key in step 0.4 is unchanged. `ssh nomad@nomad.local` remains the check that does not depend on the Windows file.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.15 passed</label></p>

### 0.16 Stage gate { #step-0-gate .nomad-step .nomad-step--gate data-stage="0" data-step="gate" }

Tick this only when 0.1 through 0.15 are passed. The next stage is mechanical. Power the Pi down before you fit the case if the fan and header are easier to reach that way. The 3S pack stays disconnected.

!!! success "Expected result"

    You can open a new terminal and `ssh nomad@nomad.local` without a password prompt on Site A, both `SSID_A` and `SSID_B` appear in `/run/netplan/wpa-wlan0.conf` (verify Site B live on your first visit to Site B), `lsb_release -cs` is `resolute`, `/dev/vcio` is group `video`, `vcgencmd get_throttled` is `throttled=0x0`, Wi-Fi power save is off, and `sudo rpi-eeprom-update` prints `BOOTLOADER: up to date`. No motor rail exists yet.

??? failure "If this fails…"

    - **Symptom.** SSH works only after you repair `user-data` on the card in another machine.
    - **Cause.** Customisation did not stick.
    - **Fix.** Treat that as a failed flash. Repeat 0.4. The netplan file in step 0.7 is the second access point, not a substitute for customisation. Do not open Stage 1 on a Pi you cannot reach headless.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Stage 0 gate passed</label></p>

## Troubleshooting

| Symptom | Likely cause | Action |
| --- | --- | --- |
| `nomad.local` does not resolve on first boot | `avahi-daemon` is not on the image | Find `<pi-ip>`, SSH, then install `avahi-daemon` in step 0.8. |
| Login banner says the supply cannot provide 5 A | Anker 737 USB cap | Expected. Do not set `usb_max_current_enable=1`. |
| `vcgencmd get_throttled` is not `0x0` | 5 V sag or clock cap | Reseat USB-C. Do not ignore a non-zero flag. |
| `vcgencmd` cannot open `/dev/vcio` | Device is `root:root` `0600`, or this login is not in `video` | Install `99-vcio.rules`, add `video`, new login. One-off `sudo vcgencmd` is a manual check only. |
| Wi-Fi associates, then EAPOL retries about once a second and DHCP drops | Netplan omitted `key-management: "psk"`; Ubuntu 26.04/`brcmfmac` defaulted to WPA3-SAE + `ieee80211w=1` on a WPA2-PSK AP | Add `auth.key-management: "psk"` on every access point (step 0.7) and confirm `key_mgmt=WPA-PSK`. |
| `iw dev wlan0 get power_save` is `on` after reboot | Unit did not run | `systemctl status nomad-wifi-powersave-off.service`. |
| Codename is not `resolute` | Wrong image | Reflash Ubuntu Server 26.04. Do not continue. |

<div class="nomad-stage-nav">
  <a href="../">Runbook overview</a>
  <a href="../stage-1/">Stage 1 — Mechanical</a>
</div>
