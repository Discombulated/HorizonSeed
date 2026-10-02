"""Hard case-level deadlines for the headless benchmark.

The parent process owns the wall-clock boundary. It executes one case in a
fresh child process, so a hung API call, retry, worker thread, or descendant
process cannot outlive the case deadline. This module has no application
imports and is safe to use from offline regression tests.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Callable, Iterable, Optional


TERMINAL_STATUSES = frozenset({"success", "partial", "timeout", "failed"})


class ProgressCheckpoint:
    """Append started/completed events for the current case's stages."""

    def __init__(self, path: str | Path, case_id: str):
        self.path = Path(path)
        self.case_id = case_id
        self._started = time.monotonic()

    def _write(self, event: str, stage: str, **details: Any) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "case_id": self.case_id,
            "event": event,
            "stage": stage,
            "elapsed_s": round(time.monotonic() - self._started, 6),
            "details": details,
        }
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            handle.flush()

    def started(self, stage: str, **details: Any) -> None:
        self._write("started", stage, **details)

    def completed(self, stage: str, **details: Any) -> None:
        self._write("completed", stage, **details)


class CaseDeadlineController:
    """Run one case in a child process and enforce a hard deadline."""

    def __init__(
        self,
        state_store: Any,
        worker_command: Iterable[str | Path],
        worker_env: Optional[dict[str, str]] = None,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if getattr(state_store, "namespace", "") != "benchmark":
            raise ValueError("case deadlines require a benchmark StateStore")
        self.state_store = state_store
        self.worker_command = [str(part) for part in worker_command]
        self.worker_env = dict(worker_env or {})
        self._monotonic = monotonic

    def run_case(
        self,
        case_id: str,
        payload: dict[str, Any],
        deadline_seconds: float,
    ) -> dict[str, Any]:
        deadline = float(deadline_seconds)
        if deadline <= 0:
            raise ValueError("case deadline must be greater than zero")
        started = self._monotonic()
        root = self.state_store.root
        root.mkdir(parents=True, exist_ok=True)
        worker_dir = root / "case_workers"
        worker_dir.mkdir(parents=True, exist_ok=True)
        safe_id = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in case_id)
        token = f"{os.getpid()}-{time.time_ns()}"
        result_path = worker_dir / f"{safe_id}-{token}.json"
        progress_path = self.state_store.case_progress_path / f"{safe_id}-{token}.jsonl"
        command = self.worker_command + [
            "--worker-result", str(result_path),
            "--progress-file", str(progress_path),
        ]
        environment = os.environ.copy()
        environment.update(self.worker_env)
        environment["HORIZONSEED_BENCHMARK_RUN_ID"] = self.state_store.run_id
        if os.environ.get("HORIZONSEED_BENCHMARK_DISCOVERY_TRACE", "").strip() == "1":
            environment["HORIZONSEED_BENCHMARK_CASE_ID"] = case_id
            environment["HORIZONSEED_BENCHMARK_DISCOVERY_TRACE_PATH"] = str(self.state_store.discovery_trace_path)
        kwargs: dict[str, Any] = {
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "env": environment,
        }
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        else:
            kwargs["start_new_session"] = True

        timed_out = False
        termination = {"attempted": False, "errors": []}
        stdout: bytes = b""
        stderr: bytes = b""
        process: Optional[subprocess.Popen[bytes]] = None
        try:
            process = subprocess.Popen(command, **kwargs)
            request = json.dumps({"case_id": case_id, "payload": payload}, ensure_ascii=False)
            try:
                stdout, stderr = process.communicate(request.encode("utf-8"), timeout=deadline)
            except subprocess.TimeoutExpired:
                timed_out = True
                termination = self._terminate_process_tree(process)
                try:
                    stdout, stderr = process.communicate(timeout=2.0)
                except subprocess.TimeoutExpired:
                    stdout, stderr = b"", b""
                    termination["errors"].append("worker pipes remained open")
        except Exception as exc:  # noqa: BLE001
            result = self._failed_record(case_id, started, deadline, [], "launch", exc, termination)
            self._finish(result, result_path, [])
            return result

        progress = self._read_progress(progress_path, case_id)
        worker_result = self._read_worker_result(result_path)
        if timed_out:
            result = self._timeout_record(
                case_id, started, deadline, progress, worker_result, termination
            )
        elif worker_result is None:
            returncode = process.returncode if process is not None else None
            detail = self._decode(stderr) or "worker produced no result"
            result = self._failed_record(
                case_id, started, deadline, progress, None,
                RuntimeError(f"worker exited with code {returncode}"), termination, detail,
            )
        else:
            result = self._normalize_result(
                worker_result, case_id, started, deadline, progress, termination
            )
        if stderr:
            result["worker_stderr"] = self._decode(stderr)
        if stdout:
            result["worker_stdout"] = self._decode(stdout)
        self._finish(result, result_path, [])
        return result

    @staticmethod
    def _decode(value: bytes | str) -> str:
        if not value:
            return ""
        return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else str(value)

    def _terminate_process_tree(self, process: subprocess.Popen[bytes]) -> dict[str, Any]:
        errors: list[str] = []
        try:
            if os.name == "nt":
                completed = subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    capture_output=True, text=True, timeout=5.0,
                )
                if completed.returncode != 0:
                    errors.append(completed.stderr.strip() or "taskkill failed")
            else:
                import signal
                os.killpg(process.pid, signal.SIGKILL)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{type(exc).__name__}: {exc}")
        try:
            process.kill()
        except Exception as exc:  # noqa: BLE001
            errors.append(f"fallback kill: {type(exc).__name__}: {exc}")
        return {"attempted": True, "errors": errors}

    def _finish(self, result: dict[str, Any], result_path: Path, cleanup_errors: list[str]) -> None:
        try:
            self.cleanup_case_artifacts(result_path)
        except Exception as exc:  # noqa: BLE001
            cleanup_errors.append(f"{type(exc).__name__}: {exc}")
        result["cleanup"] = {"ok": not cleanup_errors, "errors": cleanup_errors}
        path = self.state_store.case_results_path
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n")
            handle.flush()

    def cleanup_case_artifacts(self, result_path: Path) -> None:
        if result_path.exists():
            result_path.unlink()

    def _read_worker_result(self, path: Path) -> Optional[dict[str, Any]]:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, OSError, json.JSONDecodeError):
            return None
        return value if isinstance(value, dict) else None

    def _read_progress(self, path: Path, case_id: str) -> list[dict[str, Any]]:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        events: list[dict[str, Any]] = []
        for line in lines:
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict) and value.get("case_id") == case_id:
                events.append(value)
        return events

    @staticmethod
    def _progress_metadata(events: list[dict[str, Any]]) -> tuple[list[str], str | None]:
        completed: list[str] = []
        current: str | None = None
        for event in events:
            stage = str(event.get("stage", ""))
            kind = event.get("event")
            if kind == "started":
                current = stage
            elif kind == "completed":
                if stage and stage not in completed:
                    completed.append(stage)
                if current == stage:
                    current = None
        return completed, current

    def _timeout_record(
        self,
        case_id: str,
        started: float,
        deadline: float,
        progress: list[dict[str, Any]],
        worker_result: Optional[dict[str, Any]],
        termination: dict[str, Any],
    ) -> dict[str, Any]:
        completed, failed_stage = self._progress_metadata(progress)
        elapsed = round(self._monotonic() - started, 3)
        partial_work = None
        if worker_result and isinstance(worker_result.get("partial_work"), dict):
            partial_work = worker_result["partial_work"]
        if partial_work is None:
            for event in progress:
                details = event.get("details")
                if isinstance(details, dict) and "partial_work" in details:
                    partial_work = details["partial_work"]
                    break
        return {
            "case_id": case_id,
            "decision": "error",
            "n_findings": 0,
            "finding_class": "none",
            "predicted_findings": [],
            "discovered_claim_pairs": [],
            "evidence_quotes": [],
            "status": "timeout",
            "error": "case execution deadline exceeded",
            "api_calls": 0,
            "model_usage": {},
            "elapsed_s": elapsed,
            "timeout": {
                "reason": "case_deadline_exceeded",
                "deadline_s": deadline,
                "elapsed_s": elapsed,
                "completed_stages": completed,
                "failed_stage": failed_stage,
                "partial_work": partial_work,
            },
            "execution": {
                "status": "timeout",
                "deadline_s": deadline,
                "elapsed_s": elapsed,
                "completed_stages": completed,
                "failed_stage": failed_stage,
                "termination": termination,
            },
        }

    def _failed_record(
        self,
        case_id: str,
        started: float,
        deadline: float,
        progress: list[dict[str, Any]],
        failed_stage: str | None,
        exc: BaseException,
        termination: dict[str, Any],
        detail: str = "",
    ) -> dict[str, Any]:
        completed, current = self._progress_metadata(progress)
        failed_stage = failed_stage or current
        elapsed = round(self._monotonic() - started, 3)
        error = f"{type(exc).__name__}: {detail}" if detail else type(exc).__name__
        return {
            "case_id": case_id,
            "decision": "error",
            "n_findings": 0,
            "finding_class": "none",
            "predicted_findings": [],
            "discovered_claim_pairs": [],
            "evidence_quotes": [],
            "status": "failed",
            "error": error,
            "api_calls": 0,
            "model_usage": {},
            "elapsed_s": elapsed,
            "execution": {
                "status": "failed",
                "deadline_s": deadline,
                "elapsed_s": elapsed,
                "completed_stages": completed,
                "failed_stage": failed_stage,
                "termination": termination,
            },
        }

    def _normalize_result(
        self,
        worker_result: dict[str, Any],
        case_id: str,
        started: float,
        deadline: float,
        progress: list[dict[str, Any]],
        termination: dict[str, Any],
    ) -> dict[str, Any]:
        result = dict(worker_result)
        result["case_id"] = case_id
        worker_status = result.get("status")
        if worker_status in TERMINAL_STATUSES:
            status = str(worker_status)
        elif worker_status and str(worker_status).startswith("error"):
            status = "failed"
        elif result.get("error"):
            status = "failed"
        else:
            status = "success"
        if worker_status != status:
            result["worker_status"] = worker_status
        result["status"] = status
        elapsed = round(self._monotonic() - started, 3)
        completed, failed_stage = self._progress_metadata(progress)
        result["elapsed_s"] = elapsed
        result["execution"] = {
            "status": status,
            "deadline_s": deadline,
            "elapsed_s": elapsed,
            "completed_stages": completed,
            "failed_stage": failed_stage,
            "termination": termination,
        }
        return result


def run_cases(
    controller: CaseDeadlineController,
    rows: Iterable[dict[str, Any]],
    deadline_seconds: float,
    on_result: Optional[Callable[[dict[str, Any]], None]] = None,
) -> list[dict[str, Any]]:
    """Run cases sequentially, continuing after success, failure, or timeout."""
    results: list[dict[str, Any]] = []
    for row in rows:
        case_id = str(row.get("case_id", ""))
        result = controller.run_case(case_id, row, deadline_seconds)
        results.append(result)
        if on_result is not None:
            on_result(result)
    return results
