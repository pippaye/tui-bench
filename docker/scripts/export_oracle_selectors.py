#!/usr/bin/env python3
"""Export compact final F2P/P2P testcase selector JSON files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
CONSTRUCTION_ROOT = SCRIPT_DIR.parent
DEFAULT_ARTIFACTS_ROOT = CONSTRUCTION_ROOT / "artifacts"
EXPORTS = (
    ("fail2pass.candidates.json", "f2p.json"),
    ("pass2pass.candidates.json", "p2p.json"),
)


class ExportError(RuntimeError):
    pass


def load_json_array(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ExportError(f"{path}: expected JSON array")
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            raise ExportError(f"{path}[{index}]: expected JSON object")
    return data


def selector_from_candidate(path: Path, index: int, candidate: dict[str, Any]) -> dict[str, str]:
    junit_files = candidate.get("junit_files")
    if not isinstance(junit_files, list) or len(junit_files) != 1:
        raise ExportError(
            f"{path}[{index}]: expected exactly one junit_files entry, got {junit_files!r}"
        )

    name = candidate.get("name")
    if not isinstance(name, str) or not name:
        raise ExportError(f"{path}[{index}]: missing non-empty name")

    classname = candidate.get("classname")
    if classname is None:
        classname = ""
    if not isinstance(classname, str):
        raise ExportError(f"{path}[{index}]: classname must be a string or null")

    return {
        "file": Path(str(junit_files[0])).name,
        "classname": classname,
        "name": name,
    }


def export_instance(artifact_dir: Path) -> dict[str, int]:
    counts: dict[str, int] = {}
    for source_name, output_name in EXPORTS:
        source = artifact_dir / source_name
        if not source.exists():
            continue

        candidates = load_json_array(source)
        selectors = [
            selector_from_candidate(source, index, candidate)
            for index, candidate in enumerate(candidates)
        ]

        output = artifact_dir / output_name
        with output.open("w", encoding="utf-8") as f:
            json.dump(selectors, f, indent=2, ensure_ascii=False)
            f.write("\n")
        counts[output_name] = len(selectors)
    return counts


def discover_artifact_dirs(artifacts_root: Path) -> list[Path]:
    return sorted(
        path
        for path in artifacts_root.iterdir()
        if path.is_dir() and any((path / source_name).exists() for source_name, _ in EXPORTS)
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert fail2pass/pass2pass candidate files into compact f2p/p2p selectors."
    )
    parser.add_argument(
        "instances",
        nargs="*",
        help="Optional instance ids. Defaults to every artifact directory with candidate JSON.",
    )
    parser.add_argument("--artifacts-root", type=Path, default=DEFAULT_ARTIFACTS_ROOT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.instances:
        artifact_dirs = [args.artifacts_root / instance_id for instance_id in args.instances]
    else:
        artifact_dirs = discover_artifact_dirs(args.artifacts_root)

    total_files = 0
    total_selectors = 0
    for artifact_dir in artifact_dirs:
        if not artifact_dir.is_dir():
            raise ExportError(f"missing artifact directory: {artifact_dir}")
        counts = export_instance(artifact_dir)
        if counts:
            total_files += len(counts)
            total_selectors += sum(counts.values())
            detail = ", ".join(f"{name}={count}" for name, count in sorted(counts.items()))
            print(f"{artifact_dir.name}: {detail}")

    print(f"exported {total_files} files with {total_selectors} selectors")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
