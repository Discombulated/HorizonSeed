"""Record the actual checkout, runtime, inputs and inspectable output."""
from hashlib import sha256
from pathlib import Path
import json
from importlib import metadata
import platform
import subprocess
import sys

VERSION = "intelligence-run/2"


def digest(data):
    return sha256(data).hexdigest()


def _command(args, cwd=None):
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=15, check=False)
        return (p.stdout + p.stderr).strip() if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def _git_state(root):
    top = _command(["git", "rev-parse", "--show-toplevel"], root)
    if not top:
        return {"available": False, "commit": None, "tree": None, "clean": None}
    try:
        root.relative_to(Path(top).resolve())
    except ValueError:
        return {"available": False, "commit": None, "tree": None, "clean": None}
    commit = _command(["git", "rev-parse", "HEAD"], root)
    tree = _command(["git", "rev-parse", "HEAD^{tree}"], root)
    status = _command(["git", "status", "--porcelain=v1", "--untracked-files=normal"], root)
    lines = status.splitlines() if status is not None else []
    return {"available": bool(commit and tree and status is not None), "commit": commit, "tree": tree,
            "clean": not lines if status is not None else None,
            "tracked_changes": sum(not line.startswith("??") for line in lines),
            "untracked_entries": sum(line.startswith("??") for line in lines),
            "status_sha256": digest(status.encode()) if status is not None else None}


def _loaded_components(root):
    hashes = {}
    for name, module in sorted(list(sys.modules.items())):
        if name != "horizonseed_engine" and not name.startswith("horizonseed_engine."):
            continue
        filename = getattr(module, "__file__", None)
        if not filename:
            continue
        path = Path(filename).resolve()
        if path.suffix != ".py" or not path.is_relative_to(root):
            continue
        hashes[path.relative_to(root).as_posix()] = digest(path.read_bytes())
    return hashes


def _third_party_versions():
    loaded = {name.split(".")[0] for name in sys.modules}
    loaded -= sys.stdlib_module_names | {"horizonseed_engine", "__main__"}
    mapping = metadata.packages_distributions()
    distributions = sorted({dist for name in loaded for dist in mapping.get(name, ())})
    return {dist: metadata.version(dist) for dist in distributions}


def make_record(documents, output_bytes, protocol_bytes=None, *, parameters=None, artifact_path=None):
    root = Path(__file__).resolve().parent
    methods = {d.extraction_method for d in documents}
    tools = {}
    if "pdftotext_layout" in methods:
        tools["pdftotext"] = _command(["pdftotext", "-v"])
    record = {"version": VERSION, "status": "completed", "mode": "offline_candidate_only",
              "git": _git_state(root),
              "runtime": {"python": platform.python_version(), "implementation": platform.python_implementation(),
                          "system": platform.system(), "release": platform.release(), "machine": platform.machine(),
                          "python_build": platform.python_build(),
                          "loaded_third_party_distributions": _third_party_versions(), "tools": tools},
              "parameters": parameters or {},
              "documents": [{"doc_id": d.doc_id, "version": d.version,
                             "source_sha256": d.source_sha256, "text_sha256": d.sha256,
                             "extraction_method": d.extraction_method, "geometry_method": d.geometry_method,
                             "geometry_error": d.geometry_error} for d in documents],
              "loaded_component_sha256": _loaded_components(root),
              "protocol_sha256": digest(protocol_bytes) if protocol_bytes is not None else None,
              "output_sha256": digest(output_bytes),
              "output_artifact": {"path": artifact_path, "bytes": len(output_bytes)}}
    record["run_id"] = digest(json.dumps(record, sort_keys=True, separators=(",", ":")).encode())
    return record


def verify_output(record, output_bytes):
    if not isinstance(record, dict) or record.get("version") not in (VERSION, "intelligence-run/1"):
        return False
    body = {k: v for k, v in record.items() if k != "run_id"}
    identity = digest(json.dumps(body, sort_keys=True, separators=(",", ":")).encode())
    artifact = record.get("output_artifact", {})
    return (record.get("run_id") == identity and record.get("output_sha256") == digest(output_bytes)
            and (record["version"] == "intelligence-run/1" or artifact.get("bytes") == len(output_bytes)))
