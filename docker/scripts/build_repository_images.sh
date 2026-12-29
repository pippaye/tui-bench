#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")"; pwd)
CONSTRUCTION_ROOT=$(cd "${SCRIPT_DIR}/.."; pwd)
DOCKER_ROOT=${CONSTRUCTION_ROOT}/docker
REPO=${1:-all}

function build_for {
  local repo=$1
  WORKDIR=${DOCKER_ROOT}/repos/${repo}
  NAME=swe-tui-bench/per-repo/${repo}
  echo "build ${NAME} image"
  echo "==========================================================="
  docker build \
    --tag ${NAME} \
    --file ${WORKDIR}/Dockerfile \
    ${WORKDIR}
  echo "==========================================================="
  echo "done"
}


if [[ ${REPO} == "all" ]]; then
  for repo in $(ls ${DOCKER_ROOT}/repos); do
    build_for ${repo}
  done
else
  build_for ${REPO}
fi
