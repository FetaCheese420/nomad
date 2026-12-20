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

ros_apt_version="$(
  curl -fsSL --retry 5 -o /dev/null -w '%{url_effective}' \
    https://github.com/ros-infrastructure/ros-apt-source/releases/latest \
    | awk -F/ '{print $NF}'
)"
if [[ ! "${ros_apt_version}" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "Unexpected ros-apt-source version: '${ros_apt_version}'." >&2
  exit 1
fi

deb="/tmp/ros2-apt-source_${ros_apt_version}.resolute_all.deb"
curl -fL --retry 5 -o "${deb}" \
  "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ros_apt_version}/ros2-apt-source_${ros_apt_version}.resolute_all.deb"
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
  iw

if ! getent group gpio >/dev/null; then
  sudo groupadd gpio
fi
sudo usermod -aG dialout,gpio "${USER}"

# Install versioned udev rules and remove any legacy broad gpiochip* rule.
sudo install -m 0644 \
  "${ROOT}/udev/99-ld19-lidar.rules" \
  /etc/udev/rules.d/99-ld19-lidar.rules
sudo install -m 0644 \
  "${ROOT}/udev/99-nomad-pwm.rules" \
  /etc/udev/rules.d/99-nomad-pwm.rules
sudo rm -f /etc/udev/rules.d/99-nomad-gpio.rules

sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=tty --subsystem-match=pwm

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

install_pwm_overlay() {
  local dts="${ROOT}/hardware/overlays/pwm-4chan-pi5.dts"
  local overlays="/boot/firmware/overlays"
  local config="/boot/firmware/config.txt"
  local compiled
  local rewritten
  if [[ ! -f "${dts}" ]]; then
    echo "Missing overlay source: ${dts}" >&2
    exit 1
  fi
  if [[ ! -d "${overlays}" ]]; then
    echo "Note: ${overlays} is absent; skipping pwm-4chan-pi5.dtbo install."
    return 0
  fi
  compiled="$(mktemp)"
  dtc -@ -I dts -O dtb -o "${compiled}" "${dts}"
  sudo install -m 0644 "${compiled}" "${overlays}/pwm-4chan-pi5.dtbo"
  rm -f "${compiled}"
  if [[ ! -f "${config}" ]]; then
    echo "Note: ${config} is absent; overlay dtbo installed, enable it after boot files exist."
    return 0
  fi
  if grep -qE '^[[:space:]]*dtoverlay=pwm-4chan-pi5([[:space:]]|$)' "${config}"; then
    echo "dtoverlay=pwm-4chan-pi5 already present in ${config}"
    return 0
  fi
  if grep -qE '^\[pi5\]' "${config}"; then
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
  echo "Enabled dtoverlay=pwm-4chan-pi5 in ${config}. Reboot before live PWM."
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

Installed ROS 2 Lyrical (ros-base, slam_toolbox, Nav2, robot_state_publisher, xacro, tf2_tools, teleop_twist_keyboard), ros-dev-tools, device-tree-compiler, avahi-daemon, and iw.
Installed udev rules for /dev/ld19 (99-ld19-lidar.rules) and RP1 sysfs PWM (99-nomad-pwm.rules).
Compiled hardware/overlays/pwm-4chan-pi5.dts to /boot/firmware/overlays/pwm-4chan-pi5.dtbo when that overlays directory exists, and enabled dtoverlay=pwm-4chan-pi5 under [pi5] in /boot/firmware/config.txt. Reboot before live PWM.
Ran rosdep update as ${USER}.
nomad-wifi-powersave-off.service is enabled. It runs "iw dev wlan0 set power_save off" when wlan0 is present.
${USER} is in the dialout and gpio groups. Log out and back in, or reboot, before opening /dev/ld19 or /sys/class/pwm/pwmchip*.

Confirm the LD19 adapter and build this workspace (nomad_ld19_driver is included in ros2_ws/src/):

  lsusb
  # The udev rule links CP2102 10c4:ea60 to /dev/ld19.
  # If lsusb shows a different id, edit udev/99-ld19-lidar.rules and re-run this script.
  ls -l /dev/ld19 /sys/class/pwm/pwmchip*

  source /opt/ros/lyrical/setup.bash
  echo "\$ROS_DISTRO"    # lyrical

  cd ${ROOT}/ros2_ws
  source /opt/ros/lyrical/setup.bash
  rosdep install --from-paths src --ignore-src -y
  colcon build --symlink-install
  source ${ROOT}/ros2_ws/install/setup.bash

EOF
