"""Synthetic V4.3 Phase 2 coverage for hard case deadlines.

These tests use only a tiny subprocess worker. They never import HorizonSeed or
make an API request.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import time

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from benchmark_deadline import CaseDeadlineController, ProgressCheckpoint, run_cases  # noqa: E402
from state_store import StateStore  # noqa: E402


WORKER = REPO / "tests" / "_v43_deadline_worker.py"


def _controller(tmp_path, run_id="phase2-test") -> CaseDeadlineController:
    store = StateStore.benchmark(tmp_path, run_id=run_id)
    return CaseDeadlineController(store, [sys.executable, str(WORKER)])


def _rows():
    return [
        {"case_id": "BLOCKED", "mode": "timeout"},
        {"case_id": "PARTIAL", "mode": "partial"},
        {"case_id": "FAILED", "mode": "failed"},
        {"case_id": "AFTER", "mode": "success"},
    ]


def test_controller_persists_success_and_continues(tmp_path):
    controller = _controller(tmp_path)
    result = controller.run_case("OK", {"mode": "success"}, 2.0)
    assert result["status"] == "success"
    assert result["execution"]["completed_stages"] == ["pass1", "pass2", "final"]
    assert result["cleanup"]["ok"] is True
    assert controller.state_store.case_results_path.exists()


def test_timeout_reports_stage_partial_work_and_hard_termination(tmp_path):
    controller = _controller(tmp_path)
    pid_file = tmp_path / "descendant.pid"
    result = controller.run_case(
        "BLOCKED", {"mode": "timeout", "pid_file": str(pid_file)}, 0.35
    )
    assert result["status"] == "timeout"
    assert result["timeout"]["reason"] == "case_deadline_exceeded"
    assert result["timeout"]["failed_stage"] == "pass2"
    assert result["timeout"]["completed_stages"] == ["pass1"]
    assert result["timeout"]["partial_work"] == {"pass1": "complete"}
    assert result["execution"]["termination"]["attempted"] is True
    assert result["cleanup"]["ok"] is True
    assert result["elapsed_s"] >= 0.3
    descendant_pid = int(pid_file.read_text(encoding="utf-8"))
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        try:
            os.kill(descendant_pid, 0)
        except OSError:
            break
        time.sleep(0.05)
    else:
        raise AssertionError("deadline termination left a descendant process alive")


def test_partial_failed_and_success_are_distinct_terminal_states(tmp_path):
    controller = _controller(tmp_path)
    results = run_cases(controller, _rows(), 2.0)
    assert [row["status"] for row in results] == ["timeout", "partial", "failed", "success"]
    assert results[0]["case_id"] == "BLOCKED"
    assert results[3]["case_id"] == "AFTER"
    assert results[1]["partial_work"] == {"pass1": "complete"}
    assert results[2]["execution"]["failed_stage"] == "pass2"
    assert results[3]["cleanup"]["ok"] is True


def test_cleanup_failure_is_captured_and_next_case_still_runs(tmp_path):
    controller = _controller(tmp_path)
    original = controller.cleanup_case_artifacts
    seen = []

    def fail_cleanup(path):
        seen.append(path)
        raise OSError("synthetic cleanup failure")

    controller.cleanup_case_artifacts = fail_cleanup  # type: ignore[method-assign]
    first = controller.run_case("CLEANUP", {"mode": "success"}, 2.0)
    assert first["cleanup"]["ok"] is False
    assert "synthetic cleanup failure" in first["cleanup"]["errors"][0]
    controller.cleanup_case_artifacts = original  # type: ignore[method-assign]
    second = controller.run_case("AFTER-CLEANUP", {"mode": "success"}, 2.0)
    assert second["status"] == "success"
    assert len(seen) == 1


def test_progress_checkpoint_is_append_only_and_store_scoped(tmp_path):
    store = StateStore.benchmark(tmp_path, run_id="checkpoint-test")
    path = store.case_progress_path / "case.jsonl"
    checkpoint = ProgressCheckpoint(path, "CASE")
    checkpoint.started("pass1")
    checkpoint.completed("pass1")
    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [line["event"] for line in lines] == ["started", "completed"]
    assert all(line["case_id"] == "CASE" for line in lines)
    assert store.root != tmp_path
