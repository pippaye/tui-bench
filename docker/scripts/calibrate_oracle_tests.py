#!/usr/bin/env python3
"""Run Phase 2 calibration for swe-tui-bench instances."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.progress import (
    BarColumn,
    TaskID,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)
from rich.table import Table


SCRIPT_DIR = Path(__file__).resolve().parent
CONSTRUCTION_ROOT = SCRIPT_DIR.parent
DEFAULT_ARTIFACTS_ROOT = CONSTRUCTION_ROOT / "artifacts"
ARTIFACT_MOUNT = "/opt/swe-tui/artifacts"
ENGINE = os.environ.get("CONTAINER_ENGINE", "podman")  # podman or docker
DEFAULT_CACHE_VOLUME = "swe-tui-cache"
DEFAULT_CACHE_MOUNT = "/opt/swe-tui/cache"
DEFAULT_IMAGE_PREFIX = "swe-tui-bench/per-repo"
DEFAULT_IMAGE_TAG = "latest"
DEFAULT_TIMEOUT_SECONDS = 3600

CONTAINER_SCRIPT = r"""
set -Eeuo pipefail

cd /testbed
mkdir -p "${PHASE2_RUN_DIR}" "${TEST_RUN_DIR}"

git reset --hard
git clean -fd
git checkout -f "${PHASE2_BUGGY_COMMIT}"
git reset --hard "${PHASE2_BUGGY_COMMIT}"
git clean -fd

if [[ -s "${PHASE2_ARTIFACT_DIR}/test.patch" ]]; then
  git apply "${PHASE2_ARTIFACT_DIR}/test.patch"
fi

if [[ "${PHASE2_STATE}" == "fixed" && -s "${PHASE2_ARTIFACT_DIR}/golden.patch" ]]; then
  git apply "${PHASE2_ARTIFACT_DIR}/golden.patch"
fi

git rev-parse HEAD > "${PHASE2_RUN_DIR}/repo-head.txt"
git status --short > "${PHASE2_RUN_DIR}/git-status.txt"

test_status=0
timeout "${PHASE2_TIMEOUT_SECONDS}s" test.sh || test_status=$?
printf "%s\n" "${test_status}" > "${PHASE2_RUN_DIR}/test-status.txt"
if [[ "${test_status}" == "124" ]]; then
  exit 124
fi
exit 0
""".strip()


STATUS_ORDER = {
    "PASS": 0,
    "SKIP": 1,
    "FAIL": 2,
    "ERROR": 3,
}


@dataclass(frozen=True)
class RunSpec:
    run_id: str
    state: str
    iteration: int


@dataclass
class TestResult:
    test: str
    classname: str
    name: str
    status: str
    junit_files: set[str] = field(default_factory=set)
    testcases: list[str] = field(default_factory=list)


@dataclass
class RunResult:
    spec: RunSpec
    run_dir: Path
    returncode: int | None
    timed_out: bool
    host_timeout: bool
    duration_seconds: float
    tests: dict[str, TestResult]
    junit_files: list[str]
    error: str | None


@dataclass
class InstancePlan:
    instance_id: str
    artifact_dir: Path
    manifest: dict[str, Any]
    repo_id: str
    repo_name: str
    image: str
    buggy_commit: str
    fixed_commit: str


class Phase2Error(RuntimeError):
    pass


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def load_json(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError as exc:
        raise Phase2Error(f"missing file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise Phase2Error(f"invalid JSON in {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise Phase2Error(f"expected object JSON in {path}")
    return data


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, sort_keys=True)
        f.write("\n")


def read_text_if_exists(path: Path) -> str | None:
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8", errors="replace").strip()


def ensure_file(path: Path, label: str) -> None:
    if not path.is_file():
        raise Phase2Error(f"missing {label}: {path}")


def repo_name_from_repo_id(repo_id: str) -> str:
    if "/" not in repo_id:
        raise Phase2Error(f"invalid repo_id: {repo_id!r}")
    repo_name = repo_id.rsplit("/", 1)[1]
    if not repo_name:
        raise Phase2Error(f"invalid repo_id: {repo_id!r}")
    return repo_name


def image_name(prefix: str, repo_name: str, tag: str) -> str:
    repository = f"{prefix.rstrip('/')}/{repo_name}".lower()
    return f"{repository}:{tag}"


def build_instance_plan(
    artifact_dir: Path,
    image_prefix: str,
    image_tag: str,
) -> InstancePlan:
    manifest = load_json(artifact_dir / "manifest.json")
    instance_id = str(manifest.get("instance_id") or artifact_dir.name)
    repo_id = str(manifest.get("repo_id") or "")
    buggy_commit = str(manifest.get("buggy_commit") or "")
    fixed_commit = str(manifest.get("fixed_commit") or "")

    if not repo_id:
        raise Phase2Error(f"{artifact_dir}: manifest missing repo_id")
    if not buggy_commit:
        raise Phase2Error(f"{artifact_dir}: manifest missing buggy_commit")
    if not fixed_commit:
        raise Phase2Error(f"{artifact_dir}: manifest missing fixed_commit")

    ensure_file(artifact_dir / "test.patch", "test patch")
    ensure_file(artifact_dir / "golden.patch", "golden patch")

    repo_name = repo_name_from_repo_id(repo_id)
    return InstancePlan(
        instance_id=instance_id,
        artifact_dir=artifact_dir,
        manifest=manifest,
        repo_id=repo_id,
        repo_name=repo_name,
        image=image_name(image_prefix, repo_name, image_tag),
        buggy_commit=buggy_commit,
        fixed_commit=fixed_commit,
    )


def list_instance_dirs(artifacts_root: Path, targets: list[str]) -> list[Path]:
    if not artifacts_root.is_dir():
        raise Phase2Error(f"missing artifacts root: {artifacts_root}")

    if targets == ["all"]:
        dirs = [
            path
            for path in artifacts_root.iterdir()
            if path.is_dir() and (path / "manifest.json").is_file()
        ]
        return sorted(dirs, key=lambda p: p.name)

    dirs: list[Path] = []
    for target in targets:
        artifact_dir = artifacts_root / target
        if not artifact_dir.is_dir():
            raise Phase2Error(f"missing instance artifact directory: {artifact_dir}")
        dirs.append(artifact_dir)
    return dirs


def run_sequence(runs: int) -> list[RunSpec]:
    sequence: list[RunSpec] = []
    for index in range(1, runs + 1):
        sequence.append(RunSpec(run_id=f"A{index}", state="buggy", iteration=index))
        sequence.append(RunSpec(run_id=f"B{index}", state="fixed", iteration=index))
    return sequence


def strip_namespace(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def testcase_status(testcase: ET.Element) -> str:
    status = "PASS"
    for child in testcase:
        tag = strip_namespace(child.tag)
        if tag == "error":
            return "ERROR"
        if tag == "failure":
            status = "FAIL"
        elif tag == "skipped" and status == "PASS":
            status = "SKIP"
    return status


def serialize_testcase_xml(testcase: ET.Element) -> str:
    return ET.tostring(testcase, encoding="unicode", short_empty_elements=True)


def merge_status(left: str, right: str) -> str:
    return left if STATUS_ORDER[left] >= STATUS_ORDER[right] else right


def parse_junit_dir(junit_dir: Path, run_dir: Path) -> tuple[dict[str, TestResult], list[str], str | None]:
    tests: dict[str, TestResult] = {}
    parse_errors: list[str] = []
    junit_files = sorted(junit_dir.rglob("*.xml")) if junit_dir.exists() else []

    for junit_file in junit_files:
        rel_file = str(junit_file.relative_to(run_dir))
        try:
            root = ET.parse(junit_file).getroot()
        except ET.ParseError as exc:
            parse_errors.append(f"{rel_file}: {exc}")
            continue

        for testcase in root.iter():
            if strip_namespace(testcase.tag) != "testcase":
                continue
            classname = testcase.attrib.get("classname", "")
            name = testcase.attrib.get("name", "")
            test_id = f"{classname}::{name}"
            status = testcase_status(testcase)
            testcase_xml = serialize_testcase_xml(testcase)
            existing = tests.get(test_id)
            if existing is None:
                tests[test_id] = TestResult(
                    test=test_id,
                    classname=classname,
                    name=name,
                    status=status,
                    junit_files={rel_file},
                    testcases=[testcase_xml],
                )
            else:
                existing.status = merge_status(existing.status, status)
                existing.junit_files.add(rel_file)
                existing.testcases.append(testcase_xml)

    if parse_errors:
        return tests, [str(path.relative_to(run_dir)) for path in junit_files], "; ".join(parse_errors)
    return tests, [str(path.relative_to(run_dir)) for path in junit_files], None


def docker_command(
    plan: InstancePlan,
    spec: RunSpec,
    cache_volume: str,
    cache_mount: str,
    timeout_seconds: int,
) -> list[str]:
    container_run_dir = f"{ARTIFACT_MOUNT}/verification/runs/{spec.run_id}"
    return [
        ENGINE,
        "run",
        "--rm",
        "-v",
        f"{plan.artifact_dir}:{ARTIFACT_MOUNT}",
        "-v",
        f"{cache_volume}:{cache_mount}",
        "-e",
        f"TEST_RUN_DIR={container_run_dir}/junit",
        "-e",
        f"PHASE2_RUN_DIR={container_run_dir}",
        "-e",
        f"PHASE2_ARTIFACT_DIR={ARTIFACT_MOUNT}",
        "-e",
        f"PHASE2_BUGGY_COMMIT={plan.buggy_commit}",
        "-e",
        f"PHASE2_STATE={spec.state}",
        "-e",
        f"PHASE2_TIMEOUT_SECONDS={timeout_seconds}",
        plan.image,
        "bash",
        "-lc",
        CONTAINER_SCRIPT,
    ]


def command_for_metadata(command: list[str]) -> list[str]:
    redacted = []
    for item in command:
        redacted.append(item)
    return redacted


def shell_join(command: list[str]) -> str:
    return " ".join(shlex_quote(part) for part in command)


def emit_text_block(console: Console, title: str, text: str) -> None:
    console.print(title, markup=False, highlight=False)
    if text:
        console.print(
            text,
            end="" if text.endswith("\n") else "\n",
            markup=False,
            highlight=False,
            soft_wrap=True,
        )
    else:
        console.print("(empty)", markup=False, highlight=False)


def emit_run_header(console: Console, plan: InstancePlan, spec: RunSpec, command: list[str]) -> None:
    console.rule(f"{plan.instance_id} {spec.run_id} {spec.state}")
    emit_text_block(console, "[command]", f"$ {shell_join(command)}\n")
    emit_text_block(console, "[docker]", f"$ {shell_join(command)}\n")


def emit_exit_code(
    console: Console,
    returncode: int | None,
    host_timeout: bool,
    label: str | None = None,
) -> None:
    title = f"[exit code {label}]" if label else "[exit code]"
    if host_timeout:
        console.print(f"{title}\nhost-timeout", markup=False, highlight=False)
    else:
        console.print(f"{title}\n{returncode}", markup=False, highlight=False)


def emit_stream_line(console: Console, lock: threading.Lock, label: str, line: str) -> None:
    with lock:
        console.print(
            f"[container {label}] {line}",
            end="" if line.endswith("\n") else "\n",
            markup=False,
            highlight=False,
            soft_wrap=True,
        )


def stream_process_output(
    stream: Any,
    label: str,
    chunks: list[str],
    console: Console,
    lock: threading.Lock,
) -> None:
    try:
        for line in iter(stream.readline, ""):
            chunks.append(line)
            emit_stream_line(console, lock, label, line)
    finally:
        stream.close()


def run_docker_streaming(
    command: list[str],
    host_timeout_seconds: int,
    console: Console,
    output_label: str | None = None,
    console_lock: threading.Lock | None = None,
) -> tuple[int | None, bool, str, str]:
    stdout_chunks: list[str] = []
    stderr_chunks: list[str] = []
    print_lock = console_lock or threading.Lock()
    stdout_label = f"{output_label} stdout" if output_label else "stdout"
    stderr_label = f"{output_label} stderr" if output_label else "stderr"

    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    stdout_thread = threading.Thread(
        target=stream_process_output,
        args=(process.stdout, stdout_label, stdout_chunks, console, print_lock),
        daemon=True,
    )
    stderr_thread = threading.Thread(
        target=stream_process_output,
        args=(process.stderr, stderr_label, stderr_chunks, console, print_lock),
        daemon=True,
    )
    stdout_thread.start()
    stderr_thread.start()

    host_timeout = False
    returncode: int | None
    try:
        returncode = process.wait(timeout=host_timeout_seconds)
    except subprocess.TimeoutExpired:
        host_timeout = True
        process.kill()
        process.wait()
        returncode = None

    stdout_thread.join()
    stderr_thread.join()

    if not stdout_chunks:
        emit_stream_line(console, print_lock, stdout_label, "(empty)")
    if not stderr_chunks:
        emit_stream_line(console, print_lock, stderr_label, "(empty)")

    return returncode, host_timeout, "".join(stdout_chunks), "".join(stderr_chunks)


def run_one_state(
    plan: InstancePlan,
    spec: RunSpec,
    args: argparse.Namespace,
    console: Console,
    console_lock: threading.Lock | None = None,
) -> RunResult:
    verification_root = plan.artifact_dir / "verification"
    run_dir = verification_root / "runs" / spec.run_id
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    command = docker_command(
        plan=plan,
        spec=spec,
        cache_volume=args.cache_volume,
        cache_mount=args.cache_mount,
        timeout_seconds=args.timeout_seconds,
    )
    if console_lock is None:
        emit_run_header(console, plan, spec, command)
    else:
        with console_lock:
            emit_run_header(console, plan, spec, command)

    metadata: dict[str, Any] = {
        "instance_id": plan.instance_id,
        "repo_id": plan.repo_id,
        "image": plan.image,
        "run_id": spec.run_id,
        "state": spec.state,
        "iteration": spec.iteration,
        "buggy_commit": plan.buggy_commit,
        "fixed_commit": plan.fixed_commit,
        "applied_patches": ["test.patch"] + (["golden.patch"] if spec.state == "fixed" else []),
        "command": command_for_metadata(command),
        "timeout_seconds": args.timeout_seconds,
        "cache_volume": args.cache_volume,
        "cache_mount": args.cache_mount,
        "started_at": utc_now(),
    }
    write_json(run_dir / "metadata.json", metadata)

    start = time.monotonic()
    returncode: int | None = None
    host_timeout = False
    error: str | None = None

    returncode, host_timeout, stdout, stderr = run_docker_streaming(
        command,
        host_timeout_seconds=args.timeout_seconds + 120,
        console=console,
        output_label=f"{plan.instance_id} {spec.run_id}" if console_lock is not None else None,
        console_lock=console_lock,
    )
    if host_timeout:
        host_timeout = True
        error = f"host-side docker timeout after {args.timeout_seconds + 120}s"

    duration_seconds = time.monotonic() - start
    if console_lock is None:
        emit_exit_code(console, returncode, host_timeout)
    else:
        with console_lock:
            emit_exit_code(console, returncode, host_timeout, label=f"{plan.instance_id} {spec.run_id}")
    (run_dir / "stdout.log").write_text(stdout, encoding="utf-8", errors="replace")
    (run_dir / "stderr.log").write_text(stderr, encoding="utf-8", errors="replace")

    test_status_text = read_text_if_exists(run_dir / "test-status.txt")
    timed_out = test_status_text == "124" or host_timeout
    parse_tests, junit_files, parse_error = parse_junit_dir(run_dir / "junit", run_dir)

    if parse_error:
        error = f"{error}; {parse_error}" if error else parse_error
    if not junit_files and error is None:
        error = "no JUnit XML files produced"
    if returncode not in (0, None) and error is None:
        error = f"{ENGINE} exited with status {returncode}"

    metadata.update(
        {
            "finished_at": utc_now(),
            "duration_seconds": round(duration_seconds, 3),
            "returncode": returncode,
            "test_status": test_status_text,
            "timed_out": timed_out,
            "host_timeout": host_timeout,
            "junit_files": junit_files,
            "parsed_test_count": len(parse_tests),
            "repo_head": read_text_if_exists(run_dir / "repo-head.txt"),
            "error": error,
        }
    )
    write_json(run_dir / "metadata.json", metadata)
    write_json(run_dir / "parsed-results.json", serialize_tests(parse_tests))

    return RunResult(
        spec=spec,
        run_dir=run_dir,
        returncode=returncode,
        timed_out=timed_out,
        host_timeout=host_timeout,
        duration_seconds=duration_seconds,
        tests=parse_tests,
        junit_files=junit_files,
        error=error,
    )


def serialize_tests(tests: dict[str, TestResult]) -> list[dict[str, Any]]:
    return [
        {
            "test": result.test,
            "classname": result.classname,
            "name": result.name,
            "status": result.status,
            "junit_files": sorted(result.junit_files),
            "testcase": result.testcases[0] if result.testcases else "",
            "testcases": result.testcases,
        }
        for result in sorted(tests.values(), key=lambda item: item.test)
    ]


def side_status(
    test_id: str,
    run_ids: list[str],
    statuses_by_run: dict[str, dict[str, TestResult]],
) -> tuple[str, list[str], bool]:
    values = [statuses_by_run.get(run_id, {}).get(test_id) for run_id in run_ids]
    statuses = [value.status if value is not None else "MISSING" for value in values]
    return statuses[0], statuses, len(set(statuses)) == 1


def candidate_entry(
    test_id: str,
    buggy_status: str,
    fixed_status: str,
    run_ids: list[str],
    statuses_by_run: dict[str, dict[str, TestResult]],
) -> dict[str, Any]:
    first_result: TestResult | None = None
    junit_files: set[str] = set()
    runs: dict[str, str] = {}
    testcases_by_run: dict[str, list[str]] = {}

    for run_id in run_ids:
        result = statuses_by_run.get(run_id, {}).get(test_id)
        if result is None:
            runs[run_id] = "MISSING"
            testcases_by_run[run_id] = []
            continue
        runs[run_id] = result.status
        junit_files.update(result.junit_files)
        testcases_by_run[run_id] = result.testcases
        if first_result is None:
            first_result = result

    classname = first_result.classname if first_result else ""
    name = first_result.name if first_result else test_id

    return {
        "command": "test.sh",
        "test": test_id,
        "classname": classname,
        "name": name,
        "buggy": buggy_status,
        "fixed": fixed_status,
        "runs": runs,
        "junit_files": sorted(junit_files),
        "testcase": first_result.testcases[0] if first_result and first_result.testcases else "",
        "testcases_by_run": testcases_by_run,
    }


def classify_results(
    sequence: list[RunSpec],
    results: list[RunResult],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    statuses_by_run = {result.spec.run_id: result.tests for result in results}
    all_test_ids = sorted({test_id for result in results for test_id in result.tests})
    buggy_run_ids = [spec.run_id for spec in sequence if spec.state == "buggy"]
    fixed_run_ids = [spec.run_id for spec in sequence if spec.state == "fixed"]
    all_run_ids = [spec.run_id for spec in sequence]

    fail2pass: list[dict[str, Any]] = []
    pass2pass: list[dict[str, Any]] = []
    flaky: list[dict[str, Any]] = []
    flagged: list[dict[str, Any]] = []

    for test_id in all_test_ids:
        buggy_status, buggy_statuses, buggy_stable = side_status(test_id, buggy_run_ids, statuses_by_run)
        fixed_status, fixed_statuses, fixed_stable = side_status(test_id, fixed_run_ids, statuses_by_run)
        entry = candidate_entry(test_id, buggy_status, fixed_status, all_run_ids, statuses_by_run)

        if not buggy_stable or not fixed_stable:
            entry["buggy_runs"] = buggy_statuses
            entry["fixed_runs"] = fixed_statuses
            flaky.append(entry)
            continue

        if buggy_status == "FAIL" and fixed_status == "PASS":
            fail2pass.append(entry)
        elif buggy_status == "PASS" and fixed_status == "PASS":
            pass2pass.append(entry)
        else:
            flagged.append(entry)

    return fail2pass, pass2pass, flaky, flagged


def prepare_output(plan: InstancePlan, keep_verification: bool) -> None:
    verification_root = plan.artifact_dir / "verification"
    if verification_root.exists() and not keep_verification:
        shutil.rmtree(verification_root)
    verification_root.mkdir(parents=True, exist_ok=True)

    if not keep_verification:
        for name in (
            "fail2pass.candidates.json",
            "pass2pass.candidates.json",
            "verification-summary.json",
        ):
            path = plan.artifact_dir / name
            if path.exists():
                path.unlink()


def instance_status(results: list[RunResult]) -> str:
    if any(result.host_timeout for result in results):
        return "failed"
    if any(result.error for result in results):
        return "failed"
    return "passed"


def summary_is_valid(summary: dict[str, Any]) -> bool:
    return summary.get("status") == "passed" and int(summary.get("fail2pass_count") or 0) > 0


def build_summary(
    plan: InstancePlan,
    args: argparse.Namespace,
    sequence: list[RunSpec],
    results: list[RunResult],
    started_at: str,
    fail2pass: list[dict[str, Any]],
    pass2pass: list[dict[str, Any]],
    flaky: list[dict[str, Any]],
    flagged: list[dict[str, Any]],
) -> dict[str, Any]:
    run_errors = [
        {
            "run_id": result.spec.run_id,
            "state": result.spec.state,
            "returncode": result.returncode,
            "timed_out": result.timed_out,
            "host_timeout": result.host_timeout,
            "error": result.error,
        }
        for result in results
        if result.error
    ]

    return {
        "schema_version": "1.0",
        "instance_id": plan.instance_id,
        "repo_id": plan.repo_id,
        "image": plan.image,
        "buggy_commit": plan.buggy_commit,
        "fixed_commit": plan.fixed_commit,
        "runs": [
            {
                "run_id": result.spec.run_id,
                "state": result.spec.state,
                "iteration": result.spec.iteration,
                "returncode": result.returncode,
                "timed_out": result.timed_out,
                "duration_seconds": round(result.duration_seconds, 3),
                "junit_files": result.junit_files,
                "parsed_test_count": len(result.tests),
                "error": result.error,
            }
            for result in results
        ],
        "cache_volume": args.cache_volume,
        "cache_mount": args.cache_mount,
        "started_at": started_at,
        "finished_at": utc_now(),
        "status": instance_status(results),
        "fail2pass_count": len(fail2pass),
        "pass2pass_count": len(pass2pass),
        "flaky_count": len(flaky),
        "flagged_count": len(flagged),
        "run_errors": run_errors,
        "flaky": flaky,
        "flagged": flagged,
    }


def write_instance_outputs(
    plan: InstancePlan,
    summary: dict[str, Any],
    fail2pass: list[dict[str, Any]],
    pass2pass: list[dict[str, Any]],
) -> None:
    write_json(plan.artifact_dir / "fail2pass.candidates.json", fail2pass)
    write_json(plan.artifact_dir / "pass2pass.candidates.json", pass2pass)
    write_json(plan.artifact_dir / "verification-summary.json", summary)


def summarize_and_write(
    plan: InstancePlan,
    args: argparse.Namespace,
    sequence: list[RunSpec],
    results: list[RunResult],
    started_at: str,
) -> dict[str, Any]:
    fail2pass, pass2pass, flaky, flagged = classify_results(sequence, results)
    summary = build_summary(
        plan,
        args,
        sequence,
        results,
        started_at,
        fail2pass,
        pass2pass,
        flaky,
        flagged,
    )
    write_instance_outputs(plan, summary, fail2pass, pass2pass)
    return summary


def build_instance_failure_summary(plan: InstancePlan, error: BaseException | str) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "instance_id": plan.instance_id,
        "repo_id": plan.repo_id,
        "image": plan.image,
        "status": "failed",
        "error": str(error),
        "started_at": None,
        "finished_at": utc_now(),
        "fail2pass_count": 0,
        "pass2pass_count": 0,
        "flaky_count": 0,
        "flagged_count": 0,
    }


def run_instance(
    plan: InstancePlan,
    args: argparse.Namespace,
    console: Console,
    sequence: list[RunSpec],
) -> dict[str, Any]:
    prepare_output(plan, args.keep_verification)
    started_at = utc_now()
    results: list[RunResult] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[bold]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TextColumn("run={task.fields[run]}"),
        TextColumn("ok={task.fields[ok]}"),
        TextColumn("failed={task.fields[failed]}"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task_id = progress.add_task(
            plan.instance_id,
            total=len(sequence),
            run="-",
            ok=0,
            failed=0,
        )
        ok = 0
        failed = 0
        for spec in sequence:
            progress.update(task_id, run=spec.run_id)
            result = run_one_state(plan, spec, args, console)
            results.append(result)
            if result.error:
                failed += 1
            else:
                ok += 1
            progress.update(task_id, advance=1, ok=ok, failed=failed)

    return summarize_and_write(plan, args, sequence, results, started_at)


def update_batch_counts(summary: dict[str, Any], counts: dict[str, int]) -> None:
    if summary.get("status") == "passed":
        counts["success"] += 1
    else:
        counts["failed"] += 1
    if summary_is_valid(summary):
        counts["valid"] += 1


def write_batch_summary(
    plans: list[InstancePlan],
    args: argparse.Namespace,
    batch_started_at: str,
    summaries: list[dict[str, Any]],
    counts: dict[str, int],
) -> None:
    batch_summary = {
        "schema_version": "1.0",
        "started_at": batch_started_at,
        "finished_at": utc_now(),
        "target": " ".join(args.targets),
        "targets": args.targets,
        "runs_per_state": args.runs,
        "parallel": min(args.parallel, len(plans)),
        "cache_volume": args.cache_volume,
        "cache_mount": args.cache_mount,
        "total": len(plans),
        "success": counts["success"],
        "failed": counts["failed"],
        "valid": counts["valid"],
        "instances": [
            {
                "instance_id": summary.get("instance_id"),
                "repo_id": summary.get("repo_id"),
                "status": summary.get("status"),
                "valid": summary_is_valid(summary),
                "fail2pass_count": summary.get("fail2pass_count", 0),
                "pass2pass_count": summary.get("pass2pass_count", 0),
                "flaky_count": summary.get("flaky_count", 0),
                "flagged_count": summary.get("flagged_count", 0),
                "error": summary.get("error"),
                "run_errors": summary.get("run_errors", []),
            }
            for summary in summaries
        ],
    }
    write_json(args.artifacts_root / "phase2-batch-summary.json", batch_summary)


def dry_run(plans: list[InstancePlan], args: argparse.Namespace, console: Console, sequence: list[RunSpec]) -> None:
    table = Table(title="Phase 2 dry run")
    table.add_column("instance")
    table.add_column("repo")
    table.add_column("image")
    table.add_column("runs")
    table.add_column("cache")
    table.add_column("parallel")

    for plan in plans:
        table.add_row(
            plan.instance_id,
            plan.repo_id,
            plan.image,
            " ".join(spec.run_id for spec in sequence),
            f"{args.cache_volume}:{args.cache_mount}",
            str(min(args.parallel, len(plans))),
        )
    console.print(table)

    if plans:
        sample_plan = plans[0]
        sample_spec = sequence[0]
        command = docker_command(
            plan=sample_plan,
            spec=sample_spec,
            cache_volume=args.cache_volume,
            cache_mount=args.cache_mount,
            timeout_seconds=args.timeout_seconds,
        )
        console.print("\n[bold]sample docker command[/bold]")
        console.print(" ".join(shlex_quote(part) for part in command))


def run_batch(
    plans: list[InstancePlan],
    args: argparse.Namespace,
    console: Console,
    sequence: list[RunSpec],
) -> int:
    batch_started_at = utc_now()
    counts = {"success": 0, "failed": 0, "valid": 0}
    max_workers = min(args.parallel, len(plans))

    if max_workers <= 1:
        summaries = run_batch_serial(plans, args, console, sequence, counts)
    else:
        summaries = run_batch_parallel(plans, args, console, sequence, counts, max_workers)

    write_batch_summary(plans, args, batch_started_at, summaries, counts)
    return 1 if counts["failed"] else 0


def run_batch_serial(
    plans: list[InstancePlan],
    args: argparse.Namespace,
    console: Console,
    sequence: list[RunSpec],
    counts: dict[str, int],
) -> list[dict[str, Any]]:
    summaries: list[dict[str, Any]] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[bold]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TextColumn("current={task.fields[current]}"),
        TextColumn("run={task.fields[run]}"),
        TextColumn("success={task.fields[success]}"),
        TextColumn("failed={task.fields[failed]}"),
        TextColumn("valid={task.fields[valid]}"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task_id = progress.add_task(
            "phase2 batch",
            total=len(plans),
            current="-",
            run="-",
            success=0,
            failed=0,
            valid=0,
        )

        for plan in plans:
            progress.update(task_id, current=plan.instance_id, run="-")
            try:
                summary = run_instance_without_nested_progress(
                    plan,
                    args,
                    console,
                    sequence,
                    progress=progress,
                    task_id=task_id,
                )
            except Exception as exc:  # noqa: BLE001 - batch mode must continue.
                summary = build_instance_failure_summary(plan, exc)
                write_json(plan.artifact_dir / "verification-summary.json", summary)

            update_batch_counts(summary, counts)

            summaries.append(summary)
            progress.update(
                task_id,
                advance=1,
                success=counts["success"],
                failed=counts["failed"],
                valid=counts["valid"],
            )

    return summaries


def run_batch_worker(
    plan: InstancePlan,
    args: argparse.Namespace,
    console: Console,
    sequence: list[RunSpec],
    console_lock: threading.Lock,
) -> dict[str, Any]:
    try:
        return run_instance_without_nested_progress(
            plan,
            args,
            console,
            sequence,
            console_lock=console_lock,
        )
    except Exception as exc:  # noqa: BLE001 - batch mode must continue.
        summary = build_instance_failure_summary(plan, exc)
        write_json(plan.artifact_dir / "verification-summary.json", summary)
        with console_lock:
            console.print(f"[red]error:[/red] {plan.instance_id}: {exc}")
        return summary


def run_batch_parallel(
    plans: list[InstancePlan],
    args: argparse.Namespace,
    console: Console,
    sequence: list[RunSpec],
    counts: dict[str, int],
    max_workers: int,
) -> list[dict[str, Any]]:
    summaries: list[dict[str, Any] | None] = [None] * len(plans)
    console_lock = threading.Lock()

    with Progress(
        SpinnerColumn(),
        TextColumn("[bold]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TextColumn("last={task.fields[last]}"),
        TextColumn("running={task.fields[running]}"),
        TextColumn("success={task.fields[success]}"),
        TextColumn("failed={task.fields[failed]}"),
        TextColumn("valid={task.fields[valid]}"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task_id = progress.add_task(
            "phase2 batch",
            total=len(plans),
            last="-",
            running=min(max_workers, len(plans)),
            success=0,
            failed=0,
            valid=0,
        )

        futures: dict[Future[dict[str, Any]], int] = {}
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            for index, plan in enumerate(plans):
                futures[executor.submit(run_batch_worker, plan, args, console, sequence, console_lock)] = index

            for future in as_completed(futures):
                index = futures[future]
                plan = plans[index]
                try:
                    summary = future.result()
                except Exception as exc:  # noqa: BLE001 - keep the batch summary writable.
                    summary = build_instance_failure_summary(plan, exc)
                    write_json(plan.artifact_dir / "verification-summary.json", summary)

                summaries[index] = summary
                update_batch_counts(summary, counts)
                completed = sum(item is not None for item in summaries)
                running = min(max_workers, len(plans) - completed)
                progress.update(
                    task_id,
                    advance=1,
                    last=plan.instance_id,
                    running=running,
                    success=counts["success"],
                    failed=counts["failed"],
                    valid=counts["valid"],
                )

    return [summary for summary in summaries if summary is not None]


def run_instance_without_nested_progress(
    plan: InstancePlan,
    args: argparse.Namespace,
    console: Console,
    sequence: list[RunSpec],
    progress: Progress | None = None,
    task_id: TaskID | None = None,
    console_lock: threading.Lock | None = None,
) -> dict[str, Any]:
    prepare_output(plan, args.keep_verification)
    started_at = utc_now()
    results: list[RunResult] = []

    for spec in sequence:
        if progress is not None and task_id is not None:
            progress.update(task_id, run=spec.run_id)
        if console_lock is None:
            console.log(f"{plan.instance_id} {spec.run_id} {spec.state}")
        else:
            with console_lock:
                console.log(f"{plan.instance_id} {spec.run_id} {spec.state}")
        results.append(run_one_state(plan, spec, args, console, console_lock=console_lock))

    return summarize_and_write(plan, args, sequence, results, started_at)


def shlex_quote(value: str) -> str:
    if not value:
        return "''"
    safe = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_@%+=:,./-"
    if all(char in safe for char in value):
        return value
    return "'" + value.replace("'", "'\"'\"'") + "'"


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run Phase 2 repeated test calibration for swe-tui-bench instances.",
    )
    parser.add_argument("targets", nargs="+", help="one or more instance ids, or 'all'")
    parser.add_argument("--runs", type=int, default=3, help="AB pairs per state, default: 3")
    parser.add_argument(
        "--artifacts-root",
        type=Path,
        default=DEFAULT_ARTIFACTS_ROOT,
        help=f"artifact root, default: {DEFAULT_ARTIFACTS_ROOT}",
    )
    parser.add_argument(
        "--cache-volume",
        default=DEFAULT_CACHE_VOLUME,
        help=f"docker cache volume name, default: {DEFAULT_CACHE_VOLUME}",
    )
    parser.add_argument(
        "--cache-mount",
        default=DEFAULT_CACHE_MOUNT,
        help=f"container cache mount path, default: {DEFAULT_CACHE_MOUNT}",
    )
    parser.add_argument(
        "--image-prefix",
        default=DEFAULT_IMAGE_PREFIX,
        help=f"per-repo image prefix, default: {DEFAULT_IMAGE_PREFIX}",
    )
    parser.add_argument(
        "--image-tag",
        default=DEFAULT_IMAGE_TAG,
        help=f"per-repo image tag, default: {DEFAULT_IMAGE_TAG}",
    )
    parser.add_argument(
        "--timeout-seconds",
        type=int,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=f"test.sh timeout per run, default: {DEFAULT_TIMEOUT_SECONDS}",
    )
    parser.add_argument(
        "--parallel",
        type=int,
        default=1,
        help="number of instances to verify concurrently in batch mode, default: 1",
    )
    parser.add_argument(
        "--keep-verification",
        action="store_true",
        help="do not clear the whole verification directory before running",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print selected instances and a sample docker command without running",
    )
    args = parser.parse_args(argv)

    if args.runs < 1:
        parser.error("--runs must be >= 1")
    if args.timeout_seconds < 1:
        parser.error("--timeout-seconds must be >= 1")
    if args.parallel < 1:
        parser.error("--parallel must be >= 1")
    if "all" in args.targets and args.targets != ["all"]:
        parser.error("'all' cannot be combined with explicit instance ids")

    args.artifacts_root = args.artifacts_root.resolve()
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    console = Console()

    try:
        instance_dirs = list_instance_dirs(args.artifacts_root, args.targets)
        plans = [
            build_instance_plan(
                artifact_dir=artifact_dir.resolve(),
                image_prefix=args.image_prefix,
                image_tag=args.image_tag,
            )
            for artifact_dir in instance_dirs
        ]
    except Phase2Error as exc:
        console.print(f"[red]error:[/red] {exc}")
        return 2

    if not plans:
        console.print("[red]error:[/red] no instances selected")
        return 2

    sequence = run_sequence(args.runs)

    if args.dry_run:
        dry_run(plans, args, console, sequence)
        return 0

    if shutil.which(ENGINE) is None:
        console.print(f"[red]error:[/red] missing required command: {ENGINE}")
        return 2

    if len(plans) > 1:
        return run_batch(plans, args, console, sequence)

    summary = run_instance(plans[0], args, console, sequence)
    return 0 if summary.get("status") == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
