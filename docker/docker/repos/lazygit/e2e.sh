#!/usr/bin/env bash
set -u

echo "Running lazygit integration tests with $(git --version)" >&2

backup=""
if test -f ~/.gitconfig; then
  backup=~/.gitconfig.lazygit.bak
  mv ~/.gitconfig "$backup"
fi

restore() {
  rm -f ~/.gitconfig
  if test -n "$backup" && test -f "$backup"; then
    mv "$backup" ~/.gitconfig
  fi
}
trap restore EXIT

cp test/global_git_config ~/.gitconfig

set +e


gotestsum --format=testname --junitfile="${TEST_RUN_DIR}/e2e.xml" \
  -- \
  -count=1 \
  -parallel=1 \
  -timeout=20m \
  pkg/integration/clients/*.go \
  || true
