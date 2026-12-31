#!/usr/bin/env bash
# Provision Ubuntu 26.04 LTS (Resolute) on a Raspberry Pi 5 for NOMAD.
# Idempotent: apt installs, udev rules, group membership, rosdep init/update,
# the PWM overlay, and the bashrc line can be applied again. Run as the login
# user; the script calls sudo.
set -euo pipefail

RUN_UPGRADE=false
for arg in "$@"; do
  case "${arg}" in
    --upgrade)
      RUN_UPGRADE=true
      ;;
    -h|--help)
      cat <<'USAGE'
Usage: setup-pi5.sh [--upgrade]

Options:
  --upgrade  Also run 'apt-get upgrade' during provisioning (off by default so
             re-runs do not unexpectedly upgrade system packages).
  -h, --help Show this help message and exit.
USAGE
      exit 0
      ;;
    *)
      echo "Unknown argument: ${arg}" >&2
      echo "Usage: $(basename "$0") [--upgrade]" >&2
      exit 2
      ;;
  esac
done

if [[ "${EUID}" -eq 0 ]]; then
  echo "Run this as the login user, not root. It calls sudo itself." >&2
  exit 1
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# /etc/os-release is provided by Ubuntu at runtime and is not in this repo.
# shellcheck disable=SC1091
. /etc/os-release
codename="${UBUNTU_CODENAME:-${VERSION_CODENAME:-}}"
if [[ "${codename}" != "resolute" ]]; then
  echo "This script expects Ubuntu 26.04 (resolute). Found: ${codename:-unknown}." >&2
  exit 1
fi

APT_OPTS=(
  -o DPkg::Lock::Timeout=120
  -o Dpkg::Options::=--force-confdef
  -o Dpkg::Options::=--force-confold
)

sudo DEBIAN_FRONTEND=noninteractive apt-get "${APT_OPTS[@]}" update
sudo DEBIAN_FRONTEND=noninteractive apt-get "${APT_OPTS[@]}" install -y \
  ca-certificates curl locales software-properties-common
sudo DEBIAN_FRONTEND=noninteractive add-apt-repository -y universe

if ! locale | grep -q 'UTF-8'; then
  sudo locale-gen en_US.UTF-8
  sudo update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
fi

# Pin the Resolute ROS 2 apt source. Do not follow GitHub releases/latest.
ros_apt_version="1.3.0"
ros_apt_deb="ros2-apt-source_${ros_apt_version}.resolute_all.deb"
# SHA-256 of the official GitHub release asset
# ros2-apt-source_1.3.0.resolute_all.deb (verified against the release digest).
ros_apt_sha256="e70bc980395f4a3b366b9c5e7f8f9b4d63a4064fb115f6ff3bc52f7faa02ef69"
deb="/tmp/${ros_apt_deb}"
curl -fL --retry 5 -o "${deb}" \
  "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ros_apt_version}/${ros_apt_deb}"
echo "${ros_apt_sha256}  ${deb}" | sha256sum -c -
sudo DEBIAN_FRONTEND=noninteractive dpkg -i "${deb}"
rm -f "${deb}"

sudo DEBIAN_FRONTEND=noninteractive apt-get "${APT_OPTS[@]}" update
if [[ "${RUN_UPGRADE}" == "true" ]]; then
  sudo DEBIAN_FRONTEND=noninteractive apt-get "${APT_OPTS[@]}" upgrade -y
fi
sudo DEBIAN_FRONTEND=noninteractive apt-get "${APT_OPTS[@]}" install -y \
  ros-lyrical-ros-base \
  ros-lyrical-slam-toolbox \
  ros-lyrical-navigation2 \
  ros-lyrical-nav2-bringup \
  ros-lyrical-robot-state-publisher \
  ros-lyrical-xacro \
  ros-lyrical-tf2-tools \
  ros-lyrical-teleop-twist-keyboard \
  ros-dev-tools \
  device-tree-compiler \
  avahi-daemon \
  iw \
  python3-aiohttp

if ! getent group gpio >/dev/null; then
  sudo groupadd gpio
fi
if ! getent group video >/dev/null; then
  sudo groupadd video
fi
sudo usermod -aG dialout,gpio,video "${USER}"

# Install versioned udev rules and remove any legacy broad gpiochip* rule.
sudo install -m 0644 \
  "${ROOT}/udev/99-ld19-lidar.rules" \
  /etc/udev/rules.d/99-ld19-lidar.rules
sudo install -m 0644 \
  "${ROOT}/udev/99-nomad-pwm.rules" \
  /etc/udev/rules.d/99-nomad-pwm.rules
sudo install -m 0644 \
  "${ROOT}/udev/99-vcio.rules" \
  /etc/udev/rules.d/99-vcio.rules
sudo rm -f /etc/udev/rules.d/99-nomad-gpio.rules

sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=tty --subsystem-match=pwm
sudo udevadm trigger --name-match=vcio

if [[ ! -f /etc/ros/rosdep/sources.list.d/20-default.list ]]; then
  sudo rosdep init
fi
# rosdep update writes the user cache. Run it as the login user, not root.
set +u
# /opt/ros/lyrical/setup.bash is installed by ros-lyrical-ros-base.
# shellcheck disable=SC1091
source /opt/ros/lyrical/setup.bash
set -u
rosdep update

overlay_enabled_in_active_sections() {
  local config="$1"
  # Same [all]/[pi5] scope as read_os_prefix. An inactive [pi4] or [tryboot]
  # entry must not count as enabled.
  awk '
    function trim(value) {
      sub(/^[[:space:]]+/, "", value)
      sub(/[[:space:]]+$/, "", value)
      return value
    }
    BEGIN { active = 1; found = 0 }
    {
      line = $0
      sub(/#.*/, "", line)
      line = trim(line)
      if (line == "") next
      if (line ~ /^\[.*\]$/) {
        section = trim(substr(line, 2, length(line) - 2))
        section = tolower(section)
        if (section == "all" || section == "pi5") {
          active = 1
        } else {
          active = 0
        }
        next
      }
      if (!active) next
      if (line ~ /^dtoverlay=pwm-4chan-pi5([[:space:]]|$)/) {
        found = 1
      }
    }
    END { exit found ? 0 : 1 }
  ' "${config}"
}

read_os_prefix() {
  local config="$1"
  local raw=""
  # Normal boot on a Pi 5 applies lines before any [section], plus [all] and
  # [pi5]. Ubuntu 26.04 piboot-try also writes os_prefix=new/ under [tryboot];
  # that slot is inactive until a tryboot, so skip it and other filters.
  if [[ -f "${config}" ]]; then
    raw="$(
      awk '
        function trim(value) {
          sub(/^[[:space:]]+/, "", value)
          sub(/[[:space:]]+$/, "", value)
          return value
        }
        BEGIN { active = 1; prefix = "" }
        {
          line = $0
          sub(/#.*/, "", line)
          line = trim(line)
          if (line == "") next
          if (line ~ /^\[.*\]$/) {
            section = trim(substr(line, 2, length(line) - 2))
            section = tolower(section)
            if (section == "all" || section == "pi5") {
              active = 1
            } else {
              active = 0
            }
            next
          }
          if (!active) next
          if (line ~ /^os_prefix[[:space:]]*=/) {
            sub(/^os_prefix[[:space:]]*=[[:space:]]*/, "", line)
            gsub(/[[:space:]]/, "", line)
            prefix = line
          }
        }
        END { printf "%s", prefix }
      ' "${config}"
    )"
  fi
  raw="${raw#/}"
  if [[ -n "${raw}" && "${raw}" != */ ]]; then
    raw="${raw}/"
  fi
  printf '%s' "${raw}"
}

resolve_active_overlays_dir() {
  local firmware="/boot/firmware"
  local os_prefix="$1"
  # Ubuntu 26.04 piboot-try A/B layout sets os_prefix=current/ and loads
  # overlays from /boot/firmware/current/overlays/. Legacy Raspberry Pi OS
  # images keep overlays in /boot/firmware/overlays/.
  if [[ -n "${os_prefix}" ]]; then
    printf '%s' "${firmware}/${os_prefix}overlays"
    return 0
  fi
  if [[ -f "${firmware}/current/overlays/README" || -d "${firmware}/current/overlays" ]]; then
    printf '%s' "${firmware}/current/overlays"
    return 0
  fi
  printf '%s' "${firmware}/overlays"
}

install_dtbo() {
  local compiled="$1"
  local dest_dir="$2"
  if ! sudo install -d -m 0755 "${dest_dir}"; then
    echo "Failed to create overlay directory: ${dest_dir}" >&2
    return 1
  fi
  if ! sudo install -m 0644 "${compiled}" "${dest_dir}/pwm-4chan-pi5.dtbo"; then
    echo "Failed to install pwm-4chan-pi5.dtbo to ${dest_dir}" >&2
    return 1
  fi
}

install_pwm_overlay() {
  local dts="${ROOT}/hardware/overlays/pwm-4chan-pi5.dts"
  local firmware="/boot/firmware"
  local config="${firmware}/config.txt"
  local os_prefix
  local overlays
  local compiled
  local rewritten
  if [[ ! -f "${dts}" ]]; then
    echo "Missing overlay source: ${dts}" >&2
    return 1
  fi
  if [[ ! -d "${firmware}" ]]; then
    echo "Missing ${firmware}; cannot install pwm-4chan-pi5.dtbo." >&2
    return 1
  fi
  if [[ ! -f "${config}" ]]; then
    echo "Missing ${config}; cannot install pwm-4chan-pi5.dtbo or enable dtoverlay." >&2
    return 1
  fi
  os_prefix="$(read_os_prefix "${config}")"
  overlays="$(resolve_active_overlays_dir "${os_prefix}")"
  echo "Firmware layout: os_prefix='${os_prefix:-<unset>}' active overlays=${overlays}"
  if [[ ! -d "${overlays}" ]]; then
    echo "Active firmware overlay directory is missing: ${overlays}" >&2
    echo "Check the boot layout with: grep os_prefix ${config}" >&2
    return 1
  fi
  compiled="$(mktemp)"
  if ! dtc -@ -I dts -O dtb -o "${compiled}" "${dts}"; then
    rm -f "${compiled}"
    echo "Failed to compile ${dts} to pwm-4chan-pi5.dtbo." >&2
    return 1
  fi
  if ! install_dtbo "${compiled}" "${overlays}"; then
    rm -f "${compiled}"
    return 1
  fi
  if [[ -d "${firmware}/new/overlays" ]]; then
    if ! install_dtbo "${compiled}" "${firmware}/new/overlays"; then
      rm -f "${compiled}"
      return 1
    fi
  fi
  # flash-kernel / piboot-try copies this tree into the active and new slots
  # across kernel updates and A/B promotions.
  if ! install_dtbo "${compiled}" "/etc/flash-kernel/dtbs/overlays"; then
    rm -f "${compiled}"
    return 1
  fi
  rm -f "${compiled}"
  if [[ ! -f "${overlays}/pwm-4chan-pi5.dtbo" ]]; then
    echo "pwm-4chan-pi5.dtbo is missing from ${overlays} after install." >&2
    return 1
  fi
  if overlay_enabled_in_active_sections "${config}"; then
    echo "dtoverlay=pwm-4chan-pi5 already present in ${config}"
  elif grep -qE '^\[pi5\]' "${config}"; then
    rewritten="$(mktemp)"
    awk '
      BEGIN { inserted = 0 }
      {
        print
        if (!inserted && $0 ~ /^\[pi5\]/) {
          print "dtoverlay=pwm-4chan-pi5"
          inserted = 1
        }
      }
    ' "${config}" > "${rewritten}"
    sudo install -m 0644 "${rewritten}" "${config}"
    rm -f "${rewritten}"
  else
    printf '\n[pi5]\ndtoverlay=pwm-4chan-pi5\n' | sudo tee -a "${config}" >/dev/null
  fi
  if ! overlay_enabled_in_active_sections "${config}"; then
    echo "Failed to enable dtoverlay=pwm-4chan-pi5 under [pi5] in ${config}." >&2
    return 1
  fi
  echo "Installed pwm-4chan-pi5.dtbo to ${overlays} and enabled dtoverlay=pwm-4chan-pi5. Reboot before live PWM."
}

install_pwm_overlay

bashrc="${HOME}/.bashrc"
marker="source /opt/ros/lyrical/setup.bash"
if [[ ! -f "${bashrc}" ]] || ! grep -qF "${marker}" "${bashrc}"; then
  printf '\n# ROS 2 Lyrical\n%s\n' "${marker}" >> "${bashrc}"
fi

# iw is /usr/sbin/iw from the iw package. The unit calls that path.
sudo install -m 0644 \
  "${ROOT}/systemd/nomad-wifi-powersave-off.service" \
  /etc/systemd/system/nomad-wifi-powersave-off.service
sudo systemctl daemon-reload
sudo systemctl enable nomad-wifi-powersave-off.service
if [[ -d /sys/class/net/wlan0 ]]; then
  if ! sudo systemctl start nomad-wifi-powersave-off.service; then
    echo "Warning: nomad-wifi-powersave-off.service did not start now; it is enabled for when wlan0 is up." >&2
  fi
else
  echo "Note: wlan0 is not present; nomad-wifi-powersave-off.service is enabled and will run once wlan0 appears."
fi

echo "ROS apt source:"
shopt -s nullglob
ros_lists=(/etc/apt/sources.list.d/*ros*)
shopt -u nullglob
if [[ ${#ros_lists[@]} -eq 0 ]]; then
  echo "No ROS apt list file under /etc/apt/sources.list.d." >&2
  exit 1
fi
for list in "${ros_lists[@]}"; do
  echo "  ${list}"
  sed 's/^/    /' "${list}"
done

cat <<EOF

Installed ROS 2 Lyrical (ros-base, slam_toolbox, Nav2, robot_state_publisher, xacro, tf2_tools, teleop_twist_keyboard), ros-dev-tools, device-tree-compiler, avahi-daemon, iw, and python3-aiohttp.
Installed udev rules for /dev/ld19 (99-ld19-lidar.rules), RP1 sysfs PWM (99-nomad-pwm.rules), and /dev/vcio (99-vcio.rules).
Compiled hardware/overlays/pwm-4chan-pi5.dts to the active firmware overlays directory (Ubuntu 26.04: /boot/firmware/current/overlays/ when os_prefix=current/), copied it to /boot/firmware/new/overlays/ when that slot exists, persisted it under /etc/flash-kernel/dtbs/overlays/, and enabled dtoverlay=pwm-4chan-pi5 under [pi5] in /boot/firmware/config.txt. Reboot before live PWM. Check the layout with: grep os_prefix /boot/firmware/config.txt
Ran rosdep update as ${USER}.
nomad-wifi-powersave-off.service is enabled. It runs "iw dev wlan0 set power_save off" when wlan0 is present.
${USER} is in the dialout, gpio, and video groups. Log out and back in, or reboot, before opening /dev/ld19, /dev/vcio, or /sys/class/pwm/pwmchip*.

Confirm the LD19 adapter and build this workspace (nomad_ld19_driver is included in ros2_ws/src/):

  lsusb
  # The udev rule links CP2102 10c4:ea60 to /dev/ld19.
  # If lsusb shows a different id, edit udev/99-ld19-lidar.rules and re-run this script.
  ls -l /dev/ld19 /dev/vcio /sys/class/pwm/pwmchip*

  source /opt/ros/lyrical/setup.bash
  echo "\$ROS_DISTRO"    # lyrical

  cd ${ROOT}/ros2_ws
  source /opt/ros/lyrical/setup.bash
  rosdep install --from-paths src --ignore-src -y
  colcon build --symlink-install
  source ${ROOT}/ros2_ws/install/setup.bash

EOF
