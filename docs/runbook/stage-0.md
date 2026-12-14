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
| Wi-Fi | the bench SSID and its passphrase |

Create a key on the laptop if you do not already have one. Paste the single public line into Imager.

```bash
ssh-keygen -t ed25519 -C "nomad-bench" -f ~/.ssh/id_ed25519
cat ~/.ssh/id_ed25519.pub
```

Write the card. Eject it when Imager says the write is finished.

!!! success "Expected result"

    Imager reports a successful write. Hostname `nomad`, user `nomad`, SSH public-key login, and Wi-Fi were set in customisation before the write, not edited onto the card by hand afterwards.

??? failure "If this fails…"

    - **Symptom.** The write fails at verify, or the card is not detected.
    - **Cause.** A failing card, a bad adapter, or the laptop sleeping mid-write.
    - **Fix.** Use another card or adapter. Write again. Do not boot a card that failed verification.
    - **Symptom.** Customisation was skipped.
    - **Cause.** Imager wrote a generic image with no user and no Wi-Fi.
    - **Fix.** Erase and write again with customisation. A serial console is the recovery path, and this stage does not assume one is fitted.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.4 passed</label></p>

### 0.5 First boot { #step-0-boot .nomad-step data-stage="0" data-step="boot" }

Seat the card in the Pi 5. The Armor Fan Case can be off for this boot. Power only from the Anker 737 into the Pi USB-C port. Leave it alone while cloud-init creates `nomad` and joins Wi-Fi. That can take a few minutes. Do not pull power because the first SSH attempt failed at 30 seconds.

!!! success "Expected result"

    The Pi stays powered from the bank. The pack is still disconnected. SSH starts answering within a few minutes.

??? failure "If this fails…"

    - **Symptom.** The Pi never appears and the bank is negotiating a low-power USB-C profile.
    - **Cause.** The 737 did not offer a 5 V profile the Pi will boot from.
    - **Fix.** Try the bank's USB-C port that advertises 5 V. Record the result. A missing boot is not a pass. Do not feed the Pi from MDD3A `5VO`.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.5 passed</label></p>

### 0.6 SSH and hostname { #step-0-ssh .nomad-step data-stage="0" data-step="ssh" }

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
    - **Fix.** Find the Pi address on the access point and `ssh nomad@ADDRESS`. If no lease exists, the SSID or country in cloud-init is wrong. Re-flash rather than guessing at a serial console you have not fitted.
    - **Symptom.** SSH asks for a password.
    - **Cause.** The public key was not written into customisation.
    - **Fix.** Re-flash with the contents of `id_ed25519.pub`. Do not enable password login to get past this step.
    - **Symptom.** The codename is `noble` or anything other than `resolute`.
    - **Cause.** The card is Ubuntu 24.04 or another release.
    - **Fix.** Stop. Stage 3's script refuses any codename but `resolute`. Flash 26.04 again.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 0.6 passed</label></p>

### 0.7 Stage gate { #step-0-gate .nomad-step .nomad-step--gate data-stage="0" data-step="gate" }

Tick this only when 0.1 through 0.6 are passed. The next stage is mechanical. Power the Pi down before you fit the case if the fan and header are easier to reach that way. The 3S pack stays disconnected.

!!! success "Expected result"

    You can open a new terminal and `ssh nomad@nomad.local` without a password prompt. `lsb_release -cs` is `resolute`. No motor rail exists yet.

??? failure "If this fails…"

    - **Symptom.** SSH works only after you edit files on the card in another machine.
    - **Cause.** Customisation did not stick.
    - **Fix.** Treat that as a failed flash. Repeat 0.4. Do not open Stage 1 on a Pi you cannot reach headless.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Stage 0 gate passed</label></p>
