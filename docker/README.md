# Instance building

Containerized build and validation toolchain for TUIBench and its evaluation harnesses. This directory manages Docker images (base -> language -> repository -> instance),
instance packaging, differential oracle calibration, and test selector extraction.

| Path | Contents |
|---|---|
| `docker/base/Dockerfile` | Global dependencies. |
| `docker/per-lang/<lang>/Dockerfile` | Language-level dependencies. |
| `docker/repos/<repo>/` | Repository-level dependencies and test scripts. |
| `docker/Dockerfile` | Instance-level image, one per benchmark instance. |
| `docker/openhand.Dockerfile` | OpenHands runtime image. |
| `scripts/` | Image building, instance packaging, oracle calibration and selector export. |

## Scripts

| Script | Purpose |
|---|---|
| `build_base_image.sh` | Build the base image from `docker/base/`. |
| `build_language_images.sh` | Build the per-language images from `docker/per-lang/`. |
| `build_repository_images.sh` | Build the per-repository images from `docker/repos/`. |
| `build_instance_images.sh` | Build `swe-tui-bench/<instance-id>` images from `../data/datasets.jsonl.zst` (override with `DATASET_FILE`; `.jsonl` also accepted). |
| `package_issue_instances.sh` | Phase 1: freeze instance artifacts (issue spec, commits, `test.patch`, `golden.patch`). |
| `calibrate_oracle_tests.py` | Phase 2: repeated runs to calibrate fail-to-pass / pass-to-pass tests. |
| `check_oracle_selectors.py` | Check that calibrated test selectors resolve in the JUnit output. |
| `export_oracle_selectors.py` | Export the final selectors. |

Image chain:

```bash
bash scripts/build_base_image.sh
bash scripts/build_language_images.sh
bash scripts/build_repository_images.sh
bash scripts/build_instance_images.sh
```

Prebuilt instance images are published on GHCR as `ghcr.io/pippaye/tui-bench:<instance_id>` (pulled automatically by `evaluate.py`).

Packaging reads its inputs from `ISSUE_SPECS` and `PR_DETAILS` and writes to `artifacts/` in this directory:

```bash
ISSUE_SPECS=issue-specs.jsonl PR_DETAILS=pr-details.jsonl \
  bash scripts/package_issue_instances.sh all
python3 scripts/calibrate_oracle_tests.py all --runs 3   # CONTAINER_ENGINE=podman (default) or docker
```

## Packaging

- `fix_commit` is the merge commit of the fixing PR; `base_commit` is its first parent.
- `git diff --binary base_commit fix_commit` is split by path into `test.patch` and `golden.patch`. A file goes
  to `test.patch` if it is under a `test/`, `tests/`, `e2e/`, `testing/`, `__tests__/`, `__snapshots__/` or
  `snapshot(s)/` directory, or matches `*_test.go`, `test_*.rs`, `*.test.*`, `*.spec.*` or `*.snap`; every
  other file goes to `golden.patch`.
- Both patches must apply to `base_commit` (`git apply --check`), and `golden.patch` must be non-empty.

Per-instance output in `artifacts/<instance-id>/`:

| File | Contents |
|---|---|
| `issue-spec.json` | Task given to the agent, with `base_commit` and `fix_commit`. |
| `manifest.json` | Commit provenance and patch file names. |
| `raw.patch`, `test.patch`, `golden.patch` | Full diff and its two parts. |
| `verification/` | Logs and JUnit XML of each calibration run. |
| `fail2pass.candidates.json`, `pass2pass.candidates.json` | Calibrated F2P / P2P tests. |
| `f2p.json`, `p2p.json` | Selectors written by `export_oracle_selectors.py`. |

These intermediate directories are not committed to the public repository.

## Calibration

`calibrate_oracle_tests.py` runs the repository test suite in the per-repository image
(`swe-tui-bench/per-repo/<repo>`, instance directory mounted at `/opt/swe-tui/artifacts`), alternating the
buggy state (`base_commit` + `test.patch`) and the fixed state (+ `golden.patch`) three times each. A test
whose status differs between runs of the same state is flaky and dropped. Of the remaining tests, those that
fail in every buggy run and pass in every fixed run are F2P; those that pass in all runs are P2P.

## Evaluation images

`build_instance_images.sh` builds one image per instance from `docker/Dockerfile`: the repository is checked
out at `base_commit` and its git history is replaced by a single commit, so neither later commits nor
`test.patch` / `golden.patch` are in the image. The harnesses apply `test.patch` only when verifying a
prediction.
