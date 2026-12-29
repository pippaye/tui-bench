#!/usr/bin/env python3
"""Quick setup helper for TUIBench.

Uses only the Python standard library for downloads and checksum verification;
requires ``zstd`` on PATH to decompress ``data/datasets.jsonl.zst``.

Examples:
    python3 quickstart.py                # decompress main dataset and print summary
    python3 quickstart.py --extension    # also decompress the 193-instance extension set
    python3 quickstart.py --images       # download & verify prebuilt images (9.27 GB)
    python3 quickstart.py --experiments  # download & verify raw trajectories (2.10 GB)
    python3 quickstart.py --check        # verify SHA-256 of any downloaded archives
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from tuibench import TUIBenchDataset

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

ARCHIVES = {
    "images": {
        "path": DATA / "images.tar.zst",
        "sha256": DATA / "images.tar.zst.sha256",
        "url": "https://pub-85105a074bbe42a1a7391dc65f34f814.r2.dev/images.tar.zst",
        "label": "prebuilt container images (9.27 GB)",
    },
    "experiments": {
        "path": DATA / "experiments.tar.zst",
        "sha256": DATA / "experiments.tar.zst.sha256",
        "url": "https://pub-85105a074bbe42a1a7391dc65f34f814.r2.dev/experiments.tar.zst",
        "label": "raw trajectories & verification logs (2.10 GB)",
    },
}


def decompress(zst_path: Path, out_path: Path) -> None:
    if out_path.exists() and out_path.stat().st_size > 0:
        print(f"[ok] {out_path.relative_to(ROOT)} already exists.")
        return
    if not zst_path.exists():
        sys.exit(f"[error] Missing {zst_path}")
    if shutil.which("zstd") is None:
        sys.exit("[error] 'zstd' is not installed on PATH. Install zstd and rerun.")
    print(f"[..] Decompressing {zst_path.relative_to(ROOT)} -> {out_path.relative_to(ROOT)}")
    subprocess.run(["zstd", "-d", "-q", "-f", str(zst_path), "-o", str(out_path)], check=True)
    print(f"[ok] Wrote {out_path.relative_to(ROOT)} ({out_path.stat().st_size:,} bytes)")


def expected_sha256(sha_file: Path) -> str:
    return sha_file.read_text(encoding="utf-8").strip().split()[0].lower()


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_archive(name: str) -> bool:
    info = ARCHIVES[name]
    path: Path = info["path"]
    if not path.exists():
        print(f"[--] {path.relative_to(ROOT)} not downloaded yet ({info['label']}).")
        return False
    want = expected_sha256(info["sha256"])
    print(f"[..] Checking SHA-256 of {path.relative_to(ROOT)} ...")
    got = compute_sha256(path)
    if got != want:
        print(f"[FAIL] {path.relative_to(ROOT)}: expected {want}, got {got}")
        return False
    print(f"[ok] {path.relative_to(ROOT)} matches SHA-256.")
    return True


def download_archive(name: str) -> None:
    info = ARCHIVES[name]
    dest: Path = info["path"]
    part = dest.with_suffix(dest.suffix + ".part")
    want = expected_sha256(info["sha256"])
    if dest.exists() and verify_archive(name):
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    headers: dict[str, str] = {}
    mode = "wb"
    existing = 0
    if part.exists():
        existing = part.stat().st_size
        headers["Range"] = f"bytes={existing}-"
        mode = "ab"
    req = urllib.request.Request(info["url"], headers=headers)
    print(f"[..] Downloading {info['label']} -> {dest.relative_to(ROOT)} (resume from {existing:,} bytes)")
    with urllib.request.urlopen(req) as resp, part.open(mode) as out:
        if resp.status == 200 and existing > 0:
            out.close()
            part.unlink()
            existing = 0
            out = part.open("wb")
        total = resp.headers.get("Content-Length")
        total_bytes = int(total) + existing if total is not None else None
        done = existing
        last_pct = -1
        while True:
            chunk = resp.read(4 * 1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if total_bytes:
                pct = int(done * 100 / total_bytes)
                if pct >= last_pct + 5:
                    print(f"     {pct:3d}% ({done / 1e9:.2f} / {total_bytes / 1e9:.2f} GB)", flush=True)
                    last_pct = pct
    got = compute_sha256(part)
    if got != want:
        sys.exit(f"[FAIL] Checksum mismatch for {part}: expected {want}, got {got}")
    part.replace(dest)
    print(f"[ok] Verified and saved {dest.relative_to(ROOT)}.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare TUIBench dataset and optional large archives.")
    parser.add_argument("--extension", action="store_true", help="Also decompress extension.jsonl.zst (193 instances).")
    parser.add_argument("--images", action="store_true", help="Download and verify prebuilt container images.")
    parser.add_argument("--experiments", action="store_true", help="Download and verify raw trajectories archive.")
    parser.add_argument("--check", action="store_true", help="Verify SHA-256 of any downloaded external archives.")
    args = parser.parse_args()

    decompress(DATA / "datasets.jsonl.zst", DATA / "datasets.jsonl")
    s = TUIBenchDataset("main").summary()
    print(
        f"[ok] Main set: {s['instances']} instances across {s['repositories']} repositories "
        f"({s['f2p_tests']} F2P, {s['p2p_tests']:,} P2P tests)."
    )

    if args.extension:
        decompress(DATA / "extension.jsonl.zst", DATA / "extension.jsonl")
        se = TUIBenchDataset("extension").summary()
        print(
            f"[ok] Extension set: {se['instances']} instances across {se['repositories']} repositories "
            f"({se['f2p_tests']} F2P, {se['p2p_tests']:,} P2P tests)."
        )

    if args.images:
        download_archive("images")
    if args.experiments:
        download_archive("experiments")
    if args.check:
        ok = True
        for name in ARCHIVES:
            if ARCHIVES[name]["path"].exists():
                ok = verify_archive(name) and ok
            else:
                verify_archive(name)
        if not ok:
            sys.exit(1)

    if not (args.images or args.experiments or args.check):
        print()
        print("Next steps:")
        print("  - Validate predictions:  python3 evaluate.py preds.jsonl --dry-run")
        print("  - Load prebuilt images:  python3 quickstart.py --images && zstd -dc data/images.tar.zst | docker load")
        print("  - Replay oracle tests:   python3 evaluate.py --oracle -n 1 -w 1")


if __name__ == "__main__":
    main()
