#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

go test ./... -json
