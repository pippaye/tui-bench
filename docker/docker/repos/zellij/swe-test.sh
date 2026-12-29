#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

cargo xtask test -- --skip send_cli_scroll_up_action
