#!/usr/bin/env python3
"""Verify dataset oracle tests on the fixed state.

The verifier runs each selected instance image from a clean container, applies
the dataset test patch and golden patch, runs the repo-level test script, then
checks that every declared fail2pass/pass2pass test is observed as PASS.
"""

from __future__ import annotations

import argparse
import atexit
import concurrent.futures
import datetime as dt
import html
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from rich.console import Console, Group
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)
from rich.table import Table


PASS = "PASS"
FAIL = "FAIL"
ERROR = "ERROR"
SKIP = "SKIP"
MISSING = "MISSING"
TIMEOUT = "TIMEOUT"

STATUS_PRIORITY = {
    PASS: 0,
    SKIP: 1,
    MISSING: 2,
    FAIL: 3,
    ERROR: 4,
    TIMEOUT: 5,
}

console = Console()

_ACTIVE_CONTAINERS: set[str] = set()
_ACTIVE_CONTAINERS_LOCK = threading.Lock()
_STOP_REQUESTED = threading.Event()
_CLEANUP_RUNTIME: str | None = None
_CLEANUP_REGISTERED = False


@dataclass(frozen=True, order=True)
class TestKey:
    file: str
    classname: str
    testname: str

    @classmethod
    def from_dataset(cls, item: Any) -> "TestKey":
        if isinstance(item, dict):
            return cls(
                file=normalize_text(item.get("file", "")),
                classname=normalize_text(item.get("classname", "")),
                testname=normalize_text(item.get("testname", item.get("name", ""))),
            )

        return cls(file="", classname="", testname=normalize_text(item))

    def to_json(self) -> dict[str, str]:
        return {
            "file": self.file,
            "classname": self.classname,
            "testname": self.testname,
        }

    def display(self) -> str:
        parts = [part for part in (self.file, self.classname, self.testname) if part]
        return "::".join(parts)


@dataclass
class RunResult:
    index: int
    run_dir: Path
    junit_dir: Path
    container_name: str
    exit_code: int | None
    timed_out: bool
    duration_seconds: float
    command: list[str]
    log_path: Path
    observed: dict[TestKey, str]
    parse_errors: list[str]

    def to_json(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "run_dir": str(self.run_dir),
            "junit_dir": str(self.junit_dir),
            "container_name": self.container_name,
            "exit_code": self.exit_code,
            "timed_out": self.timed_out,
            "duration_seconds": round(self.duration_seconds, 3),
            "log_path": str(self.log_path),
            "junit_parse_errors": self.parse_errors,
            "observed_tests": len(self.observed),
        }


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    return html.unescape(str(value)).strip()


def strip_namespace(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def merge_status(left: str, right: str) -> str:
    if STATUS_PRIORITY.get(right, 99) > STATUS_PRIORITY.get(left, 99):
        return right
    return left


def register_active_container(container_name: str) -> None:
    with _ACTIVE_CONTAINERS_LOCK:
        _ACTIVE_CONTAINERS.add(container_name)


def unregister_active_container(container_name: str) -> None:
    with _ACTIVE_CONTAINERS_LOCK:
        _ACTIVE_CONTAINERS.discard(container_name)


def active_containers_snapshot() -> list[str]:
    with _ACTIVE_CONTAINERS_LOCK:
        return sorted(_ACTIVE_CONTAINERS)


def remove_container(runtime: str, container_name: str) -> None:
    subprocess.run(
        [runtime, "rm", "-f", container_name],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )


def cleanup_active_containers() -> None:
    if _CLEANUP_RUNTIME is None:
        return
    for container_name in active_containers_snapshot():
        remove_container(_CLEANUP_RUNTIME, container_name)
        unregister_active_container(container_name)


def install_cleanup_handlers(runtime: str) -> None:
    global _CLEANUP_RUNTIME, _CLEANUP_REGISTERED

    _CLEANUP_RUNTIME = runtime
    if _CLEANUP_REGISTERED:
        return

    def handle_signal(signum: int, _frame: Any) -> None:
        _STOP_REQUESTED.set()
        cleanup_active_containers()
        signal_name = signal.Signals(signum).name
        raise SystemExit(f"received {signal_name}; stopped active verification containers")

    atexit.register(cleanup_active_containers)
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    _CLEANUP_REGISTERED = True


def testcase_status(testcase: ET.Element) -> str:
    status = PASS
    for child in testcase:
        child_tag = strip_namespace(child.tag)
        if child_tag == "failure":
            status = merge_status(status, FAIL)
        elif child_tag == "error":
            status = merge_status(status, ERROR)
        elif child_tag in {"skipped", "skip"}:
            status = merge_status(status, SKIP)
    return status


def parse_junit_dir(junit_dir: Path) -> tuple[dict[TestKey, str], list[str]]:
    observed: dict[TestKey, str] = {}
    parse_errors: list[str] = []

    for xml_path in sorted(junit_dir.rglob("*.xml")):
        try:
            root = ET.parse(xml_path).getroot()
        except ET.ParseError as exc:
            parse_errors.append(f"{xml_path}: {exc}")
            continue

        report_file = xml_path.name
        for testcase in root.iter():
            if strip_namespace(testcase.tag) != "testcase":
                continue

            key = TestKey(
                file=report_file,
                classname=normalize_text(testcase.attrib.get("classname", "")),
                testname=normalize_text(testcase.attrib.get("name", "")),
            )
            status = testcase_status(testcase)
            previous = observed.get(key)
            observed[key] = status if previous is None else merge_status(previous, status)

    return observed, parse_errors


def load_dataset(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if path.suffix == ".zst":
        proc = subprocess.run(
            ["zstd", "-dcf", str(path)], capture_output=True, text=True, encoding="utf-8"
        )
        if proc.returncode != 0:
            raise SystemExit(f"{path}: zstd decompression failed: {proc.stderr.strip()}")
        lines = proc.stdout.splitlines()
    else:
        lines = path.read_text(encoding="utf-8").splitlines()
    for line_number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            record = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{path}:{line_number}: invalid JSON: {exc}") from exc
        records.append(record)
    return records


def selected_records(
    records: list[dict[str, Any]], requested_instance_ids: list[str], limit: int | None
) -> list[dict[str, Any]]:
    by_id: dict[str, dict[str, Any]] = {}
    duplicates: list[str] = []

    for record in records:
        instance_id = record.get("instance_id")
        if not instance_id:
            raise SystemExit("dataset record is missing instance_id")
        if instance_id in by_id:
            duplicates.append(instance_id)
        by_id[instance_id] = record

    if duplicates:
        duplicate_list = ", ".join(sorted(set(duplicates)))
        raise SystemExit(f"duplicate instance_id values in dataset: {duplicate_list}")

    if requested_instance_ids:
        missing = [instance_id for instance_id in requested_instance_ids if instance_id not in by_id]
        if missing:
            raise SystemExit(f"missing requested instance_id values: {', '.join(missing)}")
        selected = [by_id[instance_id] for instance_id in requested_instance_ids]
    else:
        selected = records

    if limit is not None:
        selected = selected[:limit]

    return selected


def choose_runtime(runtime: str) -> str:
    if runtime != "auto":
        if shutil.which(runtime) is None:
            raise SystemExit(f"container runtime not found on PATH: {runtime}")
        return runtime

    candidates = [
        os.environ.get("CONTAINER_RUNTIME"),
        os.environ.get("BUILDER"),
        "podman",
        "docker",
    ]
    for candidate in candidates:
        if candidate and shutil.which(candidate):
            return candidate

    raise SystemExit("no container runtime found; install podman or docker, or pass --runtime")


def repo_slug(record: dict[str, Any]) -> str:
    repo_id = normalize_text(record.get("repo_id", record.get("repo", "")))
    if "/" not in repo_id:
        return re.sub(r"[^a-z0-9_.-]+", "-", repo_id.lower()).strip("-") or "unknown"
    return re.sub(r"[^a-z0-9_.-]+", "-", repo_id.rsplit("/", 1)[1].lower()).strip("-")


def image_name(record: dict[str, Any], args: argparse.Namespace) -> str:
    instance_id = normalize_text(record.get("instance_id"))
    repo_id = normalize_text(record.get("repo_id", record.get("repo", "")))
    values = {
        "instance_id": instance_id,
        "instance_id_lower": instance_id.lower(),
        "repo_id": repo_id,
        "repo_slug": repo_slug(record),
    }

    if args.image_template:
        return args.image_template.format(**values)

    image = f"{args.image_prefix}/{values['instance_id_lower']}"
    if args.image_tag:
        image = f"{image}:{args.image_tag}"
    return image


def safe_name(value: str, max_length: int = 120) -> str:
    sanitized = re.sub(r"[^A-Za-z0-9_.-]+", "-", value).strip("-")
    return sanitized[:max_length] or "unnamed"


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def run_fixed_once(
    *,
    record: dict[str, Any],
    image: str,
    runtime: str,
    run_index: int,
    instance_dir: Path,
    timeout: int,
    cache_volume: str | None,
    env_vars: list[str],
) -> RunResult:
    run_dir = instance_dir / f"run-{run_index:02d}"
    junit_dir = run_dir / "junit"
    run_dir.mkdir(parents=True, exist_ok=True)
    junit_dir.mkdir(parents=True, exist_ok=True)

    write_text(run_dir / "test.patch", record.get("test_patch", ""))
    write_text(run_dir / "golden.patch", record.get("golden_patch", ""))

    instance_id = normalize_text(record.get("instance_id"))
    container_name = safe_name(
        f"swe-tui-verify-{instance_id}-{run_index}-{uuid.uuid4().hex[:8]}"
    )

    shell_script = r"""
set -euo pipefail
cd /testbed
mkdir -p "${TEST_RUN_DIR}"
if [ -s /verification/test.patch ]; then
  git apply --whitespace=nowarn --binary /verification/test.patch
fi
if [ -s /verification/golden.patch ]; then
  git apply --whitespace=nowarn --binary /verification/golden.patch
fi
/opt/swe-tui/bin/test.sh
""".strip()

    command = [
        runtime,
        "run",
        "--name",
        container_name,
        "--rm",
        "-e",
        "TEST_RUN_DIR=/verification/junit",
        "-v",
        f"{run_dir.resolve()}:/verification",
    ]

    for env_var in env_vars:
        command.extend(["-e", env_var])

    if cache_volume is not None:
        command.extend(["-v", f"{cache_volume}:/opt/swe-tui/cache"])

    command.extend([image, "/bin/bash", "-lc", shell_script])

    start = time.monotonic()
    timed_out = False
    output = ""
    exit_code: int | None

    register_active_container(container_name)
    try:
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except Exception:
        unregister_active_container(container_name)
        raise
    try:
        try:
            output, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            if exc.output:
                output = exc.output
            remove_container(runtime, container_name)
            try:
                more_output, _ = process.communicate(timeout=15)
            except subprocess.TimeoutExpired:
                more_output = ""
                process.kill()
            output = (output or "") + (more_output or "")
    finally:
        unregister_active_container(container_name)

    exit_code = process.returncode
    duration = time.monotonic() - start

    log_path = run_dir / "container.log"
    log_path.write_text(output or "", encoding="utf-8")

    observed, parse_errors = parse_junit_dir(junit_dir)
    return RunResult(
        index=run_index,
        run_dir=run_dir,
        junit_dir=junit_dir,
        container_name=container_name,
        exit_code=exit_code,
        timed_out=timed_out,
        duration_seconds=duration,
        command=command,
        log_path=log_path,
        observed=observed,
        parse_errors=parse_errors,
    )


def expected_tests(record: dict[str, Any], field: str) -> list[TestKey]:
    values = record.get(field, [])
    if values is None:
        return []
    if not isinstance(values, list):
        raise SystemExit(
            f"{record.get('instance_id', '<unknown>')}: expected {field} to be a list"
        )
    return [TestKey.from_dataset(item) for item in values]


def detail_for_tests(tests: list[TestKey], runs: list[RunResult]) -> list[dict[str, Any]]:
    details: list[dict[str, Any]] = []

    for test in tests:
        statuses: list[str] = []
        for run in runs:
            status = run.observed.get(test)
            if status is None:
                status = TIMEOUT if run.timed_out else MISSING
            statuses.append(status)

        details.append(
            {
                **test.to_json(),
                "id": test.display(),
                "statuses": statuses,
                "passed": all(status == PASS for status in statuses),
            }
        )

    return details


def summarize_details(details: list[dict[str, Any]]) -> dict[str, Any]:
    status_counts: dict[str, int] = {}
    observations_total = 0
    observations_passed = 0

    for item in details:
        for status in item["statuses"]:
            observations_total += 1
            status_counts[status] = status_counts.get(status, 0) + 1
            if status == PASS:
                observations_passed += 1

    tests_total = len(details)
    tests_passed = sum(1 for item in details if item["passed"])

    return {
        "tests_passed": tests_passed,
        "tests_total": tests_total,
        "tests_failed": tests_total - tests_passed,
        "observations_passed": observations_passed,
        "observations_total": observations_total,
        "status_counts": status_counts,
    }


def print_category_details(
    *,
    label: str,
    details: list[dict[str, Any]],
    detail_mode: str,
    max_lines: int,
    emit: Callable[[str], None] = print,
) -> None:
    if detail_mode == "none":
        return

    if detail_mode == "all":
        selected = details
    else:
        selected = [item for item in details if not item["passed"]]

    if not selected:
        if detail_mode == "failures":
            emit(f"  {label} detail: no failing declared tests")
        return

    emit(f"  {label} detail:")
    for index, item in enumerate(selected, start=1):
        if index > max_lines:
            remaining = len(selected) - max_lines
            emit(f"    ... {remaining} more; see result.json for full details")
            break
        status_text = ",".join(item["statuses"])
        verdict = "PASS" if item["passed"] else "FAIL"
        emit(f"    [{verdict}] {item['id']}  runs=[{status_text}]")


def verify_instance(
    *,
    record: dict[str, Any],
    args: argparse.Namespace,
    runtime: str,
    output_dir: Path,
    cache_volume: str | None,
    emit: Callable[[str], None] = print,
) -> dict[str, Any]:
    instance_id = normalize_text(record.get("instance_id"))
    repo_id = normalize_text(record.get("repo_id", record.get("repo", "")))
    image = image_name(record, args)
    instance_dir = output_dir / safe_name(instance_id)
    instance_dir.mkdir(parents=True, exist_ok=True)

    emit(f"\n==> {instance_id}")
    emit(f"  repo:  {repo_id}")
    emit(f"  image: {image}")

    runs: list[RunResult] = []
    for run_index in range(1, args.runs + 1):
        if _STOP_REQUESTED.is_set():
            raise SystemExit("verification stopped")
        emit(f"  run {run_index}/{args.runs}: fixed state")
        run = run_fixed_once(
            record=record,
            image=image,
            runtime=runtime,
            run_index=run_index,
            instance_dir=instance_dir,
            timeout=args.timeout,
            cache_volume=cache_volume,
            env_vars=args.env,
        )
        runs.append(run)
        timeout_suffix = " TIMEOUT" if run.timed_out else ""
        parse_suffix = f", parse_errors={len(run.parse_errors)}" if run.parse_errors else ""
        emit(
            "    "
            f"exit={run.exit_code} observed={len(run.observed)} "
            f"duration={run.duration_seconds:.1f}s{timeout_suffix}{parse_suffix}"
        )

    f2p_details = detail_for_tests(expected_tests(record, "fail2pass"), runs)
    p2p_details = detail_for_tests(expected_tests(record, "pass2pass"), runs)
    f2p_summary = summarize_details(f2p_details)
    p2p_summary = summarize_details(p2p_details)

    instance_passed = (
        f2p_summary["tests_failed"] == 0
        and p2p_summary["tests_failed"] == 0
        and not any(run.timed_out for run in runs)
    )

    emit(
        "  f2p: "
        f"{f2p_summary['tests_passed']}/{f2p_summary['tests_total']} tests pass "
        f"({f2p_summary['observations_passed']}/{f2p_summary['observations_total']} observations)"
    )
    emit(
        "  p2p: "
        f"{p2p_summary['tests_passed']}/{p2p_summary['tests_total']} tests pass "
        f"({p2p_summary['observations_passed']}/{p2p_summary['observations_total']} observations)"
    )
    emit(f"  verdict: {'PASS' if instance_passed else 'FAIL'}")

    print_category_details(
        label="f2p",
        details=f2p_details,
        detail_mode=args.detail,
        max_lines=args.max_detail_lines,
        emit=emit,
    )
    print_category_details(
        label="p2p",
        details=p2p_details,
        detail_mode=args.detail,
        max_lines=args.max_detail_lines,
        emit=emit,
    )

    result = {
        "instance_id": instance_id,
        "repo_id": repo_id,
        "image": image,
        "runs_requested": args.runs,
        "timeout_seconds": args.timeout,
        "passed": instance_passed,
        "summary": {
            "f2p": f2p_summary,
            "p2p": p2p_summary,
        },
        "runs": [run.to_json() for run in runs],
        "f2p": f2p_details,
        "p2p": p2p_details,
    }

    result_path = instance_dir / "result.json"
    result["result_path"] = str(result_path)
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    emit(f"  result: {result_path}")

    return result


def exception_result(record: dict[str, Any], exc: Exception) -> dict[str, Any]:
    return {
        "instance_id": normalize_text(record.get("instance_id", "<unknown>")),
        "repo_id": normalize_text(record.get("repo_id", record.get("repo", ""))),
        "passed": False,
        "exception": f"{type(exc).__name__}: {exc}",
        "summary": {
            "f2p": summarize_details([]),
            "p2p": summarize_details([]),
        },
    }


def verify_instance_capture(
    *,
    index: int,
    record: dict[str, Any],
    args: argparse.Namespace,
    runtime: str,
    output_dir: Path,
    cache_volume: str | None,
) -> dict[str, Any]:
    lines: list[str] = []

    def emit(message: str) -> None:
        lines.append(message)

    try:
        result = verify_instance(
            record=record,
            args=args,
            runtime=runtime,
            output_dir=output_dir,
            cache_volume=cache_volume,
            emit=emit,
        )
        return {
            "index": index,
            "result": result,
            "output": "\n".join(lines),
            "exception": None,
        }
    except Exception as exc:
        if not lines:
            emit(f"\n==> {normalize_text(record.get('instance_id', '<unknown>'))}")
        emit(f"  verifier exception: {type(exc).__name__}: {exc}")
        return {
            "index": index,
            "result": exception_result(record, exc),
            "output": "\n".join(lines),
            "exception": exc,
        }


def build_summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "instances_passed": sum(1 for result in results if result["passed"]),
        "instances_total": len(results),
        "f2p_tests_passed": 0,
        "f2p_tests_total": 0,
        "p2p_tests_passed": 0,
        "p2p_tests_total": 0,
        "f2p_observations_passed": 0,
        "f2p_observations_total": 0,
        "p2p_observations_passed": 0,
        "p2p_observations_total": 0,
    }

    for result in results:
        f2p = result["summary"]["f2p"]
        p2p = result["summary"]["p2p"]
        summary["f2p_tests_passed"] += f2p["tests_passed"]
        summary["f2p_tests_total"] += f2p["tests_total"]
        summary["p2p_tests_passed"] += p2p["tests_passed"]
        summary["p2p_tests_total"] += p2p["tests_total"]
        summary["f2p_observations_passed"] += f2p["observations_passed"]
        summary["f2p_observations_total"] += f2p["observations_total"]
        summary["p2p_observations_passed"] += p2p["observations_passed"]
        summary["p2p_observations_total"] += p2p["observations_total"]

    summary["passed"] = summary["instances_passed"] == summary["instances_total"]
    return summary


def format_duration(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}h{minutes:02d}m{secs:02d}s"
    if minutes:
        return f"{minutes}m{secs:02d}s"
    return f"{secs}s"


def progress_description(passed: int, completed: int, total: int) -> str:
    return f"verify {passed}/{completed}/{total}"


def progress_eta(start_time: float, completed: int, total: int) -> str:
    if completed <= 0:
        return "ETA calculating"
    elapsed = time.monotonic() - start_time
    remaining = max(total - completed, 0)
    eta_seconds = (elapsed / completed) * remaining
    eta_at = dt.datetime.now().astimezone() + dt.timedelta(seconds=eta_seconds)
    return f"ETA {format_duration(eta_seconds)} ({eta_at:%H:%M:%S})"


def result_panel(result: dict[str, Any], detail_mode: str, max_lines: int) -> Panel:
    verdict = "PASS" if result.get("passed") else "FAIL"
    style = "green" if result.get("passed") else "red"
    title = f"{verdict} {result.get('instance_id', '<unknown>')}"

    table = Table.grid(padding=(0, 2))
    table.add_column(style="bold")
    table.add_column()
    table.add_row("repo", str(result.get("repo_id", "")))
    if result.get("model_name_or_path"):
        table.add_row("model", str(result["model_name_or_path"]))
    if result.get("image"):
        table.add_row("image", str(result["image"]))

    if "exception" in result:
        table.add_row("exception", str(result["exception"]))
        return Panel(table, title=title, border_style=style)

    f2p = result["summary"]["f2p"]
    p2p = result["summary"]["p2p"]
    table.add_row(
        "f2p",
        (
            f"{f2p['tests_passed']}/{f2p['tests_total']} tests, "
            f"{f2p['observations_passed']}/{f2p['observations_total']} observations"
        ),
    )
    table.add_row(
        "p2p",
        (
            f"{p2p['tests_passed']}/{p2p['tests_total']} tests, "
            f"{p2p['observations_passed']}/{p2p['observations_total']} observations"
        ),
    )

    run_bits = []
    for run in result.get("runs", []):
        suffix = " timeout" if run.get("timed_out") else ""
        run_bits.append(
            f"#{run['index']} exit={run['exit_code']} observed={run['observed_tests']} "
            f"{run['duration_seconds']:.1f}s{suffix}"
        )
    if run_bits:
        table.add_row("runs", "; ".join(run_bits))

    table.add_row("result", str(result.get("result_path", "")))

    detail_renderables: list[Any] = [table]
    if detail_mode == "none":
        return Panel(Group(*detail_renderables), title=title, border_style=style)

    for label in ("f2p", "p2p"):
        if detail_mode == "all":
            selected = result.get(label, [])
            detail_title = f"{label} details"
        else:
            selected = [item for item in result.get(label, []) if not item["passed"]]
            detail_title = f"{label} failures"

        if not selected:
            continue

        detail = Table(title=detail_title, show_header=True, header_style="bold red")
        detail.add_column("test", overflow="fold")
        detail.add_column("runs", no_wrap=True)
        for item in selected[:max_lines]:
            detail.add_row(item["id"], ",".join(item["statuses"]))
        if len(selected) > max_lines:
            detail.add_row(f"... {len(selected) - max_lines} more", "see result.json")
        detail_renderables.append(detail)

    return Panel(Group(*detail_renderables), title=title, border_style=style)


def default_output_dir() -> Path:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return Path("workspace") / "verification" / stamp


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run dataset oracle verification on the fixed state "
            "(base + test_patch + golden_patch)."
        )
    )
    parser.add_argument(
        "dataset",
        nargs="?",
        default="datasets.jsonl.zst",
        help="Dataset JSONL path (.jsonl or .jsonl.zst). Default: datasets.jsonl.zst",
    )
    parser.add_argument(
        "-i",
        "--instance",
        action="append",
        dest="instances",
        default=[],
        metavar="INSTANCE_ID",
        help=(
            "Instance id to verify. Repeatable. If omitted, verify the whole "
            "dataset."
        ),
    )
    parser.add_argument(
        "-n",
        "--runs",
        type=int,
        default=3,
        help="Number of fixed-state runs per instance. Default: 3",
    )
    parser.add_argument(
        "-w",
        "--workers",
        type=int,
        default=1,
        help="Number of instances to verify in parallel. Default: 1",
    )
    parser.add_argument(
        "--runtime",
        default="auto",
        help="Container runtime: auto, podman, docker. Default: auto ($CONTAINER_RUNTIME, then podman, then docker)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=3600,
        help="Per-run timeout in seconds. Default: 3600",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Output directory. Default: workspace/verification/<timestamp>",
    )
    parser.add_argument(
        "--cache-volume",
        default="swe-tui-cache",
        help="Named cache volume mounted to /opt/swe-tui/cache. Default: swe-tui-cache",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Do not mount a cache volume into verification containers.",
    )
    parser.add_argument(
        "--image-prefix",
        default="swe-tui-bench",
        help="Image prefix used with lower-case instance ids. Default: swe-tui-bench",
    )
    parser.add_argument(
        "--image-tag",
        default="",
        help="Optional image tag appended to default image names.",
    )
    parser.add_argument(
        "--image-template",
        default="",
        help=(
            "Optional image format string. Available fields: "
            "{instance_id}, {instance_id_lower}, {repo_id}, {repo_slug}."
        ),
    )
    parser.add_argument(
        "--detail",
        choices=["failures", "all", "none"],
        default="failures",
        help=(
            "Console detail mode for f2p/p2p tests. Full details are always "
            "written to result.json. Default: failures"
        ),
    )
    parser.add_argument(
        "--max-detail-lines",
        type=int,
        default=50,
        help="Maximum console detail lines per f2p/p2p category. Default: 50",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Verify only the first N selected records. Useful for smoke tests.",
    )
    parser.add_argument(
        "--keep-going",
        action="store_true",
        help="Continue after an unexpected per-instance exception.",
    )
    parser.add_argument(
        "--env",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="Extra environment variable passed to verification containers. Repeatable.",
    )

    args = parser.parse_args(argv)
    if args.runs < 1:
        parser.error("--runs must be >= 1")
    if args.workers < 1:
        parser.error("--workers must be >= 1")
    if args.timeout < 1:
        parser.error("--timeout must be >= 1")
    if args.max_detail_lines < 1:
        parser.error("--max-detail-lines must be >= 1")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be >= 1")
    return args


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    dataset_path = Path(args.dataset)
    if not dataset_path.is_file():
        raise SystemExit(f"missing dataset file: {dataset_path}")

    runtime = choose_runtime(args.runtime)
    install_cleanup_handlers(runtime)
    output_dir = Path(args.output_dir) if args.output_dir else default_output_dir()
    output_dir.mkdir(parents=True, exist_ok=True)

    cache_volume: str | None
    if args.no_cache:
        cache_volume = None
    else:
        cache_volume = args.cache_volume

    records = load_dataset(dataset_path)
    records_to_verify = selected_records(records, args.instances, args.limit)

    console.rule("[bold]fixed oracle verification")
    console.print(f"[bold]dataset:[/]   {dataset_path}")
    console.print(f"[bold]instances:[/] {len(records_to_verify)}")
    console.print(f"[bold]runs:[/]      {args.runs}")
    console.print(f"[bold]workers:[/]   {args.workers}")
    console.print(f"[bold]runtime:[/]   {runtime}")
    console.print(f"[bold]output:[/]    {output_dir}")
    if cache_volume is not None:
        console.print(f"[bold]cache:[/]     {cache_volume}:/opt/swe-tui/cache")

    results: list[dict[str, Any]] = []
    failed_exceptions = 0
    started_at = time.monotonic()
    total = len(records_to_verify)
    completed = 0
    passed = 0

    progress = Progress(
        TextColumn("[bold blue]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
        TextColumn("{task.fields[eta]}"),
        console=console,
        transient=False,
    )

    with progress:
        task_id = progress.add_task(
            progress_description(passed, completed, total),
            total=total,
            eta="ETA calculating",
        )

        def record_result(result: dict[str, Any]) -> None:
            nonlocal completed, passed
            completed += 1
            if result.get("passed"):
                passed += 1
            progress.console.print(
                result_panel(result, args.detail, args.max_detail_lines)
            )
            progress.update(
                task_id,
                completed=completed,
                description=progress_description(passed, completed, total),
                eta=progress_eta(started_at, completed, total),
            )

        if args.workers == 1:
            for record in records_to_verify:
                try:
                    result = verify_instance(
                        record=record,
                        args=args,
                        runtime=runtime,
                        output_dir=output_dir,
                        cache_volume=cache_volume,
                        emit=lambda _message: None,
                    )
                    results.append(result)
                    record_result(result)
                except Exception as exc:
                    if not args.keep_going:
                        raise
                    failed_exceptions += 1
                    result = exception_result(record, exc)
                    results.append(result)
                    record_result(result)
        else:
            indexed_results: dict[int, dict[str, Any]] = {}
            max_workers = min(args.workers, len(records_to_verify))
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
                future_to_index = {
                    executor.submit(
                        verify_instance_capture,
                        index=index,
                        record=record,
                        args=args,
                        runtime=runtime,
                        output_dir=output_dir,
                        cache_volume=cache_volume,
                    ): index
                    for index, record in enumerate(records_to_verify)
                }
                for future in concurrent.futures.as_completed(future_to_index):
                    captured = future.result()
                    if captured["exception"] is not None:
                        failed_exceptions += 1
                        if not args.keep_going:
                            raise captured["exception"]
                    indexed_results[captured["index"]] = captured["result"]
                    record_result(captured["result"])

            results = [
                indexed_results[index]
                for index in range(len(records_to_verify))
                if index in indexed_results
            ]

    summary = build_summary(results)
    summary["dataset"] = str(dataset_path)
    summary["output_dir"] = str(output_dir)
    summary["runs"] = args.runs
    summary["workers"] = args.workers
    summary["runtime"] = runtime
    summary["failed_exceptions"] = failed_exceptions
    summary["elapsed_seconds"] = round(time.monotonic() - started_at, 3)

    summary_path = output_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    summary_table = Table(title="Summary")
    summary_table.add_column("metric", style="bold")
    summary_table.add_column("value")
    summary_table.add_row(
        "instances",
        f"{summary['instances_passed']}/{summary['instances_total']} pass",
    )
    summary_table.add_row(
        "f2p tests",
        (
            f"{summary['f2p_tests_passed']}/{summary['f2p_tests_total']} pass "
            f"({summary['f2p_observations_passed']}/{summary['f2p_observations_total']} observations)"
        ),
    )
    summary_table.add_row(
        "p2p tests",
        (
            f"{summary['p2p_tests_passed']}/{summary['p2p_tests_total']} pass "
            f"({summary['p2p_observations_passed']}/{summary['p2p_observations_total']} observations)"
        ),
    )
    summary_table.add_row("elapsed", format_duration(summary["elapsed_seconds"]))
    summary_table.add_row("summary", str(summary_path))
    console.print(summary_table)

    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
