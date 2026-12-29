#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")"; pwd)
ROOT=$(cd "${SCRIPT_DIR}/.."; pwd)
INSTANCE=all
PATCH_ONLY=0

while [[ $# -gt 0 ]]; do
  case $1 in
    -h|--help)
      INSTANCE=--help
      shift
      ;;
    --patch-only)
      PATCH_ONLY=1
      shift
      ;;
    *)
      INSTANCE=$1
      shift
      ;;
  esac
done

SOURCE_DIR=${ROOT}/sources
ARTIFACT_ROOT=${ROOT}/artifacts
ISSUE_SPECS=${ISSUE_SPECS:-${SOURCE_DIR}/issue-specs.partial.jsonl}
PR_DETAILS=${PR_DETAILS:-${SOURCE_DIR}/pr-details.jsonl}
REPO_CACHE=/tmp/swe-tui-bench/repos

function usage {
  cat <<EOF
usage: $0 [all|instance-id] [--patch-only]

Build Phase 1 artifacts for swe-tui-bench instances.

Modes:
  default       Select commits from PR merge commit metadata, then write issue-spec.json and patches.
  --patch-only  Read base_commit and fix_commit from existing artifact issue-spec.json, then regenerate patches only.
EOF
}

if [[ ${INSTANCE} == "-h" || ${INSTANCE} == "--help" ]]; then
  usage
  exit 0
fi

if [[ ${PATCH_ONLY} -eq 1 && ${INSTANCE} == "all" ]]; then
  echo "--patch-only requires an instance-id" >&2
  exit 1
fi

function require_cmd {
  local cmd=$1
  if ! command -v ${cmd} >/dev/null 2>&1; then
    echo "missing required command: ${cmd}" >&2
    exit 1
  fi
}

require_cmd git
require_cmd jq

if [[ ! -f ${ISSUE_SPECS} ]]; then
  echo "missing issue specs: ${ISSUE_SPECS}" >&2
  exit 1
fi

if [[ ! -f ${PR_DETAILS} ]]; then
  echo "missing PR details: ${PR_DETAILS}" >&2
  exit 1
fi

mkdir -p ${ARTIFACT_ROOT}
mkdir -p ${REPO_CACHE}

TMP=$(mktemp -d)
trap 'rm -rf ${TMP}' EXIT

function repo_cache_dir {
  local repo=$1
  echo "${REPO_CACHE}/${repo//\//__}"
}

function ensure_repo {
  local repo=$1
  local clone_url=$2
  local repo_dir=$3

  if [[ ! -d ${repo_dir}/.git ]]; then
    echo "clone ${repo}"
    git clone --no-checkout ${clone_url} ${repo_dir}
    return
  fi

  git -C ${repo_dir} remote set-url origin ${clone_url}
}

function fetch_refs {
  local repo_dir=$1
  local pr_number=$2
  local base_ref=$3
  shift 3
  local candidates=("$@")

  git -C ${repo_dir} fetch --no-tags origin "+refs/pull/${pr_number}/head:refs/remotes/swe-tui/pr/${pr_number}" >/dev/null 2>&1 || true

  if [[ -n ${base_ref} && ${base_ref} != "null" ]]; then
    git -C ${repo_dir} fetch --no-tags origin "+refs/heads/${base_ref}:refs/remotes/swe-tui/base/${base_ref}" >/dev/null 2>&1 || true
  fi

  for candidate in "${candidates[@]}"; do
    if [[ -n ${candidate} && ${candidate} != "null" ]]; then
      git -C ${repo_dir} fetch --no-tags origin ${candidate} >/dev/null 2>&1 || true
    fi
  done
}

function has_commit {
  local repo_dir=$1
  local commit=$2
  git -C ${repo_dir} cat-file -e "${commit}^{commit}" >/dev/null 2>&1
}

function is_test_path {
  local path=$1

  [[ ${path} =~ (^|/)(test|tests|e2e|testing|__tests__|__snapshots__)(/|$) ]] && return 0
  [[ ${path} =~ (^|/)snapshots?(/|$) ]] && return 0
  [[ ${path} =~ _test\.go$ ]] && return 0
  [[ ${path} =~ (^|/)test_[^/]+\.rs$ ]] && return 0
  [[ ${path} =~ \.test\. ]] && return 0
  [[ ${path} =~ \.spec\. ]] && return 0
  [[ ${path} =~ \.snap$ ]] && return 0

  return 1
}

function is_risky_path {
  local path=$1

  [[ ${path} =~ (^|/)(docs?|doc|website|web|examples?|scripts?|ci|vendor|generated)(/|$) ]] && return 0
  [[ ${path} =~ (^|/)\.github(/|$) ]] && return 0
  [[ ${path} =~ (^|/)(README|CHANGELOG|LICENSE)(\.[^/]+)?$ ]] && return 0
  [[ ${path} =~ \.(md|rst|txt|adoc|png|jpg|jpeg|gif|svg|lock)$ ]] && return 0

  return 1
}

function split_patch {
  local repo_dir=$1
  local base_commit=$2
  local fixed_commit=$3
  local raw_patch=$4
  local test_patch=$5
  local golden_patch=$6
  local files_json=$7

  local changed_file
  local test_paths=()
  local golden_paths=()
  local risky_paths=()

  git -C ${repo_dir} diff --binary ${base_commit} ${fixed_commit} > ${raw_patch}

  while IFS= read -r -d '' changed_file; do
    if is_test_path "${changed_file}"; then
      test_paths+=("${changed_file}")
    else
      golden_paths+=("${changed_file}")
      if is_risky_path "${changed_file}"; then
        risky_paths+=("${changed_file}")
      fi
    fi
  done < <(git -C ${repo_dir} diff --name-only -z ${base_commit} ${fixed_commit})

  if (( ${#test_paths[@]} > 0 )); then
    git -C ${repo_dir} diff --binary ${base_commit} ${fixed_commit} -- "${test_paths[@]}" > ${test_patch}
  else
    : > ${test_patch}
  fi

  if (( ${#golden_paths[@]} > 0 )); then
    git -C ${repo_dir} diff --binary ${base_commit} ${fixed_commit} -- "${golden_paths[@]}" > ${golden_patch}
  else
    : > ${golden_patch}
  fi

  jq -n \
    --argjson test "$(printf '%s\n' "${test_paths[@]}" | jq -Rsc 'split("\n") | map(select(length > 0))')" \
    --argjson golden "$(printf '%s\n' "${golden_paths[@]}" | jq -Rsc 'split("\n") | map(select(length > 0))')" \
    --argjson risky "$(printf '%s\n' "${risky_paths[@]}" | jq -Rsc 'split("\n") | map(select(length > 0))')" \
    '{test_files: $test, golden_files: $golden, risky_golden_files: $risky}' \
    > ${files_json}
}

function patch_applies {
  local repo_dir=$1
  local base_commit=$2
  local test_patch=$3
  local golden_patch=$4

  git -C ${repo_dir} checkout -f ${base_commit} >/dev/null 2>&1
  git -C ${repo_dir} clean -fdx >/dev/null 2>&1

  if [[ -s ${test_patch} ]]; then
    git -C ${repo_dir} apply --check ${test_patch}
  fi

  if [[ -s ${golden_patch} ]]; then
    git -C ${repo_dir} apply --check ${golden_patch}
  fi
}

function pr_detail_for {
  local repo=$1
  local number=$2
  local output=$3

  jq -c \
    --arg repo "${repo}" \
    --arg number "${number}" \
    'select(.repo_id == $repo and (.pr_number | tostring) == $number)' \
    ${PR_DETAILS} > ${output}

  local count
  count=$(wc -l < ${output})
  if [[ ${count} -ne 1 ]]; then
    echo "expected one PR detail for ${repo}#${number}, found ${count}" >&2
    exit 1
  fi
}

function record_stream {
  if [[ ${INSTANCE} == "all" ]]; then
    jq -c '.' ${ISSUE_SPECS}
    return
  fi

  jq -c --arg instance "${INSTANCE}" 'select(.instance_id == $instance)' ${ISSUE_SPECS}
}

function write_manifest {
  local output=$1
  local instance_id=$2
  local repo_id=$3
  local pr_repo=$4
  local pr_number=$5
  local clone_url=$6
  local buggy_commit=$7
  local buggy_commit_source=$8
  local fixed_commit=$9
  local fixed_commit_source=${10}
  local files_json=${11}

  jq -n \
    --arg schema_version "1.0" \
    --arg instance_id "${instance_id}" \
    --arg repo_id "${repo_id}" \
    --arg pr_repo "${pr_repo}" \
    --arg pr_number "${pr_number}" \
    --arg clone_url "${clone_url}" \
    --arg buggy_commit "${buggy_commit}" \
    --arg buggy_commit_source "${buggy_commit_source}" \
    --arg fixed_commit "${fixed_commit}" \
    --arg fixed_commit_source "${fixed_commit_source}" \
    --slurpfile files ${files_json} \
    '{
      schema_version: $schema_version,
      instance_id: $instance_id,
      repo_id: $repo_id,
      source_pr: {
        repo: $pr_repo,
        number: ($pr_number | tonumber)
      },
      clone_url: $clone_url,
      buggy_commit: $buggy_commit,
      buggy_commit_source: $buggy_commit_source,
      fixed_commit: $fixed_commit,
      fixed_commit_source: $fixed_commit_source,
      files: $files[0],
      artifacts: {
        issue_spec: "issue-spec.json",
        raw_patch: "raw.patch",
        test_patch: "test.patch",
        golden_patch: "golden.patch"
      }
    }' > ${output}
}

function update_issue_spec_patches {
  local issue_spec=$1
  local base_commit=$2
  local fixed_commit=$3
  local test_patch=$4
  local golden_patch=$5

  jq \
    --arg base_commit "${base_commit}" \
    --arg fixed_commit "${fixed_commit}" \
    --rawfile test_patch ${test_patch} \
    --rawfile golden_patch ${golden_patch} \
    '.base_commit = $base_commit
      | .fix_commit = $fixed_commit
      | .test_patch = $test_patch
      | .golden_patch = $golden_patch' \
    ${issue_spec} > ${issue_spec}.tmp
  mv ${issue_spec}.tmp ${issue_spec}
}

function patch_only_one {
  local record=$1
  local work=$2

  local record_file=${work}/record.json
  local pr_file=${work}/pr.jsonl

  printf '%s\n' "${record}" > ${record_file}

  local instance_id
  local repo_id
  local pr_repo
  local pr_number

  instance_id=$(jq -r '.instance_id' ${record_file})
  repo_id=$(jq -r '.repo_id' ${record_file})
  pr_repo=$(jq -r '.meta.issue.source_prs[0].repo' ${record_file})
  pr_number=$(jq -r '.meta.issue.source_prs[0].number | tostring' ${record_file})

  local artifact_dir=${ARTIFACT_ROOT}/${instance_id}
  local issue_spec=${artifact_dir}/issue-spec.json

  if [[ ! -f ${issue_spec} ]]; then
    echo "missing artifact issue spec for --patch-only: ${issue_spec}" >&2
    exit 1
  fi

  local base_commit
  local fixed_commit
  base_commit=$(jq -r '.base_commit // ""' ${issue_spec})
  fixed_commit=$(jq -r '.fix_commit // .fixed_commit // ""' ${issue_spec})

  if [[ -z ${base_commit} || ${base_commit} == "null" ]]; then
    echo "missing base_commit in ${issue_spec}" >&2
    exit 1
  fi

  if [[ -z ${fixed_commit} || ${fixed_commit} == "null" ]]; then
    echo "missing fix_commit in ${issue_spec}" >&2
    exit 1
  fi

  echo "phase1 patch-only ${instance_id}"
  echo "==========================================================="

  pr_detail_for ${pr_repo} ${pr_number} ${pr_file}

  local clone_url
  local base_ref
  local repo_dir

  clone_url=$(jq -r '.github.pull.base.repo.clone_url // .github.pull.head.repo.clone_url // ("https://github.com/" + .repo_id + ".git")' ${pr_file})
  base_ref=$(jq -r '.github.pull.base.ref // ""' ${pr_file})
  repo_dir=$(repo_cache_dir ${repo_id})

  ensure_repo ${repo_id} ${clone_url} ${repo_dir}
  fetch_refs ${repo_dir} ${pr_number} ${base_ref} ${base_commit} ${fixed_commit}

  if ! has_commit ${repo_dir} ${base_commit}; then
    echo "base commit not available after fetch: ${base_commit}" >&2
    exit 1
  fi

  if ! has_commit ${repo_dir} ${fixed_commit}; then
    echo "fixed commit not available after fetch: ${fixed_commit}" >&2
    exit 1
  fi

  split_patch \
    ${repo_dir} \
    ${base_commit} \
    ${fixed_commit} \
    ${artifact_dir}/raw.patch \
    ${artifact_dir}/test.patch \
    ${artifact_dir}/golden.patch \
    ${artifact_dir}/files.json

  if [[ ! -s ${artifact_dir}/golden.patch ]]; then
    echo "empty golden patch for ${instance_id}" >&2
    exit 1
  fi

  patch_applies ${repo_dir} ${base_commit} ${artifact_dir}/test.patch ${artifact_dir}/golden.patch

  local base_source="manual"
  local fixed_source="manual"
  if [[ -f ${artifact_dir}/manifest.json ]]; then
    base_source=$(jq -r '.buggy_commit_source // "manual"' ${artifact_dir}/manifest.json)
    fixed_source=$(jq -r '.fixed_commit_source // "manual"' ${artifact_dir}/manifest.json)
  fi

  write_manifest \
    ${artifact_dir}/manifest.json \
    ${instance_id} \
    ${repo_id} \
    ${pr_repo} \
    ${pr_number} \
    ${clone_url} \
    ${base_commit} \
    ${base_source} \
    ${fixed_commit} \
    ${fixed_source} \
    ${artifact_dir}/files.json

  update_issue_spec_patches \
    ${issue_spec} \
    ${base_commit} \
    ${fixed_commit} \
    ${artifact_dir}/test.patch \
    ${artifact_dir}/golden.patch

  echo "base ${base_commit} (${base_source})"
  echo "fixed ${fixed_commit} (${fixed_source})"
  echo "write ${artifact_dir}"
  echo "done"
}

function build_one {
  local record=$1
  local work=$2

  local record_file=${work}/record.json
  local pr_file=${work}/pr.jsonl
  local candidates_file=${work}/candidates.tsv

  printf '%s\n' "${record}" > ${record_file}

  local instance_id
  local repo_id
  local pr_repo
  local pr_number

  instance_id=$(jq -r '.instance_id' ${record_file})
  repo_id=$(jq -r '.repo_id' ${record_file})
  pr_repo=$(jq -r '.meta.issue.source_prs[0].repo' ${record_file})
  pr_number=$(jq -r '.meta.issue.source_prs[0].number | tostring' ${record_file})

  if [[ -z ${instance_id} || ${instance_id} == "null" ]]; then
    echo "record missing instance_id" >&2
    exit 1
  fi

  echo "phase1 ${instance_id}"
  echo "==========================================================="

  pr_detail_for ${pr_repo} ${pr_number} ${pr_file}

  local artifact_dir=${ARTIFACT_ROOT}/${instance_id}
  mkdir -p ${artifact_dir}

  jq '.' ${record_file} > ${artifact_dir}/issue-spec.json

  local clone_url
  local base_ref
  local repo_dir

  clone_url=$(jq -r '.github.pull.base.repo.clone_url // .github.pull.head.repo.clone_url // ("https://github.com/" + .repo_id + ".git")' ${pr_file})
  base_ref=$(jq -r '.github.pull.base.ref // ""' ${pr_file})
  repo_dir=$(repo_cache_dir ${repo_id})

  {
    local merge_base
    local merge_fixed

    merge_base=$(jq -r '.github.base_commit_candidates[]? | select(.source == "merge_commit_first_parent") | .sha' ${pr_file} | head -n 1)
    merge_fixed=$(jq -r '.github.merge_commit.sha // ""' ${pr_file})

    if [[ -z ${merge_base} || ${merge_base} == "null" ]]; then
      echo "missing merge_commit_first_parent for ${instance_id}" >&2
      exit 1
    fi

    if [[ -z ${merge_fixed} || ${merge_fixed} == "null" ]]; then
      echo "missing merge_commit.sha for ${instance_id}" >&2
      exit 1
    fi

    printf 'merge_commit_first_parent\t%s\t%s\tmerge_commit_sha\n' ${merge_base} ${merge_fixed}
  } > ${candidates_file}

  mapfile -t candidate_shas < <(cut -f2 ${candidates_file})
  mapfile -t candidate_fixed_shas < <(cut -f3 ${candidates_file})
  candidate_fetch_shas=("${candidate_shas[@]}" "${candidate_fixed_shas[@]}")

  ensure_repo ${repo_id} ${clone_url} ${repo_dir}
  fetch_refs ${repo_dir} ${pr_number} ${base_ref} "${candidate_fetch_shas[@]}"

  local selected_commit=""
  local selected_source=""
  local selected_fixed_commit=""
  local selected_fixed_source=""
  local candidate_source
  local candidate_sha
  local candidate_fixed_sha
  local candidate_fixed_source

  while IFS=$'\t' read -r candidate_source candidate_sha candidate_fixed_sha candidate_fixed_source; do
    if [[ -z ${candidate_sha} || ${candidate_sha} == "null" ]]; then
      continue
    fi

    if ! has_commit ${repo_dir} ${candidate_sha}; then
      echo "skip unavailable base candidate ${candidate_sha} (${candidate_source})"
      continue
    fi

    if [[ -z ${candidate_fixed_sha} || ${candidate_fixed_sha} == "null" ]]; then
      echo "skip candidate with empty fixed commit ${candidate_sha} (${candidate_source})"
      continue
    fi

    if ! has_commit ${repo_dir} ${candidate_fixed_sha}; then
      echo "skip unavailable fixed candidate ${candidate_fixed_sha} (${candidate_fixed_source})"
      continue
    fi

    local candidate_dir=${work}/${candidate_sha}
    mkdir -p ${candidate_dir}

    split_patch \
      ${repo_dir} \
      ${candidate_sha} \
      ${candidate_fixed_sha} \
      ${candidate_dir}/raw.patch \
      ${candidate_dir}/test.patch \
      ${candidate_dir}/golden.patch \
      ${candidate_dir}/files.json

    if [[ ! -s ${candidate_dir}/golden.patch ]]; then
      echo "skip candidate with empty golden patch ${candidate_sha} (${candidate_source})"
      continue
    fi

    if patch_applies ${repo_dir} ${candidate_sha} ${candidate_dir}/test.patch ${candidate_dir}/golden.patch; then
      selected_commit=${candidate_sha}
      selected_source=${candidate_source}
      selected_fixed_commit=${candidate_fixed_sha}
      selected_fixed_source=${candidate_fixed_source}
      cp ${candidate_dir}/raw.patch ${artifact_dir}/raw.patch
      cp ${candidate_dir}/test.patch ${artifact_dir}/test.patch
      cp ${candidate_dir}/golden.patch ${artifact_dir}/golden.patch
      cp ${candidate_dir}/files.json ${artifact_dir}/files.json
      break
    fi

    echo "skip non-applying base candidate ${candidate_sha} (${candidate_source})"
  done < ${candidates_file}

  if [[ -z ${selected_commit} ]]; then
    echo "no usable base commit for ${instance_id}" >&2
    exit 1
  fi

  write_manifest \
    ${artifact_dir}/manifest.json \
    ${instance_id} \
    ${repo_id} \
    ${pr_repo} \
    ${pr_number} \
    ${clone_url} \
    ${selected_commit} \
    ${selected_source} \
    ${selected_fixed_commit} \
    ${selected_fixed_source} \
    ${artifact_dir}/files.json

  update_issue_spec_patches \
    ${artifact_dir}/issue-spec.json \
    ${selected_commit} \
    ${selected_fixed_commit} \
    ${artifact_dir}/test.patch \
    ${artifact_dir}/golden.patch

  echo "base ${selected_commit} (${selected_source})"
  echo "fixed ${selected_fixed_commit} (${selected_fixed_source})"
  echo "write ${artifact_dir}"
  echo "done"
}

records_file=${TMP}/records.jsonl
record_stream > ${records_file}

record_count=$(wc -l < ${records_file})
if [[ ${record_count} -eq 0 ]]; then
  echo "no matching records for ${INSTANCE}" >&2
  exit 1
fi

while IFS= read -r record; do
  instance_id=$(printf '%s\n' "${record}" | jq -r '.instance_id')
  work=${TMP}/${instance_id}
  mkdir -p ${work}
  if [[ ${PATCH_ONLY} -eq 1 ]]; then
    patch_only_one "${record}" ${work}
  else
    build_one "${record}" ${work}
  fi
done < ${records_file}
