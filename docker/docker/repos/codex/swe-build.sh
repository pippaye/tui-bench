#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

cd /testbed/codex-rs
cargo build -p codex-tui
