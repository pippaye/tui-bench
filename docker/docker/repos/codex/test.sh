#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

mkdir -p "$TEST_RUN_DIR"
cd /testbed
cat > /tmp/nextest.toml << EOF
[profile.ci.junit]
path = "${TEST_RUN_DIR}/report.xml"
EOF

cd codex-rs
cargo nextest run -p codex-tui --all-features --no-fail-fast --profile ci --cargo-profile ci-test --tool-config-file ci:/tmp/nextest.toml || true
