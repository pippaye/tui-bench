#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

cd /testbed
mkdir -p ${TEST_RUN_DIR}

: "${CARGO_TARGET_DIR:?missing CARGO_TARGET_DIR}"
mkdir -p "${CARGO_TARGET_DIR}"
if [[ -L target || ! -e target ]]; then
  ln -sfn "${CARGO_TARGET_DIR}" target
else
  echo "refusing to replace non-symlink /testbed/target" >&2
  exit 1
fi

cat > /tmp/nextest.toml << EOF
[profile.ci.junit]
path = "${TEST_RUN_DIR}/report.xml"
EOF

cargo xtask build --plugins-only
cargo nextest run --workspace \
  --all-features \
  --profile ci \
  --tool-config-file ci:/tmp/nextest.toml \
  --no-fail-fast \
  -- --skip send_cli_scroll_up_action
