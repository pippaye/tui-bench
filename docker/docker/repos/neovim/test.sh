#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

mkdir -p "${TEST_RUN_DIR}"

make CMAKE_BUILD_TYPE=RelWithDebInfo
export TEST_COLORS=0
export TEST_JUNIT_DIR="${TEST_RUN_DIR}"

extra_test_args="${TEST_ARGS:-}"
extra_busted_args="${BUSTED_ARGS:-}"

unset BUSTED_ARGS
unset TEST_ARGS

if grep -qs 'test/runner.lua' cmake/RunTests.cmake; then
  export TEST_ARGS="${extra_test_args:+${extra_test_args} }--lpath=/?.lua"
else
  export BUSTED_ARGS="-o /reporter.lua${extra_busted_args:+ ${extra_busted_args}}"
fi

status=0

make functionaltest || status=$?
make unittest || status=$?

exit "${status}" || true
