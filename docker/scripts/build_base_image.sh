#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")"; pwd)
CONSTRUCTION_ROOT=$(cd "${SCRIPT_DIR}/.."; pwd)
DOCKER_ROOT=${CONSTRUCTION_ROOT}/docker
WORKDIR=${DOCKER_ROOT}/base
NAME=swe-tui-bench/base

echo "build ${NAME} image"
echo "==========================================================="
docker build \
  --tag ${NAME} \
  --file ${WORKDIR}/Dockerfile \
  ${WORKDIR}
echo "==========================================================="
echo "done"
