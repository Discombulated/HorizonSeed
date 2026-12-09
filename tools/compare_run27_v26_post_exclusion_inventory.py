#!/usr/bin/env python3
"""Compare the one approved post-exclusion inventory with the pinned provisional baseline."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


BASELINE_PATH = Path("docs/experiments/fixtures/run27-v26-provisional-baseline.json")
EXPECTED_SOURCE_SHA256 = "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb"
EXPECTED_REGISTRY_SHA256 = "aa248a6b1f57128d089317d1f309a3673337c91490bd1c4d71e84cdf5db9b066"
EXPECTED_SIDECAR_SHA256 = "53ca480933e3145af351af2f965711c30e85592d1f6176aeb0aada15d36aeefe"
EXPECTED_ADJACENT_CLEARANCE_REMOVALS = {"P1": 22, "P2": 16, "P3": 26}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--final", required=True, type=Path)
    parser.add_argument("--json-out", required=True, type=Path)
    parser.add_argument("--markdown-out", required=True, type=Path)
    args = parser.parse_args()

    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    final = json.loads(args.final.read_text(encoding="utf-8"))
    if baseline.get("schema_version") != "run27-v26-provisional-baseline-v1":
        raise SystemExit("Pinned provisional baseline schema mismatch")
    if baseline.get("status") != "CAPTION_EXCLUSIONS_PENDING":
        raise SystemExit("Pinned baseline is not the pre-exclusion inventory")
    if final.get("status") != "ENUMERATED_REVIEW_REQUIRED":
        raise SystemExit("Final inventory status is not ENUMERATED_REVIEW_REQUIRED")
    inputs = final.get("inputs", {})
    for key, expected in (
        ("canonical_source_sha256", EXPECTED_SOURCE_SHA256),
        ("registry_sha256", EXPECTED_REGISTRY_SHA256),
        ("sidecar_sha256", EXPECTED_SIDECAR_SHA256),
    ):
        if baseline.get(key) != expected or inputs.get(key) != expected:
            raise SystemExit(f"Baseline/final input mismatch for {key}")

    if baseline["candidate_record_count"] != 3252:
        raise SystemExit("Pinned baseline candidate count is not 3,252")
    if final["candidate_record_count"] != baseline["candidate_record_count"]:
        raise SystemExit("Candidate record count changed; refusing silent candidate loss")
    if final["enumeration_stats"]["candidate_boundary_count"] != baseline["candidate_boundary_count"]:
        raise SystemExit("Unique boundary count changed; refusing silent boundary loss")

    rows_by_cell: dict[str, list[dict]] = {}
    for row in final["candidates"]:
        rows_by_cell.setdefault(f'{row["family"]}/{row["bin"]}', []).append(row)

    results = {}
    markdown = [
        "# Run 27 v2.6 post-exclusion inventory delta",
        "",
        f'Baseline: {baseline["candidate_record_count"]:,} records, '
        f'{baseline["candidate_boundary_count"]:,} unique boundaries.',
        f'Baseline provisional inventory SHA-256: `{baseline["provisional_inventory_sha256"]}`.',
        f'Final candidate-set SHA-256: `{final["candidate_set_sha256"]}`.',
        "",
        "| Cell | Considered Δ | Raw geometry-pass Δ | Eligible before | Eligible after | Caption-margin rejections | Δ eligible |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for family in ("P1", "P2", "P3"):
        for bin_name in ("same_paragraph", "same_chunk", "adjacent_chunks", "far"):
            cell_id = f"{family}/{bin_name}"
            before = baseline["cells"][cell_id]
            after = final["counts_by_family_and_bin"][family][bin_name]
            records = rows_by_cell.get(cell_id, [])
            raw_geometry = sum(bool(row["geometry_pass"]) for row in records)
            clearance_removed = (
                EXPECTED_ADJACENT_CLEARANCE_REMOVALS[family]
                if bin_name == "adjacent_chunks" else 0
            )
            if len(records) != baseline["candidate_boundary_count"] or after["considered"] != before["considered"]:
                raise SystemExit(f"{cell_id}: candidate-boundary or considered count changed")
            if raw_geometry != before["raw_geometry_pass"] - clearance_removed:
                raise SystemExit(
                    f"{cell_id}: raw geometry-pass count differs from the predeclared "
                    f"adjacent-clearance delta ({raw_geometry} vs "
                    f"{before['raw_geometry_pass'] - clearance_removed})"
                )
            recorded_clearance_rejections = after["rejected_by_rule"].get(
                "adjacent_boundary_clearance_failed", 0
            )
            if recorded_clearance_rejections != clearance_removed:
                raise SystemExit(
                    f"{cell_id}: adjacent-clearance rejection count mismatch "
                    f"({recorded_clearance_rejections} vs {clearance_removed})"
                )
            if after["rejected_by_rule"].get("CAPTION_EXCLUSIONS_PENDING", 0) != 0:
                raise SystemExit(f"{cell_id}: pending exclusion rejection remains in final inventory")
            caption_rejected = after["rejected_by_rule"].get("reviewed_caption_exclusion_margin", 0)
            pending_removed = before["rejected_by_rule"].get("CAPTION_EXCLUSIONS_PENDING", 0)
            caption_pass_removed = sum(
                bool(row["geometry_pass"]) and row["structural_rejection"] == "reviewed_caption_exclusion_margin"
                for row in records
            )
            caption_fail_reclassified = caption_rejected - caption_pass_removed
            if caption_rejected != sum(
                row["structural_rejection"] == "reviewed_caption_exclusion_margin" for row in records
            ):
                raise SystemExit(f"{cell_id}: caption-margin count does not reconcile to candidate rows")
            if caption_pass_removed != (
                before["provisional_geometry_pass"] - after["final_eligible"] - clearance_removed
            ):
                raise SystemExit(
                    f"{cell_id}: captioned geometry-pass count does not reconcile after "
                    f"the separately counted adjacent-clearance removals"
                )
            geometry_rule = {
                "same_paragraph": "no_partner_within_500_chars_in_same_paragraph",
                "same_chunk": "no_partner_500_plus_chars_in_shared_chunk",
                "adjacent_chunks": "no_immediately_adjacent_chunk_partner",
                "far": "far_distance_chunk_separation_or_boundary_margin_failed",
            }[bin_name]
            for rule in baseline["rule_order"]:
                delta = after["rejected_by_rule"].get(rule, 0) - before["rejected_by_rule"].get(rule, 0)
                if rule == "reviewed_caption_exclusion_margin":
                    if delta != caption_rejected:
                        raise SystemExit(f"{cell_id}: caption-margin rejection delta mismatch")
                elif rule == "CAPTION_EXCLUSIONS_PENDING":
                    if delta != -pending_removed:
                        raise SystemExit(f"{cell_id}: pending rejection delta mismatch")
                elif rule == geometry_rule:
                    if delta != -caption_fail_reclassified:
                        raise SystemExit(f"{cell_id}: geometry-failure reclassification mismatch")
                elif delta != 0:
                    raise SystemExit(f"{cell_id}: non-caption rejection rule changed: {rule} Δ{delta}")
            expected_after = before["provisional_geometry_pass"] - caption_pass_removed - clearance_removed
            if after["final_eligible"] != expected_after:
                raise SystemExit(
                    f"{cell_id}: final eligibility does not reconcile to caption and "
                    f"adjacent-clearance removals"
                )
            if after["provisional_geometry_pass"] != (
                before["provisional_geometry_pass"] - clearance_removed
            ):
                raise SystemExit(
                    f"{cell_id}: post-exclusion geometry-pass count does not reconcile "
                    f"to the adjacent-clearance-only change"
                )
            results[cell_id] = {
                "considered_before": before["considered"],
                "considered_after": after["considered"],
                "considered_delta": after["considered"] - before["considered"],
                "raw_geometry_pass_before": before["raw_geometry_pass"],
                "raw_geometry_pass_after": raw_geometry,
                "raw_geometry_pass_delta": raw_geometry - before["raw_geometry_pass"],
                "eligible_before_exclusions": before["provisional_geometry_pass"],
                "eligible_after_exclusions": after["final_eligible"],
                "eligible_delta": after["final_eligible"] - before["provisional_geometry_pass"],
                "caption_margin_rejections": caption_rejected,
                "captioned_geometry_passes_removed": caption_pass_removed,
                "captioned_geometry_failures_reclassified": caption_fail_reclassified,
                "adjacent_clearance_eligible_removed": clearance_removed,
                "adjacent_clearance_rejections": recorded_clearance_rejections,
                "geometry_failure_rule": geometry_rule,
                "pending_rejections_removed": pending_removed,
                "rejected_by_rule_delta": {
                    rule: after["rejected_by_rule"].get(rule, 0) - before["rejected_by_rule"].get(rule, 0)
                    for rule in baseline["rule_order"]
                },
                "infeasible": after["final_eligible"] == 0,
            }
            markdown.append(
                f'| {cell_id} | {results[cell_id]["considered_delta"]:+d} | '
                f'{results[cell_id]["raw_geometry_pass_delta"]:+d} | '
                f'{results[cell_id]["eligible_before_exclusions"]} | '
                f'{results[cell_id]["eligible_after_exclusions"]} | '
                f'{caption_rejected} | {results[cell_id]["eligible_delta"]:+d} |'
            )

    for cell_id in ("P3/same_paragraph", "P3/far"):
        if results[cell_id]["raw_geometry_pass_after"] != 0 or results[cell_id]["eligible_after_exclusions"] != 0:
            raise SystemExit(f"{cell_id}: preregistered zero cell changed")

    report = {
        "schema_version": "run27-v26-post-exclusion-delta-v1",
        "baseline": {
            "source_run_id": baseline["source_run_id"],
            "source_commit": baseline["source_commit"],
            "artifact_id": baseline["artifact_id"],
            "artifact_sha256": baseline["artifact_sha256"],
            "candidate_record_count": baseline["candidate_record_count"],
            "candidate_boundary_count": baseline["candidate_boundary_count"],
            "provisional_inventory_sha256": baseline["provisional_inventory_sha256"],
        },
        "final": {
            "candidate_record_count": final["candidate_record_count"],
            "candidate_boundary_count": final["enumeration_stats"]["candidate_boundary_count"],
            "candidate_set_sha256": final["candidate_set_sha256"],
            "caption_exclusions_sha256": inputs["caption_exclusions_sha256"],
            "status": final["status"],
        },
        "cells": results,
        "invariants": {
            "candidate_record_count_unchanged": True,
            "candidate_boundary_count_unchanged": True,
            "raw_geometry_pass_changes_limited_to_predeclared_adjacent_clearance_removals": True,
            "non_caption_rejection_rules_unchanged_except_adjacent_clearance_rule": True,
            "adjacent_clearance_rejections_match_predeclared_counts": True,
            "pending_rejections_fully_reclassified_as_caption_margin": True,
            "p3_same_paragraph_zero_preserved": True,
            "p3_far_zero_preserved": True,
            "fixtures_created": final.get("fixtures_created") is False,
            "contexts_created": final.get("contexts_created") is False,
            "model_calls": final.get("model_calls", 0),
        },
    }
    args.json_out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    args.markdown_out.write_text("\n".join(markdown) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "POST_EXCLUSION_DELTA_VERIFIED",
        "candidate_record_count": report["final"]["candidate_record_count"],
        "candidate_set_sha256": report["final"]["candidate_set_sha256"],
        "cells": results,
        "invariants": report["invariants"],
    }, indent=2))


if __name__ == "__main__":
    main()
