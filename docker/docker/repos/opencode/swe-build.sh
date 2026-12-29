#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

bun install \
  --filter './packages/core' \
  --filter './packages/opencode'

cd /testbed/packages/opencode
bun -- run script/build.ts \
    --single \
    --skip-embed-web-ui \
    --skip-install
