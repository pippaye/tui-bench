#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

cd /testbed
mkdir -p "$TEST_RUN_DIR"
uv sync
source .venv/bin/activate
pytest --cov=posting tests/ --cov-report term-missing --junitxml=${TEST_RUN_DIR}/report.xml || true
