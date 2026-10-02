"""Explicit persistence namespaces for production and benchmark execution.

The application must never discover a persistence path implicitly from the
current working directory. A caller chooses a ``StateStore`` and passes it
through the engine instead. Production keeps the established ledger paths;
benchmark runs are placed below ``benchmark/runs/<run-id>`` so their mutable
state cannot overlap with production or with another run.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import uuid
from typing import Any, Dict


REPO_ROOT = Path(__file__).resolve().parent
_SAFE_RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


@dataclass(frozen=True)
class StateStore:
    """Paths owned by one execution namespace.

    ``root`` is the directory containing all mutable state for the namespace.
    The class is deliberately path-oriented: existing JSON persistence code
    can continue to use atomic replacement while receiving an explicit store
    boundary from the application and benchmark harnesses.
    """

    namespace: str
    root: Path
    run_id: str = ""

    def __post_init__(self) -> None:
        if self.namespace not in {"production", "benchmark"}:
            raise ValueError("state namespace must be 'production' or 'benchmark'")
        if self.namespace == "benchmark" and not _SAFE_RUN_ID.fullmatch(self.run_id or ""):
            raise ValueError("benchmark state requires a safe run id")
        object.__setattr__(self, "root", Path(self.root).resolve())

    @classmethod
    def production(cls, repo_root: Path = REPO_ROOT) -> "StateStore":
        root = Path(repo_root).resolve()
        return cls("production", root, run_id="production")

    @classmethod
    def benchmark(
        cls,
        repo_root: Path = REPO_ROOT,
        run_id: str | None = None,
    ) -> "StateStore":
        root = Path(repo_root).resolve()
        run_id = uuid.uuid4().hex if run_id is None else run_id
        if not _SAFE_RUN_ID.fullmatch(run_id):
            raise ValueError("benchmark run id must contain only letters, digits, '.', '_' or '-'")
        return cls("benchmark", root / "benchmark" / "runs" / run_id, run_id=run_id)

    @classmethod
    def from_environment(cls, repo_root: Path = REPO_ROOT) -> "StateStore":
        """Select a store for a headless Streamlit/AppTest process.

        Production remains the default. A benchmark harness must opt in with
        ``HORIZONSEED_BENCHMARK_RUN_ID``; the marker is read before importing
        the app so its module-level calibration and trace paths are isolated.
        """
        import os

        run_id = os.environ.get("HORIZONSEED_BENCHMARK_RUN_ID", "").strip()
        if run_id:
            return cls.benchmark(repo_root, run_id=run_id)
        return cls.production(repo_root)

    @property
    def memory_path(self) -> Path:
        return self.root / ("horizonseed_memory.json" if self.namespace == "production" else "memory.json")

    @property
    def evidence_ledger_path(self) -> Path:
        return self.root / ("horizonseed_evidence_ledger.json" if self.namespace == "production" else "evidence_ledger.json")

    @property
    def calibration_pairs_path(self) -> Path:
        return self.root / ("judge_calibration_pairs.jsonl" if self.namespace == "production" else "calibration_pairs.jsonl")

    @property
    def calibration_model_path(self) -> Path:
        return self.root / ("judge_calibration.json" if self.namespace == "production" else "calibration.json")

    @property
    def stage_trace_path(self) -> Path:
        return self.root / "stage_trace.jsonl"

    @property
    def case_results_path(self) -> Path:
        return self.root / "case_results.jsonl"

    @property
    def case_progress_path(self) -> Path:
        return self.root / "case_progress"

    @property
    def discovery_trace_path(self) -> Path:
        """Ordered raw-discovery diagnostics for this namespace."""
        return self.root / "discovery_trace.jsonl"

    def paths(self) -> Dict[str, Path]:
        return {
            "memory": self.memory_path,
            "evidence_ledger": self.evidence_ledger_path,
            "calibration_pairs": self.calibration_pairs_path,
            "calibration_model": self.calibration_model_path,
            "stage_trace": self.stage_trace_path,
            "case_results": self.case_results_path,
            "case_progress": self.case_progress_path,
            "discovery_trace": self.discovery_trace_path,
        }

    def ensure_root(self) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        return self.root

    def cleanup(self) -> None:
        """Remove only this namespace's run directory.

        Production cleanup is intentionally unsupported: removing a
        production store is an application lifecycle operation, not a
        benchmark cleanup operation.
        """
        if self.namespace != "benchmark":
            raise PermissionError("production state cannot be removed by a benchmark store")
        shutil.rmtree(self.root, ignore_errors=True)

    def is_benchmark_namespace(self) -> bool:
        return self.namespace == "benchmark"

    def describe(self) -> Dict[str, Any]:
        return {
            "namespace": self.namespace,
            "root": str(self.root),
            "run_id": self.run_id,
            "paths": {name: str(path) for name, path in self.paths().items()},
        }


def production_state_store(repo_root: Path = REPO_ROOT) -> StateStore:
    return StateStore.production(repo_root)
