#!/usr/bin/env python3
"""Measure unique claim-to-text bindings for an exposed diagnostic document.

This does not measure extraction accuracy or independent policy reasoning.
PDF mode uses the optional, separately installed PyMuPDF reader with sorting.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import extract_claims_v2
from horizonseed_engine.source_provenance import bind_claims


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--document-id", required=True)
    parser.add_argument("--pdf-pymupdf", action="store_true")
    args = parser.parse_args()
    raw = args.source.read_bytes()
    backend, pages = "utf8_text", None
    if args.pdf_pymupdf:
        import pymupdf
        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            pages = len(doc)
            text = "\f".join(p.get_text(sort=True) for p in doc)
        backend = "pymupdf_sort_true/" + pymupdf.VersionBind
    else:
        text = raw.decode("utf-8")
    claims, diagnostics = extract_claims_v2(args.document_id, text)
    result = bind_claims(args.document_id, text, [c.to_dict() for c in claims],
                         extraction_method=backend)
    print(json.dumps({"purpose": "exposed_development_diagnostic_only",
                      "input_sha256": hashlib.sha256(raw).hexdigest(),
                      "text_sha256": result["text_sha256"], "backend": backend,
                      "pages": pages, "characters": len(text), "claims": len(claims),
                      "binding_status": dict(Counter(r["status"] for r in result["records"])),
                      "coverage_complete": diagnostics.get("extraction_coverage_complete")},
                     indent=2))


if __name__ == "__main__":
    main()
