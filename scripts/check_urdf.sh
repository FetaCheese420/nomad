#!/usr/bin/env bash
# Expand the xacro and run check_urdf. Failures name the xacro file and a line.
set -euo pipefail

xacro_file=${1:?path to a xacro file}
log=$(mktemp)
urdf=$(mktemp)
trap 'rm -f "$log" "$urdf"' EXIT

if ! xacro "$xacro_file" >"$urdf" 2>"$log"; then
  cat "$log" >&2
  line=$(grep -oE 'line [0-9]+' "$log" | awk 'NR == 1 { print $2 }' || true)
  line=${line:-1}
  reason=$(head -n 1 "$log" | tr -d '\r')
  echo "::error file=${xacro_file},line=${line},title=xacro::${reason}"
  exit 1
fi

if ! check_urdf "$urdf" >"$log" 2>&1; then
  cat "$log" >&2
  reason=$(head -n 1 "$log" | tr -d '\r')
  echo "::error file=${xacro_file},line=1,title=check_urdf::${reason}"
  exit 1
fi

cat "$log"
