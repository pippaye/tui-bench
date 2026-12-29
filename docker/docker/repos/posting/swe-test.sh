#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

source .venv/bin/activate
make test
