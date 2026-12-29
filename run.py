#!/usr/bin/env python3
"""One-command runner for TUIBench supporting both mini-SWE-agent and OpenHands.

Unpacks the selected harness from ``harnesses/`` on first use, injects the
published GHCR image tags (``ghcr.io/pippaye/tui-bench:<instance_id>``), passes
your API key from an environment variable via a temporary config (never saved
to the repo), runs inference with network isolation, and scores the resulting
patches with ``evaluate.py``.

Examples:
    export OPENAI_API_KEY=sk-...
    python3 run.py --harness miniswe   --model openai/gpt-4o --limit 1
    python3 run.py --harness openhands --model openai/gpt-4o --limit 1

    # Custom OpenAI-compatible endpoint (e.g. DeepSeek, vLLM, LiteLLM proxy):
    export LLM_API_KEY=sk-...
    python3 run.py --harness miniswe --model deepseek/deepseek-chat \\
        --api-base https://api.deepseek.com/v1 --api-key-env LLM_API_KEY --limit 5

    # Preview generated config and command without running containers:
    python3 run.py --harness miniswe --model openai/gpt-4o --limit 1 --dry-run
    python3 run.py --harness openhands --model openai/gpt-4o --limit 1 --dry-run
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from tuibench import TUIBenchDataset

ROOT = Path(__file__).resolve().parent
HARNESS_DIR = ROOT / "harnesses"
EVALUATE_SCRIPT = ROOT / "evaluate.py"

DEFAULT_IMAGE_TEMPLATE = "ghcr.io/pippaye/tui-bench:{instance_id_lower}"

HARNESS_SPECS = {
    "miniswe": {
        "archive": HARNESS_DIR / "mini-swe-agent.tar.zst",
        "dir_name": "mini-swe-agent",
        "default_steps": 250,
    },
    "openhands": {
        "archive": HARNESS_DIR / "openhands.tar.zst",
        "dir_name": "openhands",
        "default_steps": 100,
    },
}


def detect_runtime(requested: str | None) -> str:
    if requested:
        if shutil.which(requested) is None:
            sys.exit(f"[error] Container runtime '{requested}' not found on PATH.")
        return requested
    for rt in ("podman", "docker"):
        if shutil.which(rt):
            return rt
    sys.exit("[error] Neither 'podman' nor 'docker' found on PATH.")


def resolve_api_key(model: str, explicit_env: str | None) -> tuple[str | None, str]:
    if explicit_env:
        return os.environ.get(explicit_env), explicit_env
    m = model.lower()
    candidates = []
    if "anthropic" in m or "claude" in m:
        candidates += ["ANTHROPIC_API_KEY"]
    if "deepseek" in m:
        candidates += ["DEEPSEEK_API_KEY"]
    if "gemini" in m or "google" in m:
        candidates += ["GEMINI_API_KEY", "GOOGLE_API_KEY"]
    candidates += ["OPENAI_API_KEY", "LLM_API_KEY", "API_KEY"]
    for name in candidates:
        if os.environ.get(name):
            return os.environ[name], name
    return None, candidates[0]


def ensure_harness(harness: str, dry_run: bool) -> Path:
    spec = HARNESS_SPECS[harness]
    target = HARNESS_DIR / spec["dir_name"]
    if target.exists() and any(target.iterdir()):
        return target
    archive: Path = spec["archive"]
    if not archive.exists():
        sys.exit(f"[error] Harness archive missing: {archive}")
    if dry_run:
        print(f"[dry] Would unpack {archive.relative_to(ROOT)} -> {target.relative_to(ROOT)}")
        return target
    if shutil.which("zstd") is None:
        sys.exit("[error] 'zstd' is required on PATH to unpack harness archives.")
    print(f"[..] Unpacking {archive.relative_to(ROOT)} -> {target.relative_to(ROOT)}")
    target.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["tar", "--zstd", "-xf", str(archive), "-C", str(target), "--strip-components=1"],
        check=True,
    )
    return target


def select_instances(
    split: str,
    repo: str | None,
    filter_regex: str | None,
    limit: int | None,
) -> list[dict]:
    ds = TUIBenchDataset(split=split)
    rows = list(ds.iter_instances(repo=repo))
    if filter_regex:
        pat = re.compile(filter_regex)
        rows = [r for r in rows if pat.search(r["instance_id"])]
    if limit is not None:
        rows = rows[:limit]
    if not rows:
        sys.exit("[error] No instances matched the provided filters.")
    return rows


def write_dataset_jsonl(
    rows: list[dict],
    out_path: Path,
    image_template: str | None,
    image_prefix: str | None,
) -> None:
    with out_path.open("w", encoding="utf-8") as f:
        for r in rows:
            item = dict(r)
            iid = item["instance_id"]
            if image_prefix:
                item["container_image"] = f"{image_prefix.rstrip('/')}/{iid}:latest".lower()
            elif image_template:
                item["container_image"] = image_template.format(
                    instance_id=iid,
                    instance_id_lower=iid.lower(),
                )
            f.write(json.dumps(item, ensure_ascii=False) + "\n")


def yaml_quote(val: str) -> str:
    return json.dumps(val)


def convert_openhands_output(output_dir: Path, preds_path: Path) -> int:
    candidates = sorted(output_dir.rglob("output.jsonl"))
    if not candidates:
        return 0
    latest = candidates[-1]
    count = 0
    with latest.open(encoding="utf-8") as inp, preds_path.open("w", encoding="utf-8") as out:
        for line in inp:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            iid = rec.get("instance_id")
            patch = ""
            tr = rec.get("test_result")
            if isinstance(tr, dict):
                patch = str(tr.get("git_patch") or "")
            if iid:
                out.write(json.dumps({"instance_id": iid, "model_patch": patch}) + "\n")
                count += 1
    return count


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run mini-SWE-agent or OpenHands on TUIBench with a single command."
    )
    parser.add_argument(
        "--harness",
        choices=("miniswe", "openhands"),
        default="miniswe",
        help="Evaluation harness to run (default: miniswe).",
    )
    parser.add_argument(
        "--model",
        required=True,
        help="Model identifier (e.g. openai/gpt-4o, anthropic/claude-sonnet-4-20250514, deepseek/deepseek-chat).",
    )
    parser.add_argument("--api-base", default=None, help="Optional custom API base URL.")
    parser.add_argument("--api-key-env", default=None, help="Environment variable holding the API key.")
    parser.add_argument("--split", choices=("main", "extension"), default="main", help="Dataset split.")
    parser.add_argument("--repo", default=None, help="Filter by exact repo_id (e.g. neovim/neovim).")
    parser.add_argument("--filter", default=None, help="Regex filter on instance_id.")
    parser.add_argument("--limit", type=int, default=None, help="Run only the first N selected instances.")
    parser.add_argument("-w", "--workers", type=int, default=1, help="Parallel workers.")
    parser.add_argument("--max-steps", type=int, default=None, help="Step/iteration limit (default: 250 miniswe / 100 openhands).")
    parser.add_argument("--cost-limit", type=float, default=5.0, help="Per-instance USD cost limit (default: 5.0).")
    parser.add_argument("--runtime", choices=("docker", "podman"), default=None, help="Container runtime (auto-detected).")
    parser.add_argument("--image-prefix", default=None, help="Local image prefix override (e.g. localhost/swe-tui-bench).")
    parser.add_argument("--image-template", default=DEFAULT_IMAGE_TEMPLATE, help="GHCR image template (default: %(default)s).")
    parser.add_argument("--output-dir", type=Path, default=None, help="Output directory (default: runs/<harness>-<ts>).")
    parser.add_argument("--no-eval", action="store_true", help="Skip automatic evaluate.py verification after inference.")
    parser.add_argument("--dry-run", action="store_true", help="Print resolved config and command without running.")
    args = parser.parse_args()

    api_key, key_env = resolve_api_key(args.model, args.api_key_env)
    if not api_key and not args.dry_run:
        sys.exit(
            f"[error] No API key found (checked {key_env} and common fallbacks). "
            f"Export {key_env}=... or pass --api-key-env <VAR>."
        )

    runtime = detect_runtime(args.runtime)
    rows = select_instances(args.split, args.repo, args.filter, args.limit)
    max_steps = args.max_steps or HARNESS_SPECS[args.harness]["default_steps"]
    safe_model = re.sub(r"[^A-Za-z0-9_.-]+", "-", args.model).strip("-")
    out_dir = (args.output_dir or (ROOT / "runs" / f"{args.harness}-{safe_model}-{int(time.time())}")).resolve()
    harness_root = ensure_harness(args.harness, args.dry_run)

    print(f"Harness:    {args.harness}")
    print(f"Model:      {args.model}")
    print(f"API key:    from ${key_env}" + (f" (set)" if api_key else " (NOT SET - dry-run)"))
    if args.api_base:
        print(f"API base:   {args.api_base}")
    print(f"Runtime:    {runtime}")
    print(f"Instances:  {len(rows)} ({args.split})")
    print(f"Limits:     {max_steps} steps/iters, ${args.cost_limit:.2f}/task, {args.workers} worker(s)")
    print(f"Images:     {args.image_prefix + '/<id>:latest' if args.image_prefix else args.image_template}")
    print(f"Output:     {out_dir}")

    if not args.dry_run:
        if shutil.which("uv") is None:
            sys.exit("[error] 'uv' is required on PATH to run the evaluation harnesses.")
        out_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="tuibench-run-") as tmp:
        tmp_dir = Path(tmp)
        dataset_path = tmp_dir / "dataset.jsonl"
        write_dataset_jsonl(rows, dataset_path, args.image_template, args.image_prefix)

        if args.harness == "miniswe":
            run_args = ["--rm", "--volume", "swe-tui-cache:/opt/swe-tui/cache"]
            if runtime == "podman":
                run_args.insert(1, "podman")
                run_args.insert(1, "--network")
            agent_cfg = tmp_dir / "agent.yaml"
            agent_cfg.write_text(
                "\n".join([
                    "agent:",
                    f"  cost_limit: {args.cost_limit}",
                    f"  step_limit: {max_steps}",
                    "  wall_time_limit_seconds: 0",
                    "environment:",
                    "  timeout: 120",
                    '  container_timeout: "24h"',
                    "  container_check_timeout: 30",
                    "  container_check_attempts: 3",
                    f"  run_args: {json.dumps(run_args)}",
                    "model:",
                    "  model_kwargs:",
                    "    temperature: 0.0",
                    "    top_p: 0.95",
                    "",
                ]),
                encoding="utf-8",
            )
            model_lines = [
                "model:",
                f"  model_name: {yaml_quote(args.model)}",
                '  model_class: "litellm"',
                '  cost_tracking: "ignore_errors"',
                "  model_kwargs:",
                f"    api_key: {yaml_quote(api_key or '<FROM_ENV>')}",
            ]
            if args.api_base:
                model_lines.append(f"    api_base: {yaml_quote(args.api_base)}")
            model_cfg = tmp_dir / "model.yaml"
            model_cfg.write_text("\n".join(model_lines) + "\n", encoding="utf-8")

            cmd = [
                "uv", "run", "mini-extra", "swe-tui-bench",
                "-d", str(dataset_path),
                "-c", "swe_tui_bench",
                "-c", str(agent_cfg),
                "-c", str(model_cfg),
                "-w", str(args.workers),
                "-o", str(out_dir),
            ]
            preds_file = out_dir / "all_preds.jsonl"
        else:
            llm_cfg_obj: dict[str, object] = {
                "model": args.model,
                "api_key": api_key or "<FROM_ENV>",
            }
            if args.api_base:
                llm_cfg_obj["base_url"] = args.api_base
            llm_cfg = tmp_dir / "llm_config.json"
            llm_cfg.write_text(json.dumps(llm_cfg_obj, indent=2) + "\n", encoding="utf-8")

            cmd = [
                "uv", "run", "multiswebench-infer",
                str(llm_cfg),
                "--dataset", str(dataset_path),
                "--split", "train",
                "--workspace", "docker",
                "--container-runtime", runtime,
                "--output-dir", str(out_dir),
                "--num-workers", str(args.workers),
                "--max-iterations", str(max_steps),
            ]
            if args.image_prefix:
                cmd += ["--base-image-prefix", args.image_prefix]
            else:
                cmd += ["--base-image-template", args.image_template]
            preds_file = out_dir / "preds.jsonl"

        if args.dry_run:
            print(f"[dry] Would run in {harness_root}:")
            print("      " + " ".join(cmd))
            print("[ok] Dry-run complete.")
            return 0

        print(f"[..] Running {args.harness}...")
        rc = subprocess.call(cmd, cwd=str(harness_root))
        if rc != 0:
            sys.stderr.write(f"[warn] Harness exited with code {rc}.\n")

        if args.harness == "openhands":
            n = convert_openhands_output(out_dir, preds_file)
            print(f"[ok] Extracted {n} predictions -> {preds_file}")

        if args.no_eval:
            return rc

        if not preds_file.exists():
            alt = out_dir / "preds.json"
            if alt.exists():
                preds_file = alt
            else:
                print(f"[warn] No predictions file found in {out_dir}; skipping evaluation.")
                return rc

        eval_cmd = [
            sys.executable, str(EVALUATE_SCRIPT), str(preds_file),
            "--split", args.split, "-w", str(args.workers),
            "--output-dir", str(out_dir / "verification"),
        ]
        if args.image_prefix:
            eval_cmd += ["--image-prefix", args.image_prefix]
        elif args.image_template:
            eval_cmd += ["--image-template", args.image_template]
        print("[..] Running hidden F2P/P2P verification...")
        return subprocess.call(eval_cmd)


if __name__ == "__main__":
    raise SystemExit(main())
