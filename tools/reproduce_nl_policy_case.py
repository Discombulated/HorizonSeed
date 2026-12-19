#!/usr/bin/env python3
"""Reproduce the Netherlands policy-document case through recovered v236.

Downloads two official Ministry of Defence PDFs, ingests them with the
repository's Poppler-backed PDF ingestion, runs the existing integrated
pipeline without model calls, and writes a diagnostic JSON report.

A completed run is not automatically a successful intelligence result.
The report explicitly distinguishes source-anchor extraction, pipeline
claims, dependency edges, multi-hop candidates and acceptance status.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

from horizonseed_engine.ingestion import ingest_pdf
from horizonseed_engine.integrated_pipeline import run_integrated

SOURCES = [
    {
        "doc_id": "nl_defence_vision_2035_2020",
        "title": "Netherlands Defence Vision 2035 (2020)",
        "url": (
            "https://english.defensie.nl/binaries/defence/documenten/"
            "publications/2020/10/15/defence-vision-2035/"
            "Defence_Vision_2035.pdf"
        ),
        "anchors": [
            "mismatch between the growing demands on the defence organisation "
            "and the available resources",
            "not everything is possible and not everything can be done at "
            "the same time",
            "more than ten years from an initial purchase decision to actual "
            "delivery",
        ],
    },
    {
        "doc_id": "nl_defence_industry_strategy_2025",
        "title": "Defence Strategy for Industry and Innovation 2025-2029",
        "url": (
            "https://english.defensie.nl/site/binaries/site-content/"
            "collections/documents/2025/04/04/"
            "defence-strategy-for-industry-and-innovation-2025-2029/"
            "Defence%2BStrategy%2Bfor%2BIndustry%2Band%2BInnovation%2B"
            "%28D-SII%29%2B2025-2029%2BEN.pdf"
        ),
        "anchors": [
            "The production capacity of European industry is not scaling up "
            "fast enough to meet current demand",
            "scale-up production capacity of military equipment",
            "a healthy ecosystem for uncrewed systems in the Netherlands",
            "the NLDTIB will produce Dutch components for unmanned and "
            "autonomous systems",
        ],
    },
]

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).casefold()

def download(url: str, target: Path) -> None:
    request = urllib.request.Request(
        url, headers={"User-Agent": "HorizonSeed-Research-Reproduction/1.0"}
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        data = response.read(50 * 1024 * 1024 + 1)
    if len(data) > 50 * 1024 * 1024:
        raise RuntimeError(f"PDF exceeds 50 MiB safety cap: {url}")
    if not data.startswith(b"%PDF-"):
        raise RuntimeError(f"Downloaded source is not a PDF: {url}")
    target.write_bytes(data)

def main() -> int:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("nl-policy-run")
    out_dir.mkdir(parents=True, exist_ok=True)
    documents = []
    source_records = []

    for spec in SOURCES:
        pdf_path = out_dir / f"{spec['doc_id']}.pdf"
        download(spec["url"], pdf_path)
        doc = ingest_pdf(
            pdf_path,
            title=spec["title"],
            version="official-pdf-downloaded-at-run-time",
        )
        text_norm = normalise(doc.text)
        anchors = []
        for phrase in spec["anchors"]:
            phrase_norm = normalise(phrase)
            offset = text_norm.find(phrase_norm)
            # Locate against the original extracted text after whitespace
            # normalisation. Offsets are explicitly labelled approximate
            # if line-wrap normalisation changed their coordinate system.
            anchors.append({
                "phrase": phrase,
                "found_in_extracted_text": offset >= 0,
                "normalised_offset": offset if offset >= 0 else None,
                "locator_status": (
                    "NORMALISED_OFFSET_ONLY_NOT_SOURCE_OFFSET"
                    if offset >= 0 else "NOT_FOUND"
                ),
            })
        source_records.append({
            "doc_id": doc.doc_id,
            "title": spec["title"],
            "url": spec["url"],
            "pdf_bytes": pdf_path.stat().st_size,
            "pdf_sha256": sha256(pdf_path),
            "extracted_text_sha256": doc.sha256,
            "extracted_chars": doc.chars,
            "page_markers": doc.has_page_markers,
            "page_count_from_markers": (
                len(doc.page_starts) if doc.has_page_markers else None
            ),
            "extraction_quality": doc.provenance()["extraction_quality"],
            "anchor_checks": anchors,
        })
        documents.append(doc)

    result = run_integrated(documents)
    claims = result.get("claims", [])
    graph = result.get("graph", {})
    edges = graph.get("edges", [])
    dep_edges = [
        edge for edge in edges
        if str(edge.get("kind", "")).lower().endswith("depends_on")
        or edge.get("kind") == "DEPENDS_ON"
    ]
    discoveries = result.get("discoveries", [])
    multi_hop = [
        item for item in discoveries
        if item.get("kind") == "indirect_dependency"
    ]

    anchor_total = sum(len(s["anchor_checks"]) for s in source_records)
    anchor_found = sum(
        1 for s in source_records for a in s["anchor_checks"]
        if a["found_in_extracted_text"]
    )
    # Evidence recovery is tested separately from whether the offline
    # selector/validator retains those passages as claims.
    retained_anchor_claims = []
    for s in source_records:
        for anchor in s["anchor_checks"]:
            matches = [
                c for c in claims
                if normalise(anchor["phrase"]) in normalise(c.get("quote", ""))
            ]
            retained_anchor_claims.append({
                "doc_id": s["doc_id"],
                "phrase": anchor["phrase"],
                "retained_as_claim": bool(matches),
                "claim_ids": [c.get("claim_id") for c in matches],
            })

    all_anchors_in_text = anchor_found == anchor_total
    all_anchors_retained = all(x["retained_as_claim"] for x in retained_anchor_claims)
    reproduced = (
        all_anchors_in_text
        and all_anchors_retained
        and len(dep_edges) >= 2
        and len(multi_hop) >= 1
    )
    if reproduced:
        status = "PIPELINE_REPRODUCED_CANDIDATE_CHAIN_REQUIRES_ADJUDICATION"
    elif all_anchors_in_text:
        status = "SOURCE_TEXT_RECOVERED_BUT_ENGINE_DID_NOT_REPRODUCE_CASE"
    else:
        status = "SOURCE_EXTRACTION_INCOMPLETE"

    report = {
        "run_type": "offline_real_document_reproduction",
        "model_calls": 0,
        "network_access": "official source PDF downloads only",
        "pipeline": result.get("pipeline"),
        "case_status": status,
        "reproduction_gate": {
            "source_anchors_found": anchor_found,
            "source_anchors_total": anchor_total,
            "source_anchors_retained_as_claims": sum(
                1 for x in retained_anchor_claims if x["retained_as_claim"]
            ),
            "source_anchors_total_for_claim_gate": len(retained_anchor_claims),
            "dependency_edges": len(dep_edges),
            "indirect_dependency_candidates": len(multi_hop),
            "note": (
                "This gate is a diagnostic acceptance check, not an accuracy "
                "metric or independent analyst adjudication."
            ),
        },
        "sources": source_records,
        "retained_anchor_claim_checks": retained_anchor_claims,
        "counts": result.get("counts"),
        "dependency_edges": dep_edges,
        "multi_hop_candidates": multi_hop,
        "claims": claims,
        "limitations": result.get("limitations"),
        "engine_graph": graph,
        "kernel": result.get("kernel"),
        "numeric": result.get("numeric"),
        "temporal_links": result.get("temporal_links"),
        "hypotheses": result.get("hypotheses"),
        "adversarial": result.get("adversarial"),
        "rejected_validations": result.get("rejected_validations"),
    }
    report_path = out_dir / "reproduction-report.json"
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "case_status": status,
        "source_anchors_found": f"{anchor_found}/{anchor_total}",
        "anchors_retained_as_claims": (
            f"{report['reproduction_gate']['source_anchors_retained_as_claims']}/"
            f"{len(retained_anchor_claims)}"
        ),
        "claims": len(claims),
        "dependency_edges": len(dep_edges),
        "multi_hop_candidates": len(multi_hop),
        "report": str(report_path),
        "model_calls": 0,
    }, indent=2))
    # A completed diagnostic run is successful even when the engine
    # fails to reproduce the case: that failure is the result.
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
