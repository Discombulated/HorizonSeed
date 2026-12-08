#!/usr/bin/env python3
"""Run 27 v2.6 registry preflight.

The former replay-only feasibility calculation is retired. This entry point
validates the single-source plant/partner/control registry and then fails
closed: the exhaustive enumerator is not implemented yet, so no feasibility
artifact can be emitted from stale replay offsets.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

REGISTRY_PATH = (
    Path(__file__).resolve().parents[1]
    / "docs/experiments/run27-v2-plant-registry-v1.json"
)
with REGISTRY_PATH.open(encoding="utf-8") as handle:
    REGISTRY = json.load(handle)

SOURCE_SHA = REGISTRY["canonical_source"]["sha256"]
SOURCE_CHARS = REGISTRY["canonical_source"]["utf8_characters"]
PLANT = {key: value["plant"] for key, value in REGISTRY["families"].items()}
CONTROLS = {
    key: value["compatible_control"]
    for key, value in REGISTRY["families"].items()
}
REG = {
    key: {
        "name": value["name"],
        "d": [
            (item["start"], item["end"], item["text"])
            for item in value["detection_partners"]
        ],
        "a": [
            (item["start"], item["end"], item["sha256"], item["text"])
            for item in value["geometry_anchors"]
        ],
    }
    for key, value in REGISTRY["families"].items()
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def norm(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def validate_registry(source: str) -> list[dict]:
    """Validate exact registered spans and return phrase-coverage rows."""
    normalized_source = norm(source)
    rows = []
    for family_id, family in REG.items():
        for start, end, phrase_text in family["d"]:
            expected = norm(phrase_text)
            actual = norm(source[start:end])
            count = normalized_source.count(expected) if expected else 0
            if actual != expected or count != 1:
                raise ValueError(
                    f"{family_id} detection phrase {phrase_text!r}: "
                    f"span_match={actual == expected}, normalized_occurrences={count}; "
                    f"expected exactly one in source {SOURCE_SHA}"
                )
            rows.append({
                "family": family_id,
                "role": "detection",
                "phrase": phrase_text,
                "occurrences": count,
                "status": "RESOLVED",
                "span": [start, end],
            })
        for start, end, digest, anchor_text in family["a"]:
            raw = source[start:end]
            actual_digest = sha256(raw.encode("utf-8"))
            if raw != anchor_text or actual_digest != digest:
                raise ValueError(
                    f"{family_id} geometry anchor [{start},{end}) "
                    "does not match its frozen raw text/hash"
                )
            rows.append({
                "family": family_id,
                "role": "geometry_anchor",
                "phrase": anchor_text,
                "occurrences": 1,
                "status": "RESOLVED_BY_EXACT_SPAN_AND_HASH",
                "span": [start, end],
            })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--sidecar", required=True)
    parser.add_argument("--output", default="run27-v26-feasibility.json")
    args = parser.parse_args()

    raw = Path(args.source).read_bytes()
    source = raw.decode("utf-8")
    sidecar = json.loads(Path(args.sidecar).read_text(encoding="utf-8"))
    if sha256(raw) != SOURCE_SHA or len(source) != SOURCE_CHARS:
        raise SystemExit("canonical source hash/length mismatch")
    if (
        sidecar.get("cleaned_text_sha256") != SOURCE_SHA
        or sidecar.get("cleaned_text_chars") != SOURCE_CHARS
        or sidecar.get("status") != "PDF_SOURCE_VERIFIED_BY_REPRODUCTION"
    ):
        raise SystemExit("sidecar binding/status mismatch")

    coverage = validate_registry(source)
    print(json.dumps({
        "registry_schema": REGISTRY["schema_version"],
        "source_sha256": SOURCE_SHA,
        "phrase_coverage": coverage,
        "plant_lengths_chars": {
            family_id: len(sentence) for family_id, sentence in PLANT.items()
        },
        "controls": CONTROLS,
    }, ensure_ascii=False, indent=2))

    raise SystemExit(
        "BUILDER NOT CERTIFIED: exhaustive candidate enumeration is not implemented. "
        "The former replay offsets are retired and no feasibility artifact was written."
    )


if __name__ == "__main__":
    main()
