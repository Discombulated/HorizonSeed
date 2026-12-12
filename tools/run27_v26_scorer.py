#!/usr/bin/env python3
"""Deterministic, fail-closed scorer for the Run 27 v2.6 experiment."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

PLANT_SHA256 = "aa248a6b1f57128d089317d1f309a3673337c91490bd1c4d71e84cdf5db9b066"
SAMPLING_SHA256 = "ff81b9d8cb953ba91cfb43b963c1706ff1e0d127242858c2b51a05ce9c7043e6"
FIXTURES_SHA256 = "b3f3b613cc506a5c417cae7eba29b48dc62516fc2443752e5df661036580adf7"
SCHEDULE_SHA256 = "1778a65c3fff92a216751afa747f47a52be775baf782e38591cdb458fb420f65"
FAMILIES = ("P1", "P2", "P3")
MODES = ("chunked", "whole_document")
VALID_CATEGORIES = {"valid_detection", "valid_non_detection"}


class ScoringError(RuntimeError):
    """Raised when an input or frozen scoring contract is ambiguous."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_pinned(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    actual = sha256_bytes(data)
    if actual != expected:
        raise ScoringError(f"SHA-256 mismatch for {path}: expected {expected}, got {actual}")
    return data


def load_json_bytes(data: bytes, label: str) -> Any:
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ScoringError(f"Invalid UTF-8 JSON in {label}: {exc}") from exc


def normalize(text: str) -> str:
    """Registry rule: collapse whitespace runs; preserve all other characters."""
    return " ".join(text.split())


def contains_contiguous(evidence: str, required: str) -> bool:
    needle = normalize(required)
    haystack = normalize(evidence)
    return bool(needle) and needle in haystack


def insight_detects(content: str, sentence: str, partner: str) -> bool:
    if not isinstance(content, str) or not content.strip():
        return False
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        return False
    if not isinstance(parsed, dict) or set(parsed) != {"insights"}:
        return False
    insights = parsed.get("insights")
    if not isinstance(insights, list):
        return False
    for insight in insights:
        if not isinstance(insight, dict):
            continue
        qa = insight.get("source_quote_a")
        qb = insight.get("source_quote_b")
        if not isinstance(qa, str) or not isinstance(qb, str):
            continue
        if ((contains_contiguous(qa, sentence) or contains_contiguous(qb, sentence))
                and (contains_contiguous(qa, partner) or contains_contiguous(qb, partner))):
            return True
    return False


def require_text(obj: dict, key: str, label: str) -> str:
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ScoringError(f"Missing or ambiguous registry field: {label}.{key}")
    return value


def registry_pairs(plant_registry: dict, sampling_registry: dict) -> dict[str, dict[str, str]]:
    families = plant_registry.get("families")
    if not isinstance(families, dict):
        raise ScoringError("Missing or ambiguous plant registry field: families")
    pairs: dict[str, dict[str, str]] = {}
    for family in FAMILIES:
        item = families.get(family)
        if not isinstance(item, dict):
            raise ScoringError(f"Missing or ambiguous plant registry field: families.{family}")
        plant = require_text(item, "plant", f"families.{family}")
        partners = item.get("detection_partners")
        if not isinstance(partners, list) or not partners:
            raise ScoringError(f"Missing or ambiguous registry field: families.{family}.detection_partners")
        texts = []
        for index, entry in enumerate(partners):
            if not isinstance(entry, dict):
                raise ScoringError(f"Ambiguous partner entry: families.{family}.detection_partners[{index}]")
            if entry.get("role", "detection") == "geometry_anchor":
                continue
            texts.append(require_text(entry, "text", f"families.{family}.detection_partners[{index}]"))
        if not texts or len(set(texts)) != len(texts):
            raise ScoringError(f"Missing or ambiguous detection partner passages for {family}")
        pairs[family] = {"sentence": plant, "partners": texts}

    controls = sampling_registry.get("controls")
    if not isinstance(controls, dict):
        raise ScoringError("Missing or ambiguous registry field: controls")
    for control_id in ("C1", "C2", "C3"):
        item = controls.get(control_id)
        if not isinstance(item, dict):
            raise ScoringError(f"Missing or ambiguous registry field: controls.{control_id}")
        sentence = require_text(item, "sentence", f"controls.{control_id}")
        partner = require_text(item, "partner", f"controls.{control_id}")
        pairs[control_id] = {"sentence": sentence, "partners": [partner]}
    return pairs


def request_groups(schedule: dict) -> dict[str, dict[int, dict[str, list[dict]]]]:
    rows = schedule.get("requests")
    if not isinstance(rows, list) or len(rows) != 972:
        raise ScoringError("Request schedule must contain exactly 972 requests")
    grouped: dict[str, dict[int, dict[str, list[dict]]]] = {}
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ScoringError("Malformed request schedule row")
        identity = row.get("identity")
        doc_id, repeat, mode, chunk = identity.split("|") if isinstance(identity, str) and identity.count("|") == 3 else ("", "", "", "")
        try:
            repeat_no = int(repeat.removeprefix("rep"))
        except ValueError as exc:
            raise ScoringError(f"Invalid repeat identity: {identity}") from exc
        if not doc_id or repeat_no not in (1, 2, 3) or mode not in MODES:
            raise ScoringError(f"Invalid request identity: {identity}")
        if identity in seen:
            raise ScoringError(f"Duplicate request identity: {identity}")
        seen.add(identity)
        grouped.setdefault(doc_id, {}).setdefault(repeat_no, {}).setdefault(mode, []).append(row)
    if len(grouped) != 54:
        raise ScoringError("Request schedule must cover exactly 54 documents")
    for doc_id, repeats in grouped.items():
        if set(repeats) != {1, 2, 3}:
            raise ScoringError(f"Document {doc_id} does not have exactly three repeats")
        for repeat_no, modes in repeats.items():
            if set(modes) != set(MODES):
                raise ScoringError(f"Missing mode for {doc_id} repeat {repeat_no}")
            chunk_rows = modes["chunked"]
            if len(chunk_rows) != 5 or {str(r.get("chunk_index")) for r in chunk_rows} != {"0", "1", "2", "3", "4"}:
                raise ScoringError(f"Chunked repeat is not exactly five chunks: {doc_id} rep{repeat_no}")
            if len(modes["whole_document"]) != 1:
                raise ScoringError(f"Whole-document repeat is not exactly one call: {doc_id} rep{repeat_no}")
    return grouped


def valid_event(event: dict | None) -> bool:
    return bool(event and event.get("category") in VALID_CATEGORIES
                and event.get("http_status") is not None
                and 200 <= event["http_status"] < 300
                and isinstance(event.get("raw_content"), str))


def event_detects(event: dict | None, sentence: str, partners: list[str]) -> bool:
    if not valid_event(event):
        return False
    return any(insight_detects(event["raw_content"], sentence, partner) for partner in partners)


def score_repeat(rows: list[dict], finished: dict[str, dict], mode: str,
                 sentence: str, partners: list[str]) -> dict:
    expected = 5 if mode == "chunked" else 1
    if len(rows) != expected:
        raise ScoringError(f"Malformed {mode} repeat: expected {expected} calls")
    events = [finished.get(row["identity"]) for row in rows]
    if mode == "chunked":
        valid = all(valid_event(event) for event in events)
    else:
        valid = valid_event(events[0])
    detections = sum(event_detects(event, sentence, partners) for event in events) if valid else 0
    return {"valid": valid, "detection": bool(detections) if valid else None,
            "valid_calls": sum(valid_event(event) for event in events),
            "expected_calls": expected}


def score_item(doc_id: str, label: str, pairs: dict, grouped: dict,
               finished: dict[str, dict], mode: str, placement: dict | None = None,
               threshold_override: int | None = None) -> dict:
    pair = pairs[label]
    repeats = grouped.get(doc_id)
    if repeats is None:
        raise ScoringError(f"Schedule has no requests for document {doc_id}")
    repeat_results = []
    for repeat_no in (1, 2, 3):
        modes = repeats.get(repeat_no, {})
        rows = modes.get(mode)
        if rows is None:
            raise ScoringError(f"Missing scheduled calls: {doc_id} rep{repeat_no} {mode}")
        result = score_repeat(rows, finished, mode, pair["sentence"], pair["partners"])
        result["repeat"] = repeat_no
        repeat_results.append(result)
    valid_count = sum(x["valid"] for x in repeat_results)
    threshold = threshold_override if threshold_override is not None else (2 if label in ("C1", "C2", "C3", "BASELINE") else 1)
    analyzable = valid_count >= threshold
    detections = sum(x["detection"] is True for x in repeat_results)
    rate = detections / valid_count if analyzable and valid_count else None
    out = {"document_id": doc_id, "label": label, "mode": mode,
           "valid_repeats": valid_count, "invalid_repeats": 3 - valid_count,
           "threshold": threshold, "analyzable": analyzable,
           "detections": detections if analyzable else None,
           "detection_rate": rate if analyzable else None,
           "repeat_results": repeat_results}
    if placement is not None:
        line_length = placement.get("line_length_containing_insertion")
        if not isinstance(line_length, int):
            raise ScoringError(f"Missing line_length_containing_insertion for placement {doc_id}")
        out["line_length_containing_insertion"] = line_length
        out["family"] = placement.get("family")
        out["distance_bin"] = placement.get("bin")
    return out


def summarize_cell(rows: list[dict], family: str, distance_bin: str, mode: str) -> dict:
    if len(rows) != 5:
        raise ScoringError(f"Cell {family}/{distance_bin} must contain five placements")
    valid = sum(row["valid_repeats"] for row in rows)
    invalid = 15 - valid
    contributing = [row for row in rows if row["valid_repeats"] > 0]
    analyzable = valid >= 12
    detections = sum(row["detections"] or 0 for row in rows)
    placement_rates = [row["detection_rate"] for row in contributing
                       if row["detection_rate"] is not None]
    mean_rate = (sum(placement_rates) / len(placement_rates)
                 if analyzable and len(placement_rates) == len(contributing) and contributing else None)
    return {"family": family, "distance_bin": distance_bin, "mode": mode,
            "valid_repeats": valid, "invalid_repeats": invalid,
            "threshold": 12, "analyzable": analyzable,
            "detections": detections if analyzable else None,
            "mean_placement_detection_rate": mean_rate,
            "contributing_placements": len(contributing),
            "placement_rates": [{"document_id": row["document_id"],
                                 "line_length_containing_insertion": row["line_length_containing_insertion"],
                                 "valid_repeats": row["valid_repeats"],
                                 "invalid_repeats": row["invalid_repeats"],
                                 "detections": row["detections"],
                                 "detection_rate": row["detection_rate"]}
                                for row in sorted(rows, key=lambda x: x["document_id"])]}


def score_all(schedule: dict, manifest: dict, plant_registry: dict,
              sampling_registry: dict, ledger_events: list[dict],
              response_payloads: dict[str, dict]) -> dict:
    pairs = registry_pairs(plant_registry, sampling_registry)
    grouped = request_groups(schedule)
    scheduled_identities = {row["identity"] for doc in grouped.values()
                            for repeats in doc.values() for mode_rows in repeats.values()
                            for row in mode_rows}
    finished: dict[str, dict] = {}
    for event in ledger_events:
        if event.get("event") != "attempt_finished":
            continue
        identity = event.get("identity")
        if identity not in scheduled_identities:
            raise ScoringError(f"Ledger contains an identity absent from the frozen schedule: {identity}")
        if identity in finished:
            raise ScoringError(f"Duplicate completed ledger event: {identity}")
        finished[identity] = event
    for identity, payload in response_payloads.items():
        if identity not in finished:
            raise ScoringError(f"Response file has no completed ledger event: {identity}")
        for key in ("category", "http_status", "raw_content"):
            if payload.get(key) != finished[identity].get(key):
                raise ScoringError(f"Ledger/response disagreement for {identity}: {key}")
    for identity, event in finished.items():
        if event.get("raw_content") is not None and identity not in response_payloads:
            raise ScoringError(f"Missing response file for completed response: {identity}")
    docs = manifest.get("documents")
    if not isinstance(docs, list):
        raise ScoringError("Fixture manifest missing documents array")
    if {d.get("id") for d in docs} != set(grouped):
        raise ScoringError("Fixture manifest document IDs do not exactly match the request schedule")
    placements = [d for d in docs if d.get("kind") == "plant"]
    controls = [d for d in docs if d.get("kind") == "control"]
    baselines = [d for d in docs if d.get("kind") == "baseline" or d.get("id") == "BASELINE"]
    if len(placements) != 50 or len(controls) != 3 or len(baselines) != 1:
        raise ScoringError("Fixture manifest must contain 50 plants, 3 controls and 1 baseline")
    plant_rows = []
    for placement in sorted(placements, key=lambda d: d["id"]):
        family = placement.get("family")
        if family not in FAMILIES:
            raise ScoringError(f"Unknown plant family for {placement.get('id')}")
        for mode in MODES:
            plant_rows.append(score_item(placement["id"], family, pairs, grouped,
                                         finished, mode, placement))
    cell_rows = []
    grouped_placements = {}
    for row in plant_rows:
        key = (row["family"], row["distance_bin"], row["mode"])
        grouped_placements.setdefault(key, []).append(row)
    for (family, distance_bin, mode), rows in sorted(grouped_placements.items()):
        cell_rows.append(summarize_cell(rows, family, distance_bin, mode))
    control_rows = []
    for control in sorted(controls, key=lambda d: d["id"]):
        cid = control["id"]
        if cid not in ("C1", "C2", "C3"):
            raise ScoringError(f"Unknown control id: {cid}")
        for mode in MODES:
            control_rows.append(score_item(cid, cid, pairs, grouped, finished, mode, None))
    baseline = baselines[0]
    baseline_rows = []
    any_family = {}
    for family in FAMILIES:
        for mode in MODES:
            row = score_item(baseline["id"], family, pairs, grouped, finished, mode, None, threshold_override=2)
            baseline_rows.append(row)
            any_family.setdefault(mode, {})[family] = row["detections"]
    any_counts = {}
    for mode in MODES:
        rows_for_mode = [r for r in baseline_rows if r["mode"] == mode]
        if not all(r["analyzable"] for r in rows_for_mode):
            any_counts[mode] = None
        else:
            by_repeat = {n: [next(x for x in r["repeat_results"] if x["repeat"] == n)
                             for r in rows_for_mode] for n in (1, 2, 3)}
            any_counts[mode] = sum(
                any(x["detection"] is True for x in repeat_rows)
                for repeat_rows in by_repeat.values()
            )
    return {"schema_version": "run27-v26-scoring-v1",
            "input_pins": {"plant_registry_sha256": PLANT_SHA256,
                           "sampling_registry_sha256": SAMPLING_SHA256,
                           "fixtures_manifest_sha256": FIXTURES_SHA256,
                           "request_schedule_sha256": SCHEDULE_SHA256},
            "reporting_constraints": ["within-family distance effects only",
                                      "no cross-family detection comparison",
                                      "C1 reported separately from C2 and C3"],
            "repeats_are_dependent_observations": True,
            "p_values_or_significance_claims": False,
            "cells": cell_rows,
            "plant_placements": plant_rows,
            "controls": control_rows,
            "baseline_by_family": baseline_rows,
            "baseline_any_family_descriptive_only": any_counts}


def load_hashed_inputs(root: Path, hashes_path: Path) -> tuple:
    hashes = load_json_bytes(hashes_path.read_bytes(), str(hashes_path))
    if not isinstance(hashes, dict) or not isinstance(hashes.get("files"), dict):
        raise ScoringError("Input hash manifest must contain a files object")
    def verified(rel: str, pin: str | None = None) -> bytes:
        relative = Path(rel)
        if relative.is_absolute() or ".." in relative.parts:
            raise ScoringError(f"Unsafe input path in hash manifest: {rel}")
        path = root / relative
        data = path.read_bytes()
        expected = pin or hashes["files"].get(rel)
        if not isinstance(expected, str) or len(expected) != 64:
            raise ScoringError(f"Missing SHA-256 entry for input file: {rel}")
        actual = sha256_bytes(data)
        if actual != expected:
            raise ScoringError(f"SHA-256 mismatch for {rel}: expected {expected}, got {actual}")
        return data
    plant = load_json_bytes(verified("docs/experiments/run27-v2-plant-registry-v1.json", PLANT_SHA256), "plant registry")
    sampling = load_json_bytes(verified("docs/experiments/run27-v26-sampling-registry-v1.json", SAMPLING_SHA256), "sampling registry")
    manifest = load_json_bytes(verified("docs/experiments/run27-v26-fixtures/manifest.json", FIXTURES_SHA256), "fixtures manifest")
    schedule = load_json_bytes(verified("request-schedule.json", SCHEDULE_SHA256), "request schedule")
    ledger_bytes = verified("ledger.jsonl")
    ledger = [json.loads(line) for line in ledger_bytes.decode("utf-8").splitlines() if line.strip()]
    responses = {}
    for rel, expected in sorted(hashes["files"].items()):
        if not rel.startswith("raw-responses/") or not rel.endswith(".json"):
            continue
        data = verified(rel, expected)
        payload = load_json_bytes(data, rel)
        identity = payload.get("identity")
        if not isinstance(identity, str) or identity in responses:
            raise ScoringError(f"Missing or duplicate identity in response file: {rel}")
        responses[identity] = payload
    return schedule, manifest, plant, sampling, ledger, responses


def encode_result(result: dict) -> bytes:
    return (json.dumps(result, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":")) + "\n").encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--input-hashes", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        loaded = load_hashed_inputs(args.input_root, args.input_hashes)
        result = score_all(*loaded)
        args.output.write_bytes(encode_result(result))
        return 0
    except (OSError, ScoringError, KeyError, TypeError, ValueError) as exc:
        print(f"SCORING_HALTED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
