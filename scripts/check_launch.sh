#!/usr/bin/env bash
# Import each launch file with `ros2 launch --show-args` and annotate failures.
set -euo pipefail

if [[ $# -lt 1 || $(($# % 2)) -ne 0 ]]; then
  echo "usage: check_launch.sh PKG LAUNCH [PKG LAUNCH...]" >&2
  exit 2
fi

if ! command -v ros2 >/dev/null 2>&1; then
  echo "ros2 is not on PATH. Source the ROS underlay and the workspace first." >&2
  exit 2
fi

root="$(pwd)"
fail=0
log="$(mktemp)"
trap 'rm -f "${log}"' EXIT

while [[ $# -ge 2 ]]; do
  pkg="$1"
  launch="$2"
  shift 2
  if ros2 launch "${pkg}" "${launch}" --show-args >"${log}" 2>&1; then
    cat "${log}"
  else
    fail=1
    cat "${log}" >&2
    file="${root}"
    line=1
    reason="$(head -n 1 "${log}" | tr -d '\r')"
    parsed=""
    if parsed="$(grep -oE 'File "[^"]+", line [0-9]+' "${log}" | head -n 1)"; then
      abs="$(printf '%s' "${parsed}" | sed -E 's/^File "([^"]+)", line ([0-9]+)$/\1/')"
      line="$(printf '%s' "${parsed}" | sed -E 's/^File "([^"]+)", line ([0-9]+)$/\2/')"
      case "${abs}" in
        "${root}"/*) file="${abs#"${root}"/}" ;;
        *) file="${abs}" ;;
      esac
      if message="$(grep -E 'Error|SyntaxError|NameError|ImportError|FileNotFoundError' "${log}" | head -n 1)"; then
        reason="${message}"
      fi
    fi
    echo "::error file=${file},line=${line},title=launch::${pkg} ${launch}: ${reason}"
  fi
done

exit "${fail}"
