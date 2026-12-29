#!/usr/bin/env python3
"""Unified evaluation entrypoint for TUIBench.

Supports three modes:
  1. Dry-run validation (no Docker required):
       python3 evaluate.py predictions.jsonl --dry-run
  2. Prediction evaluation in containers (requires Docker/Podman + images):
       python3 evaluate.py predictions.jsonl -w 1 --image-prefix localhost/swe-tui-bench
  3. Oracle replay of ground-truth golden patches:
       python3 evaluate.py --oracle -n 1 -w 1

Accepted prediction formats:
  - JSONL with one object per line: {"instance_id": "...", "model_patch": "..."}
    (also accepts "patch" instead of "model_patch")
  - JSON dict mapping instance_id -> {"model_patch": "..."} or patch string
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from tuibench import TUIBenchDataset

ROOT = Path(__file__).resolve().parent
VERIFY_SCRIPT = ROOT / "verify_dataset.py"


def load_predictions(path: Path) -> dict[str, str]:
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return {}
    preds: dict[str, str] = {}
    if raw.startswith("{") and path.suffix == ".json":
        obj = json.loads(raw)
        for iid, val in obj.items():
            if isinstance(val, str):
                preds[iid] = val
            elif isinstance(val, dict):
                preds[iid] = str(val.get("model_patch") or val.get("patch") or "")
        return preds
    for line_no, line in enumerate(raw.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        item = json.loads(line)
        if "instance_id" not in item:
            sys.exit(f"[error] Line {line_no} is missing 'instance_id'.")
        iid = item["instance_id"]
        preds[iid] = str(item.get("model_patch") or item.get("patch") or "")
    return preds


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate or evaluate TUIBench predictions.")
    parser.add_argument("predictions", nargs="?", type=Path, help="Path to predictions.jsonl or predictions.json.")
    parser.add_argument("--split", choices=("main", "extension"), default="main", help="Benchmark split.")
    parser.add_argument("--oracle", action="store_true", help="Replay golden_patch oracles via verify_dataset.py.")
    parser.add_argument("--dry-run", action="store_true", help="Validate prediction file format only (no Docker).")
    parser.add_argument("-w", "--workers", type=int, default=1, help="Parallel container workers.")
    parser.add_argument("-n", "--runs", type=int, default=1, help="Runs per instance (for --oracle).")
    parser.add_argument("--image-prefix", default=None, help="Container image prefix (overrides default GHCR template).")
    parser.add_argument(
        "--image-template",
        default="ghcr.io/pippaye/tui-bench:{instance_id_lower}",
        help="Image template passed to verify_dataset.py (default: %(default)s).",
    )
    parser.add_argument("--output-dir", default=None, help="Directory for verification outputs.")
    parser.add_argument("--keep-going", action="store_true", help="Continue on per-instance runtime errors.")
    args = parser.parse_args()

    dataset = TUIBenchDataset(split=args.split)

    if args.oracle:
        dataset_path = dataset._zst_path if dataset._zst_path.exists() else dataset._jsonl_path
        cmd = [sys.executable, str(VERIFY_SCRIPT), str(dataset_path), "-n", str(args.runs), "-w", str(args.workers)]
        if args.image_prefix:
            cmd += ["--image-prefix", args.image_prefix]
        elif args.image_template:
            cmd += ["--image-template", args.image_template]
        if args.output_dir:
            cmd += ["--output-dir", args.output_dir]
        if args.keep_going:
            cmd += ["--keep-going"]
        return subprocess.call(cmd)

    if args.predictions is None:
        parser.error("Provide a predictions file, or pass --oracle.")

    if not args.predictions.exists():
        sys.exit(f"[error] File not found: {args.predictions}")

    preds = load_predictions(args.predictions)
    records = dataset.load()
    valid_ids = {r["instance_id"] for r in records}
    id_to_repo = {r["instance_id"]: r["repo_id"] for r in records}

    unknown = sorted(set(preds) - valid_ids)
    missing = sorted(valid_ids - set(preds))
    empty = sorted(iid for iid in valid_ids if iid in preds and not preds[iid].strip())
    non_empty = [iid for iid in valid_ids if iid in preds and preds[iid].strip()]

    print(f"Split:        {args.split} ({len(records)} instances)")
    print(f"Predictions:  {len(preds)} entries ({len(non_empty)} non-empty, {len(empty)} empty)")
    print(f"Missing IDs:  {len(missing)}")
    if unknown:
        print(f"Unknown IDs:  {len(unknown)} (first 5: {unknown[:5]})")

    if non_empty:
        repo_cov = Counter(id_to_repo[iid] for iid in non_empty)
        print("Coverage:     " + ", ".join(f"{k} ({v})" for k, v in repo_cov.most_common()))

    if args.dry_run:
        print("[ok] Dry-run validation complete (no containers launched).")
        return 1 if unknown else 0

    if not non_empty:
        print("[warn] No non-empty patches to evaluate.")
        return 0

    # Substitute each prediction's patch into a temporary dataset JSONL and invoke verify_dataset.py.
    with tempfile.TemporaryDirectory(prefix="tuibench-eval-") as tmp:
        tmp_dataset = Path(tmp) / "eval_dataset.jsonl"
        with tmp_dataset.open("w", encoding="utf-8") as out:
            for rec in records:
                iid = rec["instance_id"]
                if iid not in preds or not preds[iid].strip():
                    continue
                row = dict(rec)
                row["golden_patch"] = preds[iid]
                out.write(json.dumps(row, ensure_ascii=False) + "\n")

        cmd = [sys.executable, str(VERIFY_SCRIPT), str(tmp_dataset), "-n", "1", "-w", str(args.workers)]
        if args.image_prefix:
            cmd += ["--image-prefix", args.image_prefix]
        elif args.image_template:
            cmd += ["--image-template", args.image_template]
        if args.output_dir:
            cmd += ["--output-dir", args.output_dir]
        if args.keep_going:
            cmd += ["--keep-going"]
        print(f"[..] Running container verification for {len(non_empty)} submitted patches...")
        return subprocess.call(cmd)


if __name__ == "__main__":
    raise SystemExit(main())
