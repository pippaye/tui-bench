#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

cd /testbed
mkdir -p "$TEST_RUN_DIR"
gotestsum --format=testname --junitfile="${TEST_RUN_DIR}/unit.xml" -- ./... -short -count=1 || true
e2e.sh
