"""Lightweight loader for TUIBench (Python standard library + ``zstd``)."""
from __future__ import annotations

import json
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = ROOT / "data"


class TUIBenchDataset:
    """Read and filter TUIBench main (110) or extension (193) instances."""

    def __init__(self, split: str = "main", data_dir: str | Path = DEFAULT_DATA_DIR) -> None:
        if split not in ("main", "extension"):
            raise ValueError(f"Unknown split {split!r}; expected 'main' or 'extension'.")
        self.split = split
        self.data_dir = Path(data_dir)
        self._records: list[dict[str, Any]] | None = None

    @property
    def _jsonl_path(self) -> Path:
        return self.data_dir / ("datasets.jsonl" if self.split == "main" else "extension.jsonl")

    @property
    def _zst_path(self) -> Path:
        return self.data_dir / (
            "datasets.jsonl.zst" if self.split == "main" else "extension.jsonl.zst"
        )

    def load(self) -> list[dict[str, Any]]:
        """Load all records into memory (reads ``.jsonl`` directly or streams ``.jsonl.zst``)."""
        if self._records is not None:
            return self._records
        if self._jsonl_path.exists():
            text = self._jsonl_path.read_text(encoding="utf-8")
        elif self._zst_path.exists():
            if shutil.which("zstd") is None:
                raise RuntimeError(
                    "Need 'zstd' on PATH to stream compressed datasets. "
                    "Install zstd or run `python3 quickstart.py`."
                )
            text = subprocess.check_output(
                ["zstd", "-dc", str(self._zst_path)], text=True, encoding="utf-8"
            )
        else:
            raise FileNotFoundError(
                f"Dataset file not found: {self._jsonl_path} or {self._zst_path}"
            )
        self._records = [json.loads(line) for line in text.splitlines() if line.strip()]
        return self._records

    def __len__(self) -> int:
        return len(self.load())

    def __iter__(self) -> Iterator[dict[str, Any]]:
        return iter(self.load())

    def get(self, instance_id: str) -> dict[str, Any]:
        for r in self.load():
            if r["instance_id"] == instance_id:
                return r
        raise KeyError(f"Unknown instance_id: {instance_id}")

    def instance_ids(self) -> set[str]:
        return {r["instance_id"] for r in self.load()}

    def iter_instances(
        self,
        *,
        repo: str | None = None,
        symptom: str | None = None,
        symptom_domain: str | None = None,
        root_cause: str | None = None,
        root_cause_domain: str | None = None,
    ) -> Iterator[dict[str, Any]]:
        """Yield instances matching all provided filters."""
        for r in self.load():
            if repo and r.get("repo_id") != repo:
                continue
            if symptom and r.get("symptom") != symptom:
                continue
            if symptom_domain and r.get("symptom_domain") != symptom_domain:
                continue
            if root_cause and r.get("root_cause") != root_cause:
                continue
            if root_cause_domain and r.get("root_cause_domain") != root_cause_domain:
                continue
            yield r

    def summary(self) -> dict[str, Any]:
        rows = self.load()
        return {
            "split": self.split,
            "instances": len(rows),
            "repositories": len({r["repo_id"] for r in rows}),
            "f2p_tests": sum(len(r.get("fail2pass", [])) for r in rows),
            "p2p_tests": sum(len(r.get("pass2pass", [])) for r in rows),
            "by_repo": dict(Counter(r["repo_id"] for r in rows).most_common()),
        }
