#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

export VITEST_MAX_WORKERS=$(nproc)
export GEMINI_API_KEY=AIzaSyAtikPITVyIHwzosFz4C_VwCXAWIXzA5Gk

npm run test --workspace @google/gemini-cli \
  -- src/ui src/gemini.test.tsx

npm run test --workspace @google/gemini-cli-core -- \
  --exclude src/services/sandboxManager.integration.test.ts \
  --exclude src/tools/trackerTools.test.ts \
  --exclude src/utils/pathReader.test.ts

# Requires a valid API key configuration
npm run test:integration:sandbox:none || true
