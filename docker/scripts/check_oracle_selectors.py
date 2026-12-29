#!/usr/bin/env python3
"""Check compact selectors for calibrated JUnit testcase candidates.

The final selector schema uses the JUnit report basename plus testcase attributes:

    {"file": "report.xml", "classname": "...", "name": "..."}

Here "file" is the basename of the candidate entry's ``junit_files`` value,
not a ``file`` attribute on ``<testcase>``. Directory prefixes are owned by
the post-processing/report collection layer.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
CONSTRUCTION_ROOT = SCRIPT_DIR.parent
DEFAULT_ARTIFACTS_ROOT = CONSTRUCTION_ROOT / "artifacts"
TARGET_FILES = (
    ("fail2pass", "fail2pass.candidates.json"),
    ("pass2pass", "pass2pass.candidates.json"),
)


@dataclass(frozen=True)
class Candidate:
    instance_id: str
    group: str
    index: int
    junit_file: str
    classname: str
    name: str


def load_json(path: Path, fallback: Any) -> Any:
    if not path.exists():
        return fallback
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def repo_from_instance_id(instance_id: str) -> str:
    rest = instance_id.removeprefix("swe-tui-bench-")
    owner, sep, tail = rest.partition("--")
    if not sep:
        return instance_id
    repo, sep, _issue = tail.rpartition("-")
    if not sep or not owner or not repo:
        return instance_id
    return f"{owner}/{repo}"


def read_candidates(artifact_dir: Path) -> tuple[list[Candidate], list[str]]:
    candidates: list[Candidate] = []
    errors: list[str] = []
    instance_id = artifact_dir.name

    for group, filename in TARGET_FILES:
        data = load_json(artifact_dir / filename, [])
        if not isinstance(data, list):
            errors.append(f"{filename}: expected JSON array")
            continue

        for index, entry in enumerate(data):
            if not isinstance(entry, dict):
                errors.append(f"{filename}[{index}]: expected object")
                continue

            junit_files = entry.get("junit_files")
            if not isinstance(junit_files, list) or len(junit_files) != 1:
                errors.append(
                    f"{filename}[{index}]: expected exactly one junit_files entry, "
                    f"got {junit_files!r}"
                )
                continue

            candidates.append(
                Candidate(
                    instance_id=instance_id,
                    group=group,
                    index=index,
                    junit_file=Path(str(junit_files[0])).name,
                    classname=str(entry.get("classname") or ""),
                    name=str(entry.get("name") or ""),
                )
            )

    return candidates, errors


def discover_instance_dirs(artifacts_root: Path) -> list[Path]:
    dirs: list[Path] = []
    for path in artifacts_root.iterdir():
        if path.is_dir() and any((path / filename).is_file() for _, filename in TARGET_FILES):
            dirs.append(path)
    return sorted(dirs, key=lambda p: p.name)


def sampled_instance_dirs(artifacts_root: Path, per_repo: int) -> list[Path]:
    by_repo: dict[str, list[Path]] = defaultdict(list)
    for path in discover_instance_dirs(artifacts_root):
        by_repo[repo_from_instance_id(path.name)].append(path)

    sampled: list[Path] = []
    for repo in sorted(by_repo):
        sampled.extend(sorted(by_repo[repo], key=lambda p: p.name)[:per_repo])
    return sampled


def selector_tuple(candidate: Candidate, fields: tuple[str, ...]) -> tuple[str, ...]:
    values = {
        "file": candidate.junit_file,
        "classname": candidate.classname,
        "name": candidate.name,
    }
    return tuple(values[field] for field in fields)


def check_instance(candidates: list[Candidate], fields: tuple[str, ...]) -> tuple[int, list[dict[str, Any]]]:
    counts = Counter(selector_tuple(candidate, fields) for candidate in candidates)
    ambiguous = []
    for candidate in candidates:
        key = selector_tuple(candidate, fields)
        if counts[key] > 1:
            ambiguous.append(
                {
                    "instance_id": candidate.instance_id,
                    "group": candidate.group,
                    "index": candidate.index,
                    "key": key,
                    "count": counts[key],
                }
            )
    return len(candidates) - len(ambiguous), ambiguous


def build_report(instance_dirs: list[Path]) -> dict[str, Any]:
    field_sets = [
        ("name",),
        ("classname", "name"),
        ("file", "name"),
        ("file", "classname", "name"),
    ]
    selector_stats = {"+".join(fields): Counter() for fields in field_sets}
    examples: dict[str, list[dict[str, Any]]] = defaultdict(list)
    group_counts: Counter[str] = Counter()
    repo_counts: Counter[str] = Counter()
    missing_classname = 0
    errors: list[str] = []
    total = 0

    for artifact_dir in instance_dirs:
        repo_counts[repo_from_instance_id(artifact_dir.name)] += 1
        candidates, instance_errors = read_candidates(artifact_dir)
        errors.extend(f"{artifact_dir.name}: {error}" for error in instance_errors)
        total += len(candidates)
        for candidate in candidates:
            group_counts[candidate.group] += 1
            if not candidate.classname:
                missing_classname += 1

        for fields in field_sets:
            stat_key = "+".join(fields)
            unique_count, ambiguous = check_instance(candidates, fields)
            selector_stats[stat_key]["unique"] += unique_count
            selector_stats[stat_key]["ambiguous"] += len(ambiguous)
            if ambiguous and len(examples[stat_key]) < 10:
                examples[stat_key].extend(ambiguous[: 10 - len(examples[stat_key])])

    return {
        "instance_count": len(instance_dirs),
        "repos": dict(repo_counts),
        "target_count": total,
        "group_counts": dict(group_counts),
        "missing_classname_count": missing_classname,
        "error_count": len(errors),
        "errors": errors[:50],
        "selector_stats": {key: dict(value) for key, value in selector_stats.items()},
        "examples": dict(examples),
    }


def print_report(report: dict[str, Any]) -> None:
    print(f"instances: {report['instance_count']}")
    print(f"repos: {len(report['repos'])} {report['repos']}")
    print(f"targets: {report['target_count']} {report['group_counts']}")
    print(f"missing classname: {report['missing_classname_count']}")
    print(f"errors: {report['error_count']}")
    if report["errors"]:
        for error in report["errors"]:
            print(f"  {error}")
    print()
    print("selector uniqueness per sampled benchmark instance:")
    for key, stats in report["selector_stats"].items():
        print(
            f"  {key}: "
            f"unique={stats.get('unique', 0)} "
            f"ambiguous={stats.get('ambiguous', 0)}"
        )
    if report["examples"]:
        print()
        print("ambiguity examples:")
        for key, rows in report["examples"].items():
            print(f"  {key}:")
            for row in rows:
                print(f"    {row}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "instances",
        nargs="*",
        help="Explicit instance ids. If omitted, samples benchmark instances per repo.",
    )
    parser.add_argument("--artifacts-root", type=Path, default=DEFAULT_ARTIFACTS_ROOT)
    parser.add_argument("--per-repo", type=int, default=3)
    parser.add_argument("--all", action="store_true", help="Check all benchmark instances.")
    parser.add_argument("--json", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.instances:
        instance_dirs = [args.artifacts_root / instance for instance in args.instances]
    elif args.all:
        instance_dirs = discover_instance_dirs(args.artifacts_root)
    else:
        instance_dirs = sampled_instance_dirs(args.artifacts_root, args.per_repo)

    report = build_report(instance_dirs)
    if args.json:
        json.dump(report, sys.stdout, indent=2, ensure_ascii=False, sort_keys=True)
        sys.stdout.write("\n")
    else:
        print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
