"""Verify recorded file bindings and metrics. This does not authenticate a run."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_record(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result

    def invalid(value):
        raise ValueError("non-finite JSON number")

    return json.loads(path.read_bytes(), object_pairs_hook=unique, parse_constant=invalid)


def is_hash(value, length=64):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{%d}" % length, value) is not None


def verify(record_path, selection_path, results_path, prior_path=None, sample=None, check_revision=False):
    errors = []
    try:
        record = read_record(record_path)
        selection = read_record(selection_path)
        results = read_record(results_path)
        if record["version"] != "fidelity-run/1" or record["kind"] not in ("replay", "evaluation"):
            errors.append("record_version_or_kind")
        for key, path in (("selection_sha256", selection_path), ("results_sha256", results_path)):
            if record.get(key) != digest(path):
                errors.append(key)
        if not is_hash(record.get("git_head"), 40):
            errors.append("git_head")
        for key in ("python", "pdftotext", "tesseract"):
            if not isinstance(record.get(key), str) or not record[key].strip():
                errors.append(key)
        if not is_hash(record.get("english_tessdata_sha256")):
            errors.append("english_tessdata_sha256")
        if "published_source_commit" in record or "source_tree_sha" in record:
            if not all(is_hash(record.get(k), 40) for k in ("published_source_commit", "source_tree_sha")):
                errors.append("published_source_identity")
        if check_revision:
            revision = record.get("published_source_commit") or record["git_head"]
            def resolve(commit):
                return subprocess.run(["git", "rev-parse", "--verify", commit + "^{tree}"],
                                      capture_output=True, text=True, timeout=30)
            resolved = resolve(revision)
            if resolved.returncode and revision != record["git_head"]:
                resolved = resolve(record["git_head"])
            resolved.check_returncode()
            tree = resolved.stdout.strip()
            if record.get("source_tree_sha") and tree != record["source_tree_sha"]:
                errors.append("source_tree_sha")
        for key in ("dataset_revision", "annotation_sha256", "selection"):
            if not selection.get(key) or selection[key] != results.get(key):
                errors.append(key)
        if not is_hash(selection.get("dataset_revision"), 40) or not is_hash(selection.get("annotation_sha256")):
            errors.append("dataset_identity")
        selected, measured, recorded = selection["cases"], results["cases"], record["cases"]
        if not all(isinstance(c, list) and c for c in (selected, measured, recorded)):
            return errors + ["empty_or_invalid_cases"]
        indices = [c["index"] for c in selected]
        if any(type(i) is not int or i < 0 for i in indices) or len(set(indices)) != len(indices):
            errors.append("selection_indices")
        if [c["index"] for c in measured] != indices or [c["index"] for c in recorded] != indices:
            errors.append("case_order_or_indices")
        if len(measured) != len(selected) or len(recorded) != len(selected):
            errors.append("case_count")
        for source, row, case in zip(selected, measured, recorded):
            i = source["index"]
            if not source.get("image_path") or row.get("image_path") != source["image_path"]:
                errors.append(f"case_{i}_image_path")
            for key in ("pdf_sha256", "reference_sha256"):
                if not is_hash(source.get(key)) or case.get(key) != source[key]:
                    errors.append(f"case_{i}_{key}")
            if not is_hash(source.get("image_sha256")) or not is_hash(case.get("extracted_text_sha256")):
                errors.append(f"case_{i}_hash")
            for key in ("reference_characters", "character_edits", "reference_words", "word_edits"):
                if type(row.get(key)) is not int or row[key] < 0:
                    errors.append(f"case_{i}_{key}")
            if type(row.get("manifest_complete")) is not bool or not isinstance(row.get("ocr_pages"), list):
                errors.append(f"case_{i}_extraction_status")
            elif any(type(p) is not int or p < 1 for p in row["ocr_pages"]):
                errors.append(f"case_{i}_ocr_pages")
            if sample is not None:
                for suffix, key in (("pdf", "pdf_sha256"), ("png", "image_sha256"), ("reference.txt", "reference_sha256")):
                    if digest(sample / f"{i:02d}.{suffix}") != source.get(key):
                        errors.append(f"case_{i}_{key}_artifact")
        totals = results["totals"]
        for key in ("reference_characters", "character_edits", "reference_words", "word_edits"):
            if type(totals.get(key)) is not int or totals[key] != sum(c[key] for c in measured):
                errors.append(f"total_{key}")
        for rate, numerator, denominator in (("cer", "character_edits", "reference_characters"),
                                              ("wer", "word_edits", "reference_words")):
            value = totals.get(rate)
            if (type(value) not in (float, int) or not math.isfinite(value) or totals[denominator] <= 0
                    or not math.isclose(value, totals[numerator] / totals[denominator], rel_tol=1e-12)):
                errors.append(f"total_{rate}")
        if record["kind"] == "replay" and prior_path is None:
            errors.append("prior_required")
        if prior_path is not None:
            prior = read_record(prior_path)
            if record.get("prior_results_sha256") != digest(prior_path):
                errors.append("prior_results_sha256")
            for key in ("cases", "totals"):
                if record.get(f"prior_{key}_match") is not (prior[key] == results[key]):
                    errors.append(f"prior_{key}_match")
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, subprocess.SubprocessError):
        errors.append("malformed_or_unavailable_record")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("record", "selection", "results"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--prior", type=Path)
    parser.add_argument("--sample", type=Path, help="also verify available PDF, image and reference bytes")
    parser.add_argument("--check-revision", action="store_true", help="resolve the recorded source tree in this Git repository")
    args = parser.parse_args()
    errors = verify(args.record, args.selection, args.results, args.prior, args.sample, args.check_revision)
    print(json.dumps({"pass": not errors, "errors": errors}, indent=2))
    raise SystemExit(bool(errors))


if __name__ == "__main__":
    main()
