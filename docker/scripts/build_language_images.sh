#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")"; pwd)
CONSTRUCTION_ROOT=$(cd "${SCRIPT_DIR}/.."; pwd)
DOCKER_ROOT=${CONSTRUCTION_ROOT}/docker
LANG=${1:-all}


function build_for {
  local lang=$1
  WORKDIR=${DOCKER_ROOT}/per-lang/${lang}
  NAME=swe-tui-bench/per-lang/${lang}
  echo "build ${NAME} image"
  echo "==========================================================="
  docker build \
    --tag ${NAME} \
    --file ${WORKDIR}/Dockerfile \
    ${WORKDIR}
  echo "==========================================================="
  echo "done"
}

if [[ ${LANG} == "all" ]]; then
  for lang in $(ls ${DOCKER_ROOT}/per-lang); do
    build_for ${lang}
  done
else
  build_for ${LANG}
fi
