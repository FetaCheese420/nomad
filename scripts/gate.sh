#!/usr/bin/env bash
# Run one command. On failure, print the log and append it to the step summary.
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "usage: gate.sh TITLE COMMAND..." >&2
  exit 2
fi

title=$1
shift
log=$(mktemp)
trap 'rm -f "$log"' EXIT

if ! "$@" >"$log" 2>&1; then
  cat "$log"
  if [[ -n ${GITHUB_STEP_SUMMARY:-} ]]; then
    {
      echo "### ${title} failed"
      echo
      echo '~~~~'
      cat "$log"
      echo '~~~~'
    } >>"$GITHUB_STEP_SUMMARY"
  fi
  exit 1
fi

cat "$log"
if [[ -n ${GITHUB_STEP_SUMMARY:-} ]]; then
  echo "### ${title} passed" >>"$GITHUB_STEP_SUMMARY"
fi
