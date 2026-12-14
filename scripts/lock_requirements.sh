#!/usr/bin/env bash
# Regenerate hash-locked pip requirements from the .in files.
# Dependabot recompiles requirements-*.txt. The .lock names are symlinks to
# those files so `pip install --require-hashes -r requirements-*.lock` follows
# a Dependabot update. Run this inside a venv that has pip-tools installed.
set -euo pipefail

cd "$(dirname "$0")/.."

if ! command -v pip-compile >/dev/null 2>&1; then
  echo "pip-compile is not on PATH. From a venv: pip install pip-tools" >&2
  exit 1
fi

pip-compile --generate-hashes --output-file=requirements-docs.txt requirements-docs.in
pip-compile --generate-hashes --output-file=requirements-ci.txt requirements-ci.in
ln -sfn requirements-docs.txt requirements-docs.lock
ln -sfn requirements-ci.txt requirements-ci.lock
