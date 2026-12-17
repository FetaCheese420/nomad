# Stage 0 — Bench prep and Ubuntu 26.04 SD flash

Image the Pi before the chassis is wired. The Anker 737 feeds the Pi. The 3S pack stays disconnected. Reference: [architecture](../architecture/index.md), [bring-up](../bringup/index.md).

### 0.1 Tools and meter { #step-0-tools .nomad-step data-stage="0" data-step="tools" }

On the bench: the ROB0128 kit tools, a laptop with [Raspberry Pi Imager](https://www.raspberrypi.com/software/), a microSD card, a USB-C cable, and a multimeter that reads continuity and DC volts to 20 V.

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

In Raspberry Pi Imager, choose Raspberry Pi 5 and Ubuntu Server 26.04 LTS (64-bit) if the catalog lists it. If the catalog is behind the release, download the Ubuntu 26.04 Raspberry Pi server image from [ubuntu.com/download/raspberry-pi](https://ubuntu.com/download/raspberry-pi) and use **Use custom**.

!!! success "Expected result"

    The selected image is Ubuntu Server 26.04 LTS for Raspberry Pi (64-bit), not Ubuntu Desktop and not Raspberry Pi OS.

??? failure "If this fails…"

    - **Symptom.** Imager only offers Ubuntu 24.04.
    - **Cause.** The catalog cache is old, or 26.04 is not in that Imager build yet.
    - **Fix.** Update Imager. If 26.04 is still absent, flash the official Resolute server image with **Use custom**. Refuse a 24.04 card. This stack is Lyrical on Resolute.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.3 passed</label></p>

### 0.4 Flash hostname, SSH key, and Wi-Fi { #step-0-flash .nomad-step data-stage="0" data-step="flash" }

Open OS customisation before you write the card.

| Field | Value |
| --- | --- |
| Hostname | `nomad` |
| Username | `nomad` |
| SSH | enabled, authenticate with a public key |
| Wi-Fi | Site A, the bench SSID and its passphrase. Site B is step 0.5 |

Create a key on the laptop if you do not already have one. Paste the single public line into Imager.

```bash
ssh-keygen -t ed25519 -C "nomad-bench" -f ~/.ssh/id_ed25519
cat ~/.ssh/id_ed25519.pub
```

Write the card. Leave the boot partition mounted. Step 0.5 edits `network-config` before the first boot. If Imager ejects the card, mount it again.

!!! success "Expected result"

    Imager reports a successful write. Hostname `nomad`, user `nomad`, SSH public-key login, and the Site A Wi-Fi were set in customisation before the write.

??? failure "If this fails…"

    - **Symptom.** The write fails at verify, or the card is not detected.
    - **Cause.** A failing card, a bad adapter, or the laptop sleeping mid-write.
    - **Fix.** Use another card or adapter. Write again. Do not boot a card that failed verification.
    - **Symptom.** Customisation was skipped.
    - **Cause.** Imager wrote a generic image with no user and no Wi-Fi.
    - **Fix.** Erase and write again with customisation. A serial console is the recovery path, and this stage does not assume one is fitted.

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

Seat the card in the Pi 5. The Armor Fan Case can be off for this boot. Power only from the Anker 737 into the Pi USB-C port. Leave it alone while cloud-init creates `nomad` and joins whichever of the two access points is in range. That can take a few minutes. Do not pull power because the first SSH attempt failed at 30 seconds.

!!! success "Expected result"

    The Pi stays powered from the bank. The pack is still disconnected. SSH starts answering within a few minutes.

??? failure "If this fails…"

    - **Symptom.** The Pi never appears and the bank is negotiating a low-power USB-C profile.
    - **Cause.** The 737 did not offer a 5 V profile the Pi will boot from.
    - **Fix.** Try the bank's USB-C port that advertises 5 V. Record the result. A missing boot is not a pass. Do not feed the Pi from MDD3A `5VO`.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.6 passed</label></p>

### 0.7 SSH and hostname { #step-0-ssh .nomad-step data-stage="0" data-step="ssh" }

From the laptop, on the same network:

```bash
ping -c 3 nomad.local
ssh nomad@nomad.local
hostname
lsb_release -cs
```

!!! success "Expected result"

    `hostname` prints `nomad`. `lsb_release -cs` prints `resolute`. The login user is `nomad`.

??? failure "If this fails…"

    - **Symptom.** `ping: cannot resolve nomad.local`.
    - **Cause.** mDNS is blocked, or the Pi never joined Wi-Fi.
    - **Fix.** Find the lease on the router's DHCP client list and `ssh nomad@ADDRESS` once. Install `avahi-daemon` as in step 0.5 so the next login uses `nomad.local`. If no lease exists, the SSID or `regulatory-domain` from step 0.5 did not get applied. Re-flash rather than guessing at a serial console you have not fitted.
    - **Symptom.** SSH asks for a password.
    - **Cause.** The public key was not written into customisation.
    - **Fix.** Re-flash with the contents of `id_ed25519.pub`. Do not enable password login to get past this step.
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
