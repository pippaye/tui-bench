#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

cd /testbed
mkdir -p "$TEST_RUN_DIR"

npm ci
npm run build
npx vitest run --coverage --reporter=default --reporter=junit --outputFile=${TEST_RUN_DIR}/report.xml