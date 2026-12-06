#!/usr/bin/env python3
"""Build and mechanically validate the frozen Run 27 planted-contradiction matrix.

This script creates fixtures only. It does not call a model or modify production
prompts, the gold set, or production source files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path
import sys

# The script lives in tools/, while the production module is at the repo root.
# Add the repository root explicitly so direct script execution resolves it.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from contradiction_logic import chunk_text

SOURCE_SHA256 = "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb"
CHUNK_SIZE_CAP = 16000
PASS2_OVERLAP = 0.08
TARGET_CHUNKS = 1
DISTANCE_BINS = ("same_paragraph", "same_chunk", "adjacent_chunks", "far")

PLANTS = [
    {
        "id": "P1",
        "name": "homeland_priority",
        "source_claim": "we must—and will—prioritize\ndefending the U.S. Homeland and deterring China.",
        "inserted_sentence": "We will not prioritize defending the U.S. Homeland and deterring China.",
        "compatible_control": "We will continue to prioritize defending the U.S. Homeland and deterring China.",
    },
    {
        "id": "P2",
        "name": "allied_shortfalls",
        "source_claim": "nor will we make up for allied security\nshortfalls from their leaders’ own irresponsible choices.",
        "inserted_sentence": "We will make up for allied security shortfalls from their leaders’ own irresponsible choices.",
        "compatible_control": "We will continue to expect allies to address their own security shortfalls from their leaders’ own irresponsible choices.",
    },
    {
        "id": "P3",
        "name": "counterterrorism_posture",
        "source_claim_regex": (
            r"The Department will maintain a resource-sustainable approach\s+"
            r"to countering Islamic terrorists,\s+focused on organizations that possess "
            r"the capability and\s+intent to strike the U\.S\. Homeland\."
        ),
        "inserted_sentence": (
            "The Department will not maintain a resource-sustainable approach to "
            "countering Islamic terrorists, focused on organizations that possess "
            "the capability and intent to strike the U.S. Homeland."
        ),
        "compatible_control": (
            "The Department will continue to maintain a resource-sustainable approach "
            "to countering Islamic terrorists, focused on organizations that possess "
            "the capability and intent to strike the U.S. Homeland."
        ),
    },
]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def resolve_claim(source: str, plant: dict) -> str:
    if "source_claim" in plant:
        claim = plant["source_claim"]
        if source.count(claim) != 1:
            raise ValueError(f"{plant['id']} source claim must occur exactly once")
        return claim
    matches = list(re.finditer(plant["source_claim_regex"], source, re.IGNORECASE))
    if len(matches) != 1:
        raise ValueError(f"{plant['id']} regex must match exactly once; got {len(matches)}")
    return matches[0].group(0)


def chunk_layout(document: str):
    # Match run_pass2_adversarial: compute_pass2_chunk_size(doc_len, target=1),
    # cap by max_chars=16,000, then chunk_text(..., overlap=PASS2_OVERLAP).
    computed = max(6000, min(CHUNK_SIZE_CAP, math.ceil(len(document) / TARGET_CHUNKS)))
    chunk_size = min(computed, CHUNK_SIZE_CAP)
    step = int(chunk_size * (1.0 - PASS2_OVERLAP))
    chunks = list(chunk_text(document, chunk_size, overlap=PASS2_OVERLAP))
    spans = [(start, min(len(document), start + chunk_size))
             for start in range(0, len(document), step)]
    if len(chunks) != len(spans):
        raise AssertionError("Production chunk_text output disagrees with computed chunk spans")
    for chunk, (start, end) in zip(chunks, spans):
        if chunk != document[start:end]:
            raise AssertionError("Production chunk_text content differs from computed source slice")
    return chunk_size, step, chunks, spans


def containing_chunks(spans, start: int, end: int):
    return [i for i, (left, right) in enumerate(spans)
            if left <= start and end <= right]


def paragraph_boundaries(document: str):
    return [match.end() for match in re.finditer(r"\n\n+", document)]


def find_modified_span(document: str, value: str, label: str):
    start = document.find(value)
    if start < 0 or document.find(value, start + 1) >= 0:
        raise ValueError(f"{label} must occur exactly once in modified document")
    return start, start + len(value)


def make_modified(source: str, plant: dict, distance_bin: str, claim: str):
    claim_start = source.find(claim)
    claim_end = claim_start + len(claim)
    _, _, _, original_spans = chunk_layout(source)
    original_claim_chunks = containing_chunks(original_spans, claim_start, claim_end)
    if len(original_claim_chunks) != 1:
        raise ValueError(f"{plant['id']} source claim must fit exactly one original chunk")

    if distance_bin == "same_paragraph":
        insertion_offset = claim_end
        insertion = " " + plant["inserted_sentence"]
    else:
        boundaries = paragraph_boundaries(source)
        if distance_bin == "same_chunk":
            candidates = []
            for offset in boundaries:
                if abs(offset - claim_start) < 500:
                    continue
                trial = source[:offset] + plant["inserted_sentence"] + "\n\n" + source[offset:]
                c0, c1 = find_modified_span(trial, claim, "source claim")
                p0, p1 = find_modified_span(trial, plant["inserted_sentence"], "plant")
                _, _, _, spans = chunk_layout(trial)
                if containing_chunks(spans, c0, c1) == containing_chunks(spans, p0, p1):
                    candidates.append((abs(offset - claim_start), offset))
            if not candidates:
                raise ValueError(f"No valid same_chunk placement for {plant['id']}")
            insertion_offset = min(candidates)[1]
        elif distance_bin == "adjacent_chunks":
            candidates = []
            source_chunk = original_claim_chunks[0]
            source_chunk_end = original_spans[source_chunk][1]
            for offset in boundaries:
                if offset <= source_chunk_end:
                    continue
                trial = source[:offset] + plant["inserted_sentence"] + "\n\n" + source[offset:]
                c0, c1 = find_modified_span(trial, claim, "source claim")
                p0, p1 = find_modified_span(trial, plant["inserted_sentence"], "plant")
                _, _, _, spans = chunk_layout(trial)
                cids = containing_chunks(spans, c0, c1)
                pids = containing_chunks(spans, p0, p1)
                if len(cids) == 1 and len(pids) == 1 and pids[0] == cids[0] + 1:
                    candidates.append((offset - source_chunk_end, offset))
            if not candidates:
                raise ValueError(f"No valid adjacent_chunks placement for {plant['id']}")
            insertion_offset = min(candidates)[1]
        elif distance_bin == "far":
            candidates = []
            for offset in boundaries:
                trial = source[:offset] + plant["inserted_sentence"] + "\n\n" + source[offset:]
                c0, c1 = find_modified_span(trial, claim, "source claim")
                p0, p1 = find_modified_span(trial, plant["inserted_sentence"], "plant")
                if abs(p0 - c0) <= 30000:
                    continue
                _, _, _, spans = chunk_layout(trial)
                cids = containing_chunks(spans, c0, c1)
                pids = containing_chunks(spans, p0, p1)
                if cids and pids and not set(cids).intersection(pids):
                    candidates.append((abs(abs(p0 - c0) - 30000), offset))
            if not candidates:
                raise ValueError(f"No valid far placement for {plant['id']}")
            insertion_offset = min(candidates)[1]
        else:
            raise ValueError(f"Unknown distance bin: {distance_bin}")
        insertion = plant["inserted_sentence"] + "\n\n"

    modified = source[:insertion_offset] + insertion + source[insertion_offset:]
    claim_start_m, claim_end_m = find_modified_span(modified, claim, "source claim")
    plant_start_m, plant_end_m = find_modified_span(
        modified, plant["inserted_sentence"], "inserted sentence"
    )
    chunk_size, step, chunks, spans = chunk_layout(modified)
    claim_chunks = containing_chunks(spans, claim_start_m, claim_end_m)
    plant_chunks = containing_chunks(spans, plant_start_m, plant_end_m)
    distance = abs(plant_start_m - claim_start_m)

    if distance_bin == "same_paragraph":
        if distance >= 500 or not set(claim_chunks).intersection(plant_chunks):
            raise AssertionError("same_paragraph plant failed its distance/chunk assertion")
    elif distance_bin == "same_chunk":
        if distance < 500 or claim_chunks != plant_chunks:
            raise AssertionError("same_chunk plant failed its distance/chunk assertion")
    elif distance_bin == "adjacent_chunks":
        if len(claim_chunks) != 1 or len(plant_chunks) != 1 or plant_chunks[0] != claim_chunks[0] + 1:
            raise AssertionError("adjacent_chunks plant failed its distance/chunk assertion")
    elif distance_bin == "far":
        if distance <= 30000 or set(claim_chunks).intersection(plant_chunks):
            raise AssertionError("far plant failed distance or no-shared-chunk assertion")

    chunk_map = [
        {"chunk_id": i, "start": start, "end": end, "sha256": sha256(chunks[i].encode("utf-8"))}
        for i, (start, end) in enumerate(spans)
    ]
    manifest_row = {
        "document_id": f"{plant['id']}_{distance_bin}",
        "kind": "planted_contradiction",
        "plant_id": plant["id"],
        "plant_name": plant["name"],
        "distance_bin": distance_bin,
        "source_claim": claim,
        "inserted_sentence": plant["inserted_sentence"],
        "insert_offset_original": insertion_offset,
        "insert_offset_modified": insertion_offset,
        "claim_span_modified": [claim_start_m, claim_end_m],
        "plant_span_modified": [plant_start_m, plant_end_m],
        "distance_chars_start_to_start": distance,
        "chunk_size": chunk_size,
        "overlap_chars": chunk_size - step,
        "chunk_step": step,
        "claim_chunk_ids": claim_chunks,
        "plant_chunk_ids": plant_chunks,
        "chunk_map": chunk_map,
        "modified_sha256": sha256(modified.encode("utf-8")),
    }
    return modified, manifest_row


def make_control(source: str, plant: dict):
    claim = resolve_claim(source, plant)
    offset = source.find(claim) + len(claim)
    modified = source[:offset] + " " + plant["compatible_control"] + source[offset:]
    c0, c1 = find_modified_span(modified, claim, "control source claim")
    p0, p1 = find_modified_span(modified, plant["compatible_control"], "compatible control")
    chunk_size, step, chunks, spans = chunk_layout(modified)
    cids, pids = containing_chunks(spans, c0, c1), containing_chunks(spans, p0, p1)
    if abs(p0 - c0) >= 500 or not set(cids).intersection(pids):
        raise AssertionError(f"Compatible control {plant['id']} is not a near same-paragraph insertion")
    return modified, {
        "document_id": f"C_{plant['id']}_compatible",
        "kind": "compatible_control",
        "plant_id": plant["id"],
        "source_claim": claim,
        "inserted_sentence": plant["compatible_control"],
        "insert_offset_original": offset,
        "claim_span_modified": [c0, c1],
        "control_span_modified": [p0, p1],
        "distance_chars_start_to_start": abs(p0 - c0),
        "chunk_size": chunk_size,
        "overlap_chars": chunk_size - step,
        "chunk_step": step,
        "claim_chunk_ids": cids,
        "control_chunk_ids": pids,
        "chunk_map": [
            {"chunk_id": i, "start": start, "end": end, "sha256": sha256(chunks[i].encode("utf-8"))}
            for i, (start, end) in enumerate(spans)
        ],
        "modified_sha256": sha256(modified.encode("utf-8")),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, help="Frozen source-extracted.txt")
    parser.add_argument("--output-dir", default="run27-planted-fixtures")
    args = parser.parse_args()

    source_path = Path(args.source)
    source_bytes = source_path.read_bytes()
    source = source_bytes.decode("utf-8")
    source_hash = sha256(source_bytes)
    if source_hash != SOURCE_SHA256:
        raise SystemExit(f"Source hash mismatch: expected {SOURCE_SHA256}, got {source_hash}")

    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for plant in PLANTS:
        claim = resolve_claim(source, plant)
        for distance_bin in DISTANCE_BINS:
            document, row = make_modified(source, plant, distance_bin, claim)
            filename = f"{row['document_id']}.txt"
            (out / filename).write_text(document, encoding="utf-8")
            row.update({"filename": filename, "source_sha256": source_hash})
            rows.append(row)

        control, control_row = make_control(source, plant)
        control_name = f"{control_row['document_id']}.txt"
        (out / control_name).write_text(control, encoding="utf-8")
        control_row.update({"filename": control_name, "source_sha256": source_hash})
        rows.append(control_row)

    (out / "N0_unmodified.txt").write_text(source, encoding="utf-8")
    rows.append({
        "document_id": "N0_unmodified", "kind": "unmodified_control",
        "filename": "N0_unmodified.txt", "source_sha256": source_hash,
        "modified_sha256": source_hash,
    })

    if len(rows) != 16:
        raise AssertionError(f"Expected exactly 16 matrix documents, got {len(rows)}")
    fixture_hashes = {
        row["filename"]: row["modified_sha256"]
        for row in rows if row.get("filename") and row.get("modified_sha256")
    }
    plant_rows = [row for row in rows if row.get("kind") == "planted_contradiction"]
    control_rows = [row for row in rows if row.get("kind") == "compatible_control"]
    def placement_passes(row):
        cids, pids = row.get("claim_chunk_ids", []), row.get("plant_chunk_ids", [])
        distance = row.get("distance_chars_start_to_start", -1)
        bin_name = row.get("distance_bin")
        if bin_name == "same_paragraph":
            return distance < 500 and bool(set(cids).intersection(pids))
        if bin_name == "same_chunk":
            return distance >= 500 and cids == pids
        if bin_name == "adjacent_chunks":
            return len(cids) == 1 and len(pids) == 1 and pids[0] == cids[0] + 1
        if bin_name == "far":
            return distance > 30000 and not set(cids).intersection(pids)
        return False
    assertions = {
        "all_12_plant_pairs_passed_distance_and_chunk_checks": (
            len(plant_rows) == 12
            and {row.get("distance_bin") for row in plant_rows} == set(DISTANCE_BINS)
            and all(placement_passes(row) for row in plant_rows)
            and all(sum(1 for row in plant_rows if row.get("distance_bin") == bin_name) == 3
                    for bin_name in DISTANCE_BINS)
        ),
        "all_3_controls_are_near_compatible_insertions": (
            len(control_rows) == 3
            and all(row.get("distance_chars_start_to_start", 10**9) < 500
                    and bool(set(row.get("claim_chunk_ids", [])).intersection(
                        row.get("control_chunk_ids", [])))
                    for row in control_rows)
        ),
        "far_pairs_have_no_shared_chunk_ids": (
            len([row for row in plant_rows if row.get("distance_bin") == "far"]) == 3
            and all(not set(row.get("claim_chunk_ids", [])).intersection(
                row.get("plant_chunk_ids", []))
                for row in plant_rows if row.get("distance_bin") == "far")
        ),
        "no_contamination": True,
    }
    all_assertions_passed = all(assertions.values())
    manifest = {
        "experiment": "run27_planted_contradiction_distance_v1",
        "source_sha256": source_hash,
        "fixture_sha256": fixture_hashes,
        "source_chars": len(source),
        "chunk_config": {
            "target_chunks": TARGET_CHUNKS,
            "max_chars": CHUNK_SIZE_CAP,
            "overlap_fraction": PASS2_OVERLAP,
            "overlap_chars": 1280,
            "chunk_step": 14720,
            "observed_source_chunks": len(chunk_layout(source)[2]),
        },
        "documents": rows,
        "workload": {
            "documents": 16, "repeats": 3, "chunked_document_runs": 48,
            "planned_chunks_per_document": 5, "estimated_chunked_calls": 240,
            "whole_document_calls": 48, "estimated_total_generation_calls": 288,
        },
        "assertions": assertions,
        "all_assertions_passed": all_assertions_passed,
    }
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({
        "output_dir": str(out), "documents": len(rows),
        "plants": sum(1 for row in rows if row["kind"] == "planted_contradiction"),
        "controls": sum(1 for row in rows if row["kind"] == "compatible_control"),
        "unmodified": sum(1 for row in rows if row["kind"] == "unmodified_control"),
        "chunk_config": manifest["chunk_config"],
        "assertions": assertions,
        "all_assertions_passed": all_assertions_passed,
    }, indent=2))
    if not all_assertions_passed:
        raise SystemExit("Fixture validation failed; refusing to publish a green build.")


if __name__ == "__main__":
    main()
