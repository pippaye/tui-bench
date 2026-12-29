#!/usr/bin/env bash
set -eEuo pipefail

apply_patch_idempotent() {
  local patch="$1"

  if git apply --check "$patch"; then
    echo "Applying patch: $patch"
    git apply "$patch"
  elif git apply --reverse --check "$patch"; then
    echo "Patch already applied: $patch"
  elif git apply --3way --check "$patch"; then
    echo "Applying patch with 3-way merge: $patch"
    git apply --3way "$patch"
  else
    echo "Patch cannot be applied cleanly and is not already applied: $patch" >&2
    exit 1
  fi
}

apply_base_url_patch_if_needed() {
  local patch="$1"
  local file="packages/core/src/core/contentGenerator.ts"

  if grep -q "GOOGLE_GEMINI_BASE_URL" "$file"; then
    echo "Base URL support already exists; skipping $patch"
    return 0
  fi

  apply_patch_idempotent "$patch"
}

mkdir -p "$TEST_RUN_DIR"
cd /testbed

# apply_patch_idempotent /e2e-junit.patch
# apply_base_url_patch_if_needed /hack-base-url.patch

npm ci

unit_status=0
e2e_status=0

npm run test --workspace @google/gemini-cli -- \
  --reporter=junit \
  --outputFile="$TEST_RUN_DIR/cli.xml" \
  src/ui src/gemini.test.tsx || unit_status=$?

npm run test --workspace @google/gemini-cli-core -- \
  --reporter=junit \
  --outputFile="$TEST_RUN_DIR/core.xml" \
  --exclude src/services/sandboxManager.integration.test.ts \
  --exclude src/tools/trackerTools.test.ts \
  --exclude src/utils/pathReader.test.ts || unit_status=$?


# npm run test:integration:sandbox:none || e2e_status=$?

# git restore --source=HEAD --staged --worktree .
#
# if [[ "$unit_status" -ne 0 || "$e2e_status" -ne 0 ]]; then
#   echo "Tests failed: unit=$unit_status e2e=$e2e_status" >&2
#   exit 1
# fi

if [[ "$unit_status" -ne 0 || "$e2e_status" -ne 0 ]]; then
  echo "Tests failed: unit=$unit_status e2e=$e2e_status" >&2
fi

exit 0
