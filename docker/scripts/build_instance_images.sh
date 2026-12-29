#!/usr/bin/env bash
set -eEuo pipefail
shopt -s nullglob

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")"; pwd)
CONSTRUCTION_ROOT=$(cd "${SCRIPT_DIR}/.."; pwd)
ARTIFACT_ROOT=$(cd "${CONSTRUCTION_ROOT}/../.."; pwd)
DOCKER_ROOT=${CONSTRUCTION_ROOT}/docker
DATASET_FILE=${DATASET_FILE:-${ARTIFACT_ROOT}/datasets.jsonl.zst}
BASE_IMAGE_TAG=${BASE_IMAGE_TAG:-latest}
INSTANCE_IMAGE_TAG=${INSTANCE_IMAGE_TAG:-}
BUILDER=${BUILDER:-docker}

function usage {
  cat <<EOF
usage: $0 [all|instance-id...]

Build per-instance swe-tui-bench images from dataset records.

Environment:
  DATASET_FILE         Dataset JSONL file (.jsonl or .jsonl.zst). Default: ${ARTIFACT_ROOT}/datasets.jsonl.zst
  BASE_IMAGE_TAG       Tag for per-repo base images. Default: latest
  INSTANCE_IMAGE_TAG   Optional tag for generated instance images.
  BUILDER              Container builder command. Default: docker
EOF
}

function require_cmd {
  local cmd=$1
  if ! command -v "${cmd}" >/dev/null 2>&1; then
    echo "missing required command: ${cmd}" >&2
    exit 1
  fi
}

function lowercase {
  tr '[:upper:]' '[:lower:]'
}

function instance_image_name {
  local instance_id=$1
  local image_instance_id
  image_instance_id=$(printf '%s' "${instance_id}" | lowercase)

  if [[ -n ${INSTANCE_IMAGE_TAG} ]]; then
    printf 'swe-tui-bench/%s:%s\n' "${image_instance_id}" "${INSTANCE_IMAGE_TAG}"
  else
    printf 'swe-tui-bench/%s\n' "${image_instance_id}"
  fi
}

function dataset_label {
  local label=${DATASET_FILE}

  if [[ ${label} == "${CONSTRUCTION_ROOT}/"* ]]; then
    label=${label#${CONSTRUCTION_ROOT}/}
  fi

  printf '%s\n' "${label}"
}

function dataset_cat {
  if [[ ${DATASET_FILE} == *.zst ]]; then
    zstd -dcf "${DATASET_FILE}"
  else
    cat "${DATASET_FILE}"
  fi
}

function dataset_record_fields {
  local target=$1

  dataset_cat | jq -r --arg target "${target}" '
    select(.instance_id == $target)
    | [
        (.instance_id // ""),
        (.repo_id // .repo // ""),
        (.buggy_commit // .base_commit // "")
      ]
    | @tsv
  '
}

function build_for {
  local target=$1

  local fields
  local record_count
  local instance_id
  local repo_id
  local buggy_commit
  local repo_name
  local repo_slug
  local base_image_name
  local image_name
  local dataset_source

  fields=$(dataset_record_fields "${target}")
  record_count=$(printf '%s\n' "${fields}" | sed '/^$/d' | wc -l | tr -d '[:space:]')

  if [[ ${record_count} -eq 0 ]]; then
    echo "missing instance in dataset: ${target}" >&2
    exit 1
  fi

  if [[ ${record_count} -gt 1 ]]; then
    echo "duplicate instance_id in ${DATASET_FILE}: ${target}" >&2
    exit 1
  fi

  IFS=$'\t' read -r instance_id repo_id buggy_commit <<< "${fields}"

  if [[ -z ${instance_id} || ${instance_id} == "null" ]]; then
    echo "missing instance_id in ${DATASET_FILE} for ${target}" >&2
    exit 1
  fi

  if [[ -z ${repo_id} || ${repo_id} == "null" || ${repo_id} != */* ]]; then
    echo "invalid repo_id in ${DATASET_FILE} for ${target}: ${repo_id}" >&2
    exit 1
  fi

  if [[ -z ${buggy_commit} || ${buggy_commit} == "null" ]]; then
    echo "missing buggy/base commit in ${DATASET_FILE} for ${target}" >&2
    exit 1
  fi

  repo_name=${repo_id##*/}
  repo_slug=$(printf '%s' "${repo_name}" | lowercase)
  base_image_name=swe-tui-bench/per-repo/${repo_slug}
  image_name=$(instance_image_name "${instance_id}")
  dataset_source=$(dataset_label)

  echo "build ${image_name} image"
  echo "base ${base_image_name}:${BASE_IMAGE_TAG}"
  echo "instance ${instance_id}"
  echo "buggy ${buggy_commit}"
  echo "==========================================================="
  "${BUILDER}" build \
    --tag "${image_name}" \
    --label "org.swe-tui-bench.instance-id=${instance_id}" \
    --label "org.swe-tui-bench.repo-id=${repo_id}" \
    --label "org.swe-tui-bench.buggy-commit=${buggy_commit}" \
    --label "org.swe-tui-bench.dataset-file=${dataset_source}" \
    --build-arg "BASE_IMAGE_NAME=${base_image_name}" \
    --build-arg "BASE_IMAGE_TAG=${BASE_IMAGE_TAG}" \
    --build-arg "BUGGY_COMMIT=${buggy_commit}" \
    --file "${DOCKER_ROOT}/Dockerfile" \
    "${DOCKER_ROOT}"
  echo "==========================================================="
  echo "done"
}

function build_all {
  local found=0
  local instance_id

  while IFS= read -r instance_id; do
    [[ -n ${instance_id} ]] || continue
    found=1
    build_for "${instance_id}"
  done < <(dataset_cat | jq -r '.instance_id // empty')

  if [[ ${found} -eq 0 ]]; then
    echo "no instances found in ${DATASET_FILE}" >&2
    exit 1
  fi
}

if [[ ${1:-} == "-h" || ${1:-} == "--help" ]]; then
  usage
  exit 0
fi

require_cmd jq
require_cmd "${BUILDER}"
if [[ ${DATASET_FILE} == *.zst ]]; then
  require_cmd zstd
fi

if [[ ! -f ${DATASET_FILE} ]]; then
  echo "missing dataset file: ${DATASET_FILE}" >&2
  exit 1
fi

if [[ $# -eq 0 ]]; then
  set -- all
fi

for target in "$@"; do
  if [[ ${target} == "all" ]]; then
    build_all
  else
    build_for "${target}"
  fi
done
