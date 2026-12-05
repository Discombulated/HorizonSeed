"""Export benchmark diagnostics alongside live PDF run artifacts."""
from pathlib import Path
import shutil


def export_run_diagnostics(state_store, out_dir: Path) -> dict[str, str]:
    """Copy per-run traces into the uploaded artifact directory.

    The benchmark StateStore lives outside --out-dir. Without this export,
    discovery_trace.jsonl is silently omitted from the GitHub artifact, making
    a zero-finding run impossible to diagnose at candidate/gate level.
    """
    out_dir = Path(out_dir)
    exported = {}
    for label, source in (
        ("discovery_trace", state_store.discovery_trace_path),
        ("stage_trace", state_store.stage_trace_path),
    ):
        source = Path(source)
        if source.is_file():
            destination = out_dir / source.name
            shutil.copy2(source, destination)
            exported[label] = destination.name
    return exported
