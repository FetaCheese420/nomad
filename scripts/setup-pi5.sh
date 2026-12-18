#!/usr/bin/env bash
# Provision Ubuntu 26.04 LTS (Resolute) on a Raspberry Pi 5 for NOMAD.
# Idempotent: apt installs, the udev rule, group membership, and the bashrc
# line can be applied again. Run as the login user. The script calls sudo.
set -euo pipefail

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

export DEBIAN_FRONTEND=noninteractive
APT_OPTS=(-o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold)

sudo apt-get update
sudo apt-get install -y ca-certificates curl locales software-properties-common
sudo add-apt-repository -y universe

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
sudo dpkg -i "${deb}"
rm -f "${deb}"

sudo apt-get update
sudo apt-get upgrade -y "${APT_OPTS[@]}"
sudo apt-get install -y "${APT_OPTS[@]}" \
  ros-lyrical-ros-base \
  ros-lyrical-slam-toolbox \
  ros-lyrical-navigation2 \
  ros-lyrical-nav2-bringup \
  ros-lyrical-robot-state-publisher \
  ros-lyrical-xacro \
  ros-lyrical-teleop-twist-keyboard \
  ros-dev-tools \
  python3-lgpio \
  avahi-daemon \
  iw

sudo install -m 0644 \
  "${ROOT}/udev/99-ld19-lidar.rules" \
  /etc/udev/rules.d/99-ld19-lidar.rules

if ! getent group gpio >/dev/null; then
  sudo groupadd gpio
fi
sudo usermod -aG dialout,gpio "${USER}"

sudo tee /etc/udev/rules.d/99-nomad-gpio.rules >/dev/null <<'EOF'
# lgpio opens the Pi 5 gpiochip. The header chip is gpiochip4 (RP1) on current kernels.
SUBSYSTEM=="gpio", KERNEL=="gpiochip*", GROUP="gpio", MODE="0660"
EOF

sudo udevadm control --reload-rules
sudo udevadm trigger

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
sudo systemctl start nomad-wifi-powersave-off.service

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

Installed ROS 2 Lyrical (ros-base, slam_toolbox, Nav2, robot_state_publisher, xacro, teleop_twist_keyboard), ros-dev-tools, python3-lgpio, avahi-daemon, and iw.
nomad-wifi-powersave-off.service is enabled. It runs "iw dev wlan0 set power_save off".
${USER} is in the dialout and gpio groups. Log out and back in, or reboot, before opening /dev/ld19 or a gpiochip.

Confirm the LD19 adapter, clone its driver, and build this workspace:

  lsusb
  # The udev rule links CP2102 10c4:ea60 to /dev/ld19.
  # If lsusb shows a different id, edit udev/99-ld19-lidar.rules and re-run this script.
  ls -l /dev/ld19 /dev/gpiochip*

  source /opt/ros/lyrical/setup.bash
  echo "\$ROS_DISTRO"    # lyrical

  cd ${ROOT}/ros2_ws/src
  git clone https://github.com/ldrobotSensorTeam/ldlidar_stl_ros2.git
  cd ${ROOT}/ros2_ws
  source /opt/ros/lyrical/setup.bash
  sudo rosdep init || true
  rosdep update
  rosdep install --from-paths src --ignore-src -y
  colcon build --symlink-install
  source ${ROOT}/ros2_ws/install/setup.bash

EOF
