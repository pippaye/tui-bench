#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

cargo xtask build
