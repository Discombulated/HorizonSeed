"""Synthetic subprocess worker used by Phase 2 deadline tests."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
from benchmark_deadline import ProgressCheckpoint  # noqa: E402


def _event(checkpoint, event, stage, **details):
    if event == "started":
        checkpoint.started(stage, **details)
    else:
        checkpoint.completed(stage, **details)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker-result", type=Path, required=True)
    parser.add_argument("--progress-file", type=Path, required=True)
    args = parser.parse_args()
    request = json.load(sys.stdin)
    case_id = str(request["case_id"])
    payload = request.get("payload", {})
    mode = str(payload.get("mode", "success"))
    checkpoint = ProgressCheckpoint(args.progress_file, case_id)
    _event(checkpoint, "started", "pass1")
    if mode == "timeout":
        # This is deliberately uninterruptible Python code. The parent must
        # terminate the process tree, not merely abandon a worker thread.
        checkpoint.completed("pass1", partial_work={"pass1": "complete"})
        _event(checkpoint, "started", "pass2", partial_work={"pass1": "complete"})
        child = subprocess.Popen([
            sys.executable, "-c", "import time; time.sleep(30)"
        ])
        pid_file = payload.get("pid_file")
        if pid_file:
            Path(pid_file).write_text(str(child.pid), encoding="utf-8")
        while True:
            time.sleep(1.0)
    if mode == "partial":
        checkpoint.completed("pass1", partial_work={"pass1": "complete"})
        result = {
            "case_id": case_id,
            "status": "partial",
            "decision": "partial",
            "partial_work": {"pass1": "complete"},
            "n_findings": 0,
        }
    elif mode == "failed":
        checkpoint.completed("pass1")
        _event(checkpoint, "started", "pass2")
        result = {
            "case_id": case_id,
            "status": "failed",
            "decision": "error",
            "error": "synthetic pass2 failure",
            "n_findings": 0,
        }
    else:
        for stage in ("pass1", "pass2", "final"):
            _event(checkpoint, "completed", stage)
        result = {
            "case_id": case_id,
            "status": "success",
            "decision": "reject",
            "n_findings": 0,
        }
    args.worker_result.write_text(json.dumps(result), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
