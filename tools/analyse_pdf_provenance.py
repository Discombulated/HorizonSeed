#!/usr/bin/env python3
"""Run the offline bridge on page-preserving PDF text in a new directory."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from horizonseed_engine.evidence_bridge import run_bridge
from pdf_text_extraction import extract_pdf_text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--document-id", required=True)
    parser.add_argument("--document-version")
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    # Existing directories may contain approved evidence. Never overwrite it.
    args.output_dir.mkdir(parents=True, exist_ok=False)
    extracted = extract_pdf_text(args.pdf, args.output_dir / "legacy-text.txt",
                                 document_id=args.document_id,
                                 document_version=args.document_version)
    source = extracted["page_separated_text"]
    (args.output_dir / "source-text.txt").write_text(source, encoding="utf-8", newline="")
    manifest = extracted["source_manifest"]
    (args.output_dir / "source-manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8")
    result = run_bridge(args.document_id, source, source_manifest=manifest,
                        document_version=args.document_version)
    (args.output_dir / "bridge-result.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"output_dir": str(args.output_dir),
                      "source_complete": result["source_provenance"]["complete"],
                      "fidelity_gate_pass": result["fidelity_gate"]["gate_pass"]}))


if __name__ == "__main__":
    main()
