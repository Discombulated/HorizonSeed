"""Bind an integrated output to its inputs and implementation fingerprints."""
from hashlib import sha256
from pathlib import Path
import json

VERSION = "intelligence-run/1"
COMPONENTS = ("integrated_pipeline.py", "table_discovery.py", "ingestion.py", "claims.py",
              "extraction.py", "validator.py", "hypothesis_generation.py",
              "adversarial_verification.py", "reasoning/graph.py", "reasoning/kernel.py",
              "reasoning/constraints.py", "reasoning/temporal.py")


def digest(data):
    return sha256(data).hexdigest()


def make_record(documents, output_bytes, protocol_bytes=None):
    root = Path(__file__).parent
    record = {"version": VERSION, "status": "completed", "mode": "offline_candidate_only",
              "documents": [{"doc_id": d.doc_id, "version": d.version,
                             "source_sha256": d.source_sha256, "text_sha256": d.sha256,
                             "extraction_method": d.extraction_method} for d in documents],
              "component_sha256": {p: digest((root / p).read_bytes()) for p in COMPONENTS},
              "protocol_sha256": digest(protocol_bytes) if protocol_bytes is not None else None,
              "output_sha256": digest(output_bytes)}
    record["run_id"] = digest(json.dumps(record, sort_keys=True, separators=(",", ":")).encode())
    return record


def verify_output(record, output_bytes):
    if not isinstance(record, dict) or record.get("version") != VERSION:
        return False
    body = {k: v for k, v in record.items() if k != "run_id"}
    identity = digest(json.dumps(body, sort_keys=True, separators=(",", ":")).encode())
    return record.get("run_id") == identity and record.get("output_sha256") == digest(output_bytes)
