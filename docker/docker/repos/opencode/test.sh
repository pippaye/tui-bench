#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

mkdir -p ${TEST_RUN_DIR}
cd /testbed
bun install
cd /testbed/packages/opencode
bun test --reporter=junit --reporter-outfile=${TEST_RUN_DIR}/report.xml || true
