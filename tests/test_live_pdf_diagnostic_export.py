from pathlib import Path
from types import SimpleNamespace

from tools.run_horizonseed_pdf import export_run_diagnostics


def test_export_run_diagnostics_copies_trace_files(tmp_path):
    state_root = tmp_path / "benchmark" / "runs" / "case-1"
    out_dir = tmp_path / "live-output"
    state_root.mkdir(parents=True)
    out_dir.mkdir()

    discovery = state_root / "discovery_trace.jsonl"
    stage = state_root / "stage_trace.jsonl"
    discovery.write_text('{"stage":"candidate","status":"kept"}\\n', encoding="utf-8")
    stage.write_text('{"stage":"judge","count":1}\\n', encoding="utf-8")

    store = SimpleNamespace(
        discovery_trace_path=discovery,
        stage_trace_path=stage,
    )
    exported = export_run_diagnostics(store, out_dir)

    assert exported == {
        "discovery_trace": "discovery_trace.jsonl",
        "stage_trace": "stage_trace.jsonl",
    }
    assert (out_dir / "discovery_trace.jsonl").read_text(encoding="utf-8") == discovery.read_text(encoding="utf-8")
    assert (out_dir / "stage_trace.jsonl").read_text(encoding="utf-8") == stage.read_text(encoding="utf-8")


def test_export_run_diagnostics_tolerates_missing_traces(tmp_path):
    state_root = tmp_path / "missing"
    state_root.mkdir()
    out_dir = tmp_path / "live-output"
    out_dir.mkdir()
    store = SimpleNamespace(
        discovery_trace_path=state_root / "discovery_trace.jsonl",
        stage_trace_path=state_root / "stage_trace.jsonl",
    )

    assert export_run_diagnostics(store, out_dir) == {}
    assert list(out_dir.iterdir()) == []
