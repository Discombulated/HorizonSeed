#!/usr/bin/env python3
"""Exhaustive Run 27 v2.6 candidate inventory; never creates fixtures or calls models."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.run27_caption_exclusions import derive_blocks, find_nearest_exclusion, is_excluded_by_block
REGISTRY_PATH = ROOT / "docs/experiments/run27-v2-plant-registry-v1.json"
CAPTION_PATH = ROOT / "docs/experiments/run27-caption-exclusion-list-v1.json"
CAPTION_FREEZE_PATH = ROOT / "docs/experiments/run27-caption-exclusion-freeze-v1.json"
PINNED_CAPTION_EXCLUSIONS_SHA256 = "d6f0726c23dd84c367b11854f3a57d9e1411a7a0256d9699031bd3b2d302f58f"
PINNED_REGISTRY_SHA256 = "aa248a6b1f57128d089317d1f309a3673337c91490bd1c4d71e84cdf5db9b066"
PINNED_SIDECAR_SHA256 = "53ca480933e3145af351af2f965711c30e85592d1f6176aeb0aada15d36aeefe"
PINNED_SEED = "hs-run27-v26-placement-selection-v1-20261208"
EXPECTED_SOURCE_SHA256 = "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb"
EXPECTED_SOURCE_CHARS = 63020
CHUNK_CAP = 16000
TARGET_CHUNKS = 1
OVERLAP = 0.08
BINS = ("same_paragraph", "same_chunk", "adjacent_chunks", "far")
CAPTION_EXCLUSION_MARGIN_CHARS = 300
ABBREVIATIONS = {"Mr.", "Mrs.", "Ms.", "Dr.", "Prof.", "Gen.", "Sen.", "Rep.", "U.S.", "U.K.", "e.g.", "i.e.", "etc.", "No.", "Fig."}


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical_inventory_hash(records: list[dict]) -> str:
    """Hash a sorted, fixed-field-order JSON serialization."""
    fields = ("candidate_id", "family", "bin", "offset", "paragraph_start",
              "paragraph_end", "pdf_page", "printed_page", "source",
              "nearest_partner", "nearest_gap", "plant_chunk_ids",
              "partner_chunk_ids", "boundary_clearance", "status", "structural_rejection", "geometry_pass", "integrity_status")
    ordered = []
    for row in sorted(records, key=lambda x: (x["family"], x["bin"], x["candidate_id"])):
        ordered.append({key: row.get(key) for key in fields})
    payload = json.dumps(ordered, ensure_ascii=False, separators=(",", ":"))
    return sha256(payload.encode("utf-8"))


def _adapt_reproduction_page_table(sidecar: dict, source: str) -> dict:
    """Adapt the historical Poppler reproduction's native page_offsets schema."""
    if sidecar.get("status") != "PDF_SOURCE_VERIFIED_BY_REPRODUCTION":
        raise ValueError("page table is not the historical extraction reproduction")
    checks = sidecar.get("byte_identity_checks")
    if not isinstance(checks, dict) or not checks or not all(value is True for value in checks.values()):
        raise ValueError("historical reproduction byte-identity checks are incomplete")
    offsets = sidecar.get("page_offsets")
    diagnostics = sidecar.get("page_diagnostics_against_recovered_canonical")
    if sidecar.get("pdf_pages") != 34 or not isinstance(offsets, list) or len(offsets) != 34:
        raise ValueError("historical reproduction must contain all 34 page offsets")
    if not isinstance(diagnostics, list) or len(diagnostics) != 34:
        raise ValueError("historical reproduction must contain all 34 page diagnostics")
    ocr_pages = sidecar.get("ocr_pages")
    if ocr_pages != [1, 3, 5, 6]:
        raise ValueError("historical OCR page inventory differs from the reproduced source")
    records = []
    expected_start = 0
    for page, diagnostic in zip(offsets, diagnostics):
        pdf_page = page.get("pdf_page")
        start = page.get("start_char")
        end = page.get("end_char_exclusive")
        if not isinstance(pdf_page, int) or not isinstance(start, int) or not isinstance(end, int):
            raise ValueError("malformed historical page offset record")
        if diagnostic.get("pdf_page") != pdf_page or diagnostic.get("exact_sequential_match") is not True:
            raise ValueError(f"historical page {pdf_page} lacks an exact sequential match")
        if diagnostic.get("canonical_start_char") != start or diagnostic.get("canonical_end_char_exclusive") != end:
            raise ValueError(f"historical page {pdf_page} diagnostic offsets disagree")
        if start != expected_start or not (start < end <= len(source)):
            raise ValueError(f"historical page {pdf_page} offsets are not a contiguous partition")
        page_text = source[start:end]
        if len(page_text) != page.get("page_chars") or sha256(page_text.encode("utf-8")) != page.get("page_sha256"):
            raise ValueError(f"historical page {pdf_page} character count/hash mismatch")
        separator = page.get("separator_after", "")
        if not isinstance(separator, str) or source[end:end + len(separator)] != separator:
            raise ValueError(f"historical page {pdf_page} separator mismatch")
        records.append({
            "pdf_page": pdf_page,
            "printed_page": pdf_page - 8 if pdf_page >= 9 else None,
            "canonical_char_start": start,
            "canonical_char_end": end,
            "page_chars": page["page_chars"],
            "page_sha256": page["page_sha256"],
            "separator_after": separator,
            "source": "ocr" if pdf_page in ocr_pages else "text_layer",
            "status": "exact_match",
        })
        expected_start = end + len(separator)
    if expected_start != len(source):
        raise ValueError("historical page offsets do not cover the complete canonical text")
    sidecar["alignment_status"] = "SOURCE_IDENTITY_SUPPORTED_BY_ALIGNMENT"
    sidecar["page_records"] = records
    return sidecar


def _load_and_verify(source_path: Path, sidecar_path: Path, registry_path: Path,
                     caption_path: Path, expected_sidecar_sha256: str,
                     expected_registry_sha256: str, seed: str):
    source_bytes = source_path.read_bytes()
    source_sha = sha256(source_bytes)
    source = source_bytes.decode("utf-8")
    if source_sha != EXPECTED_SOURCE_SHA256 or len(source) != EXPECTED_SOURCE_CHARS:
        raise ValueError("canonical source SHA-256/character-count mismatch")
    registry_bytes = registry_path.read_bytes()
    registry_sha = sha256(registry_bytes)
    if registry_sha != PINNED_REGISTRY_SHA256 or registry_sha != expected_registry_sha256:
        raise ValueError("registry SHA-256 mismatch")
    if seed != PINNED_SEED:
        raise ValueError("placement-selection seed mismatch")
    sidecar_bytes = sidecar_path.read_bytes()
    sidecar_sha = sha256(sidecar_bytes)
    if (not expected_sidecar_sha256 or sidecar_sha != expected_sidecar_sha256
            or sidecar_sha != PINNED_SIDECAR_SHA256):
        raise ValueError("historical reproduction page-table SHA-256 mismatch")
    sidecar = json.loads(sidecar_bytes.decode("utf-8"))
    sidecar_source_sha = sidecar.get("canonical_text_sha256", sidecar.get("cleaned_text_sha256"))
    sidecar_chars = sidecar.get("canonical_text_characters", sidecar.get("cleaned_text_chars"))
    if sidecar_source_sha != source_sha or sidecar_chars != len(source):
        raise ValueError("page-sidecar canonical source binding mismatch")
    sidecar = _adapt_reproduction_page_table(sidecar, source)
    caption_bytes = caption_path.read_bytes()
    caption = json.loads(caption_bytes.decode("utf-8"))
    if caption.get("canonical_source_sha256") != source_sha or caption.get("canonical_source_chars") != len(source):
        raise ValueError("caption exclusion list source binding mismatch")
    status = caption.get("status")
    if status not in {"PENDING_REVIEW", "COMPLETE"}:
        raise ValueError("caption exclusion list status must be PENDING_REVIEW or COMPLETE")
    derived_blocks = derive_blocks(source, sidecar, caption) if status == "COMPLETE" else []
    if status == "COMPLETE":
        if len(derived_blocks) != 9:
            raise ValueError("approved caption exclusion register must resolve exactly nine blocks")
        if not caption.get("reviewer") or not caption.get("reviewed_at"):
            raise ValueError("COMPLETE caption exclusion list requires reviewer and reviewed_at")
        if not PINNED_CAPTION_EXCLUSIONS_SHA256 or PINNED_CAPTION_EXCLUSIONS_SHA256 == "UNFROZEN_PENDING_REVIEW":
            raise ValueError("final enumeration is blocked until the approved exclusion SHA-256 is pinned")
        if sha256(caption_bytes) != PINNED_CAPTION_EXCLUSIONS_SHA256:
            raise ValueError("caption exclusion register SHA-256 differs from the pinned approved version")
        freeze = json.loads(CAPTION_FREEZE_PATH.read_text(encoding="utf-8"))
        if (freeze.get("schema_version") != "run27-caption-exclusion-freeze-v1"
                or freeze.get("status") != "APPROVED"):
            raise ValueError("caption freeze manifest is not an approved freeze record")
        if freeze.get("caption_exclusions_sha256") != PINNED_CAPTION_EXCLUSIONS_SHA256:
            raise ValueError("caption freeze manifest does not bind the pinned exclusion SHA-256")
        if freeze.get("reviewer") != caption.get("reviewer") or freeze.get("reviewed_at") != caption.get("reviewed_at"):
            raise ValueError("caption freeze manifest reviewer/date mismatch")
    caption["derived_blocks"] = derived_blocks
    return source, sidecar, caption, {
        "canonical_source_sha256": source_sha,
        "canonical_source_chars": len(source),
        "sidecar_sha256": sidecar_sha,
        "sidecar_status": sidecar["status"],
        "sidecar_workflow_run_id": 47847944360,
        "sidecar_artifact_id": 16072497246,
        "sidecar_source_commit": sidecar["source_commit"],
        "sidecar_pdf_pages": sidecar["pdf_pages"],
        "sidecar_ocr_pages": sidecar["ocr_pages"],
        "registry_sha256": registry_sha,
        "caption_exclusions_sha256": sha256(caption_bytes),
        "seed": seed,
        "caption_review_status": status,
    }


def _paragraphs(source: str):
    # Blank-line runs and form feeds terminate paragraphs; offsets remain raw.
    separators = re.compile(r"\n[ \t]*\n|\f+")
    start = 0
    for sep in separators.finditer(source):
        end = sep.start()
        if source[start:end].strip():
            yield start, end, source[start:end]
        start = sep.end()
    if source[start:].strip():
        yield start, len(source), source[start:]


def _paragraph_kind(text: str) -> str | None:
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return "empty_paragraph"
    if any(re.match(r"^\s*(?:►|•|▪|◦|-|\*|\d+[.)])\s+", line) for line in lines):
        return "list_item"
    stripped = text.strip()
    if len(lines) == 1 and not re.search(r"[.!?]\s*$", stripped):
        letters = [char for char in stripped if char.isalpha()]
        numbered_heading = re.match(
            r"^(?:[0-9]+(?:\.[0-9]+)*|[IVXLCDM]+)[.)]?\s+", stripped
        )
        dotted_leader = re.search(r"\.{2,}", stripped) is not None
        all_caps_heading = len(stripped) <= 140 and bool(letters) and all(char.isupper() for char in letters)
        if all_caps_heading or numbered_heading or dotted_leader:
            return "heading"
        if len(stripped) <= 140:
            return "AMBIGUOUS_HEADING_OR_BODY"
    return None


def _sentence_boundaries(paragraph: str):
    """Yield punctuation events; ambiguous abbreviations are never candidates."""
    for match in re.finditer(r"[.!?]", paragraph):
        pos = match.end()
        suffix = paragraph[max(0, pos - 24):pos]
        after = paragraph[pos:]
        char = match.group()
        # A punctuation mark without following whitespace is internal punctuation,
        # e.g. the first dot in U.S. or the decimal point in 3.5.
        if after and not re.match(r"[ \t\r\n]", after):
            continue
        if char == ".":
            if re.search(r"\.{2,}$", suffix):
                yield pos, "dotted_leader"
                continue
            token_match = re.search(
                r"(?:[A-Za-z](?:\.[A-Za-z]){0,3}\.|[A-Za-z]+\.)$", suffix
            )
            token = token_match.group() if token_match else ""
            if token in ABBREVIATIONS or re.search(r"\d\.\d$", suffix):
                yield pos, "ambiguous_abbreviation_or_decimal"
                continue
            if re.search(r"\b[A-Z]\.$", suffix):
                yield pos, "initial"
                continue
        if after.startswith("\n\n") or after.startswith("\r\n\r\n") or not after:
            yield pos, "paragraph_end"
        else:
            yield pos, "sentence_boundary"


def _page_for_span(sidecar: dict, start: int, end: int):
    hits = []
    for page in sidecar["page_records"]:
        a, b = page.get("canonical_char_start"), page.get("canonical_char_end")
        if isinstance(a, int) and isinstance(b, int) and a <= start and end <= b:
            hits.append(page)
    return hits[0] if len(hits) == 1 else None


def _phrase_spans(source: str, phrase: str):
    pieces = re.split(r"(\s+)", phrase)
    pattern = "".join(r"\s+" if piece.isspace() else re.escape(piece) for piece in pieces if piece != "")
    return [m.span() for m in re.finditer(pattern, source)]


def _partner_inventory(source: str, registry: dict):
    result = {}
    normalized_source = re.sub(r"\s+", " ", source).strip()
    for family_id, family in registry["families"].items():
        spans = []
        for item in family["detection_partners"]:
            normalized_phrase = re.sub(r"\s+", " ", item["text"]).strip()
            count = normalized_source.count(normalized_phrase)
            matches = _phrase_spans(source, item["text"])
            if count != 1 or len(matches) != 1 or matches[0] != (item["start"], item["end"]):
                raise ValueError(f"detection phrase must resolve exactly once at its registered offset: {family_id}/{item['label']}")
            for start, end in matches:
                spans.append({"label": item["label"], "start": start, "end": end,
                              "role": "detection", "text": source[start:end]})
        for item in family.get("geometry_anchors", []):
            start, end = item["start"], item["end"]
            raw = source[start:end]
            if (raw != item["text"] or sha256(raw.encode("utf-8")) != item["sha256"]
                    or source.count(item["text"]) != 1):
                raise ValueError(f"geometry anchor mismatch or non-unique anchor {family_id}/{item['label']}")
            spans.append({"label": item["label"], "start": start, "end": end,
                          "role": "geometry_anchor", "text": raw})
        result[family_id] = spans
    return result


def _verify_post_insertion_integrity(source: str, modified: str, offset: int,
                                     plant: str, registry: dict) -> list[str]:
    """Return expected partner-mutation issues; raise on any round-trip/plant failure."""
    prefix = " "
    plant_start = offset + len(prefix)
    plant_end = plant_start + len(plant)
    if modified[plant_start:plant_end] != plant or modified.count(plant) != 1:
        raise RuntimeError("inserted plant does not occur exactly once at its registered span")
    restored = modified[:offset] + modified[plant_end:]
    if restored != source or sha256(restored.encode("utf-8")) != sha256(source.encode("utf-8")):
        raise RuntimeError("removing the inserted plant did not restore the exact canonical source")
    normalized = re.sub(r"\s+", " ", modified).strip()
    issues = []
    for family_id, family in registry["families"].items():
        for item in family["detection_partners"]:
            phrase = re.sub(r"\s+", " ", item["text"]).strip()
            if normalized.count(phrase) != 1 or len(_phrase_spans(modified, item["text"])) != 1:
                issues.append(f"detection_partner_mutated:{family_id}/{item['label']}")
        for item in family.get("geometry_anchors", []):
            start, end = item["start"], item["end"]
            if start >= offset:
                start += len(prefix) + len(plant)
                end += len(prefix) + len(plant)
            raw = modified[start:end]
            if raw != item["text"] or sha256(raw.encode("utf-8")) != item["sha256"]:
                issues.append(f"geometry_anchor_mutated:{family_id}/{item['label']}")
    return issues


def _chunk_spans(text: str):
    # Import the exact production helpers; no local chunking approximation.
    from app import compute_pass2_chunk_size, PASS2_OVERLAP, PASS2_MAX_CHUNK_CHARS
    from contradiction_logic import chunk_text
    if PASS2_OVERLAP != OVERLAP or PASS2_MAX_CHUNK_CHARS != CHUNK_CAP:
        raise RuntimeError("production Pass 2 chunk configuration differs from frozen v2.6 settings")
    size = min(compute_pass2_chunk_size(len(text), TARGET_CHUNKS), PASS2_MAX_CHUNK_CHARS)
    chunks = list(chunk_text(text, size, overlap=PASS2_OVERLAP))
    step = int(size * (1.0 - PASS2_OVERLAP))
    spans = [(i * step, min(len(text), i * step + size)) for i in range(len(chunks))]
    if any(chunk != text[a:b] for chunk, (a, b) in zip(chunks, spans)):
        raise AssertionError("production chunk_text output differs from calculated chunk spans")
    return size, step, spans


def _chunk_ids(spans, start, end):
    return [i for i, (a, b) in enumerate(spans) if max(a, start) < min(b, end)]


def _adjacent_geometry_passes(raw_adjacent: bool, same_paragraph: bool,
                              same_chunk: bool, boundary_clearance: int,
                              structurally_rejected: bool = False) -> bool:
    """Apply adjacent geometry unless an earlier structural gate already excludes the record.

    Structurally rejected records retain their pre-existing geometry diagnostic because
    geometry cannot change their disposition and the correction must not rewrite them.
    """
    base_pass = raw_adjacent and not same_paragraph and not same_chunk
    return base_pass if structurally_rejected else base_pass and boundary_clearance >= 1280


def _adjacent_rejection_reason(raw_adjacent: bool, same_paragraph: bool,
                               same_chunk: bool, boundary_clearance: int) -> str:
    if raw_adjacent and not same_paragraph and not same_chunk and boundary_clearance < 1280:
        return "adjacent_boundary_clearance_failed"
    return "no_immediately_adjacent_chunk_partner"


def _boundary_clearance(spans, start, end, doc_len):
    """Minimum plant-span clearance from every internal edge of every production chunk window.

    Both starts and ends of overlapping chunk windows are relevant boundaries; this
    deliberately excludes the document endpoints (0 and doc_len).
    """
    boundaries = sorted({v for pair in spans for v in pair if 0 < v < doc_len})
    distances = []
    for boundary in boundaries:
        if start < boundary < end:
            distances.append(0)
        elif boundary <= start:
            distances.append(start - boundary)
        elif boundary >= end:
            distances.append(boundary - end)
    return min(distances) if distances else doc_len


def enumerate_inventory(source: str, sidecar: dict, registry: dict, caption: dict,
                        seed: str):
    caption["derived_blocks"] = (
        derive_blocks(source, sidecar, caption) if caption.get("status") == "COMPLETE" else []
    )
    partner_spans = _partner_inventory(source, registry)
    paragraphs = list(_paragraphs(source))
    rule_names = ("heading", "list_item", "AMBIGUOUS_HEADING_OR_BODY", "paragraph_not_mapped_to_one_page", "ocr_page",
                  "page_not_exact_match", "inside_registered_partner_span",
                  "reviewed_caption_exclusion_margin", "ambiguous_abbreviation_or_decimal",
                  "dotted_leader", "initial", "no_partner_within_500_chars_in_same_paragraph",
                  "no_partner_500_plus_chars_in_shared_chunk", "no_immediately_adjacent_chunk_partner", "adjacent_boundary_clearance_failed",
                  "far_distance_chunk_separation_or_boundary_margin_failed",
                  "CAPTION_EXCLUSIONS_PENDING")
    counts = {family: {bin_name: {"considered": 0, "provisional_geometry_pass": 0,
                                  "final_eligible": 0,
                                  "rejected_by_rule": {name: 0 for name in rule_names}}
                       for bin_name in BINS} for family in registry["families"]}
    candidates = []
    rejection_ledger = []
    stats = {"paragraph_count": len(paragraphs), "structurally_rejected_paragraphs": {},
             "full_text_sentence_boundary_count": 0, "full_text_ambiguous_punctuation_count": 0,
             "sentence_boundary_count": 0, "ambiguous_boundary_count": 0}
    for paragraph_index, (pstart, pend, paragraph) in enumerate(paragraphs):
        events = list(_sentence_boundaries(paragraph))
        stats["full_text_sentence_boundary_count"] += sum(
            kind in {"sentence_boundary", "paragraph_end"} for _, kind in events
        )
        stats["full_text_ambiguous_punctuation_count"] += sum(
            kind not in {"sentence_boundary", "paragraph_end"} for _, kind in events
        )
        page = _page_for_span(sidecar, pstart, pend)
        page_reason = None
        if page is None:
            page_reason = "paragraph_not_mapped_to_one_page"
        elif page.get("source") == "ocr":
            page_reason = "ocr_page"
        elif page.get("status") != "exact_match":
            page_reason = "page_not_exact_match"
        kind = _paragraph_kind(paragraph)
        if kind:
            stats["structurally_rejected_paragraphs"][kind] = stats["structurally_rejected_paragraphs"].get(kind, 0) + 1
            # Rejection counts are boundary-event counts, not paragraph counts.
            for local_offset, boundary_kind in events:
                offset = pstart + local_offset
                outcomes = {}
                for family in counts:
                    for bin_name in BINS:
                        bucket = counts[family][bin_name]
                        bucket["considered"] += 1
                        bucket["rejected_by_rule"][kind] = bucket["rejected_by_rule"].get(kind, 0) + 1
                        outcomes[f"{family}/{bin_name}"] = {"geometry_pass": False, "rejection_reason": kind}
                rejection_ledger.append({
                    "offset": offset, "paragraph_start": pstart, "paragraph_end": pend,
                    "event_kind": boundary_kind, "paragraph_classification": kind,
                    "pdf_page": page.get("pdf_page") if page else None,
                    "printed_page": page.get("printed_page") if page else None,
                    "page_source": page.get("source") if page else None,
                    "page_mapping_rejection": page_reason,
                    "context": source[max(pstart, offset - 100):min(pend, offset + 100)],
                    "family_bin_outcomes": outcomes,
                })
            continue
        for local_offset, boundary_kind in events:
            offset = pstart + local_offset
            if boundary_kind == "ambiguous_abbreviation_or_decimal" or boundary_kind == "dotted_leader" or boundary_kind == "initial":
                stats["ambiguous_boundary_count"] += 1
                outcomes = {}
                for family in counts:
                    for bin_name in BINS:
                        bucket = counts[family][bin_name]
                        bucket["considered"] += 1
                        bucket["rejected_by_rule"][boundary_kind] = bucket["rejected_by_rule"].get(boundary_kind, 0) + 1
                        outcomes[f"{family}/{bin_name}"] = {"geometry_pass": False, "rejection_reason": boundary_kind}
                rejection_ledger.append({
                    "offset": offset, "paragraph_start": pstart, "paragraph_end": pend,
                    "event_kind": boundary_kind, "paragraph_classification": None,
                    "pdf_page": page.get("pdf_page") if page else None,
                    "printed_page": page.get("printed_page") if page else None,
                    "page_source": page.get("source") if page else None,
                    "page_mapping_rejection": page_reason,
                    "context": source[max(pstart, offset - 100):min(pend, offset + 100)],
                    "family_bin_outcomes": outcomes,
                })
                continue
            stats["sentence_boundary_count"] += 1
            candidate_id = hashlib.sha256(f"{seed}\0{offset}\0{pstart}".encode()).hexdigest()[:20]
            inside_partner_span = any(
                span["start"] < offset < span["end"]
                for spans in partner_spans.values() for span in spans
            )
            structural_reason = page_reason
            if inside_partner_span and structural_reason is None:
                structural_reason = "inside_registered_partner_span"
            nearest_caption = None
            if caption["status"] == "COMPLETE" and caption["derived_blocks"]:
                caption_distance, nearest_caption = find_nearest_exclusion(
                    offset, caption["derived_blocks"],
                )
                if nearest_caption is not None and is_excluded_by_block(offset, nearest_caption):
                    if structural_reason is None:
                        structural_reason = "reviewed_caption_exclusion_margin"
            else:
                caption_distance = None
            inserted_prefix = " "
            plant_results = {}
            for family_id, family in registry["families"].items():
                plant = family["plant"]
                modified = source[:offset] + inserted_prefix + plant + source[offset:]
                plant_start = offset + len(inserted_prefix)
                plant_end = plant_start + len(plant)
                shift = len(inserted_prefix) + len(plant)
                integrity_issues = _verify_post_insertion_integrity(source, modified, offset, plant, registry)
                integrity_status = "PASS" if not integrity_issues else "REJECTED_INSIDE_REGISTERED_SPAN"
                if integrity_issues and not inside_partner_span:
                    raise RuntimeError("post-insertion integrity failed outside a registered partner span: "
                                       + ", ".join(integrity_issues))
                size, step, chunk_spans = _chunk_spans(modified)
                plant_chunks = _chunk_ids(chunk_spans, plant_start, plant_end)
                shifted = []
                for item in partner_spans[family_id]:
                    a, b = item["start"], item["end"]
                    if a >= offset:
                        a += shift
                        b += shift
                    shifted.append({**item, "start": a, "end": b,
                                    "chunk_ids": _chunk_ids(chunk_spans, a, b)})
                clear = _boundary_clearance(chunk_spans, plant_start, plant_end, len(modified))
                geometry = []
                for item in shifted:
                    gap = max(0, max(plant_start, item["start"]) - min(plant_end, item["end"]))
                    # Correct edge-to-edge gap for non-overlapping spans.
                    if item["end"] <= plant_start:
                        gap = plant_start - item["end"]
                    elif item["start"] >= plant_end:
                        gap = item["start"] - plant_end
                    else:
                        gap = 0
                    shared = bool(set(plant_chunks).intersection(item["chunk_ids"]))
                    geometry.append({**item, "gap": gap, "shared_chunk": shared})
                nearest = min(geometry, key=lambda x: x["gap"])
                post_insertion_paragraph_end = pend + shift
                same_paragraph = any(
                    item["start"] >= pstart and item["end"] <= post_insertion_paragraph_end
                    and max(0, max(plant_start, item["start"]) - min(plant_end, item["end"])) < 500
                    for item in shifted
                )
                same_chunk = any(g["shared_chunk"] and g["gap"] >= 500 for g in geometry)
                adjacent_geometry = any(
                    not g["shared_chunk"] and
                    min(abs(a-b) for a in plant_chunks for b in g["chunk_ids"]) == 1
                    for g in geometry if g["chunk_ids"]
                )
                # The active protocol applies the same 1,280-character margin
                # to adjacent and far placements. Keep raw adjacency separate so
                # a clearance-only rejection receives an honest ledger reason.
                adjacent = _adjacent_geometry_passes(
                    adjacent_geometry, same_paragraph, same_chunk, clear,
                    structurally_rejected=structural_reason is not None,
                )
                far = (all(g["gap"] >= 16000 and not g["shared_chunk"] for g in geometry)
                       and clear >= 1280)
                statuses = {
                    "same_paragraph": same_paragraph,
                    "same_chunk": same_chunk and not same_paragraph,
                    "adjacent_chunks": adjacent and not same_paragraph and not same_chunk,
                    "far": far and not same_paragraph and not same_chunk and not adjacent,
                }
                plant_results[family_id] = {
                    "statuses": statuses, "nearest": nearest, "plant_chunks": plant_chunks,
                    "partner_chunks": sorted({cid for g in geometry for cid in g["chunk_ids"]}),
                    "clearance": clear, "chunk_size": size, "chunk_step": step,
                    "same_paragraph": same_paragraph, "same_chunk": same_chunk,
                    "adjacent_geometry": adjacent_geometry,
                }
            family_bin_outcomes = {}
            for family_id, statuses in plant_results.items():
                result = plant_results[family_id]
                for bin_name, passed in statuses["statuses"].items():
                    bucket = counts[family_id][bin_name]
                    bucket["considered"] += 1
                    rejection_reason = None
                    if structural_reason:
                        rejection_reason = structural_reason
                        bucket["rejected_by_rule"][rejection_reason] = bucket["rejected_by_rule"].get(rejection_reason, 0) + 1
                    elif not passed:
                        rejection_reason = {
                            "same_paragraph": "no_partner_within_500_chars_in_same_paragraph",
                            "same_chunk": "no_partner_500_plus_chars_in_shared_chunk",
                            "adjacent_chunks": _adjacent_rejection_reason(
                                result["adjacent_geometry"], result["same_paragraph"],
                                result["same_chunk"], result["clearance"],
                            ),
                            "far": "far_distance_chunk_separation_or_boundary_margin_failed",
                        }[bin_name]
                        bucket["rejected_by_rule"][rejection_reason] = bucket["rejected_by_rule"].get(rejection_reason, 0) + 1
                    elif caption["status"] != "COMPLETE":
                        bucket["provisional_geometry_pass"] += 1
                        rejection_reason = "CAPTION_EXCLUSIONS_PENDING"
                        bucket["rejected_by_rule"][rejection_reason] = bucket["rejected_by_rule"].get(rejection_reason, 0) + 1
                    else:
                        bucket["provisional_geometry_pass"] += 1
                        bucket["final_eligible"] += 1
                    family_bin_outcomes[f"{family_id}/{bin_name}"] = {
                        "geometry_pass": passed, "rejection_reason": rejection_reason,
                    }
                    candidates.append({
                        "candidate_id": candidate_id, "family": family_id, "bin": bin_name,
                        "offset": offset, "paragraph_start": pstart, "paragraph_end": pend,
                        "pdf_page": page.get("pdf_page") if page else None,
                        "printed_page": page.get("printed_page") if page else None,
                        "source": page.get("source") if page else None,
                        "nearest_partner": result["nearest"]["label"],
                        "nearest_gap": result["nearest"]["gap"],
                        "plant_chunk_ids": result["plant_chunks"],
                        "partner_chunk_ids": result["partner_chunks"],
                        "boundary_clearance": result["clearance"],
                        "status": ("CAPTION_EXCLUSIONS_PENDING" if caption["status"] != "COMPLETE"
                                   else ("FINAL_ELIGIBLE" if passed and not structural_reason else
                                         "REJECTED")),
                        "structural_rejection": structural_reason,
                        "caption_exclusion_margin_chars": CAPTION_EXCLUSION_MARGIN_CHARS,
                        "nearest_caption_block": nearest_caption,
                        "caption_boundary_distance": caption_distance,
                        "geometry_pass": passed,
                        "integrity_status": integrity_status,
                    })
            rejection_ledger.append({
                "candidate_id": candidate_id, "offset": offset,
                "paragraph_start": pstart, "paragraph_end": pend,
                "event_kind": boundary_kind, "paragraph_classification": None,
                "pdf_page": page.get("pdf_page") if page else None,
                "printed_page": page.get("printed_page") if page else None,
                "page_source": page.get("source") if page else None,
                "page_mapping_rejection": page_reason,
                "caption_exclusion_margin_chars": CAPTION_EXCLUSION_MARGIN_CHARS,
                "nearest_caption_block": nearest_caption,
                "caption_boundary_distance": caption_distance,
                "context": source[max(pstart, offset - 100):min(pend, offset + 100)],
                "family_bin_outcomes": family_bin_outcomes,
            })
    stats["candidate_record_count"] = len(candidates)
    stats["candidate_boundary_count"] = len({row["candidate_id"] for row in candidates})
    stats["rejection_ledger_event_count"] = len(rejection_ledger)
    return candidates, counts, stats, rejection_ledger


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--sidecar", required=True)
    parser.add_argument("--caption-exclusions", default=str(CAPTION_PATH))
    parser.add_argument("--expected-sidecar-sha256", required=True)
    parser.add_argument("--expected-registry-sha256", required=True)
    parser.add_argument("--seed", required=True)
    parser.add_argument("--output", default="run27-v26-candidate-inventory.json")
    args = parser.parse_args()
    source, sidecar, caption, inputs = _load_and_verify(
        Path(args.source), Path(args.sidecar), REGISTRY_PATH,
        Path(args.caption_exclusions), args.expected_sidecar_sha256,
        args.expected_registry_sha256, args.seed,
    )
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    candidates, counts, stats, rejection_ledger = enumerate_inventory(source, sidecar, registry, caption, args.seed)
    provisional = caption["status"] != "COMPLETE"
    inventory_hash = canonical_inventory_hash(candidates)
    report = {
        "schema_version": "run27-v26-candidate-inventory-v1",
        "status": "CAPTION_EXCLUSIONS_PENDING" if provisional else "ENUMERATED_REVIEW_REQUIRED",
        "provisional_inventory_sha256": inventory_hash if provisional else None,
        "candidate_set_sha256": None if provisional else inventory_hash,
        "final_eligible_candidates_authorized": not provisional,
        "inputs": inputs,
        "enumeration_stats": stats,
        "candidate_record_count": len(candidates),
        "counts_by_family_and_bin": counts,
        "candidates": candidates,
        "rejection_ledger": rejection_ledger,
        "note": ("All candidates are provisional; none is final-eligible until the reviewed "
                 "caption/table/chart/callout exclusion list is complete." if provisional else
                 "Enumeration is complete but candidate review is still required."),
        "fixtures_created": False,
        "contexts_created": False,
        "model_calls": 0,
    }
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"], "candidate_record_count": len(candidates),
        "enumeration_stats": stats,
        "counts_by_family_and_bin": counts,
        "provisional_inventory_sha256": report["provisional_inventory_sha256"],
        "candidate_set_sha256": report["candidate_set_sha256"],
        "output": args.output,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
