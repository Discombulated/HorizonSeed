"""Check source byte identity, page mappings and split separation.

Cases require source_file, source_sha256, source_kind, page (1-based),
page_text_sha256 and split. Page text hashes use NFC and whitespace collapse
on pdftotext -layout output. An optional reviewed_document_group flags known
equivalent documents with different bytes. A group is a curator assertion.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import unicodedata


def valid_hash(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def page_count(path):
    output = subprocess.run(["pdfinfo", str(path)], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                            encoding="utf-8", check=True, timeout=30).stdout
    match = re.search(r"^Pages:\s*(\d+)\s*$", output, re.M)
    if not match:
        raise ValueError("page count unavailable")
    return int(match.group(1))


def page_text_hash(path, page):
    output = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page),
                             "-layout", "-enc", "UTF-8", str(path), "-"],
                            stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                            check=True, timeout=60).stdout
    normalized = " ".join(unicodedata.normalize("NFC", output).split())
    if not normalized:
        raise ValueError("no page text")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def verify(manifest, root):
    errors, cases, documents = [], [], {}
    seen_pages, seen_images, groups = set(), {}, {}
    entries = manifest.get("cases", []) if isinstance(manifest, dict) else []
    if not isinstance(entries, list) or not entries:
        return {"pass": False, "errors": [{"reason": "empty_or_invalid_manifest"}],
                "verified_documents": 0, "cases": []}
    for i, case in enumerate(entries):
        reasons = []
        cases.append({"case": i, "status": "unresolved", "reasons": reasons})
        if not isinstance(case, dict):
            reasons.append("invalid_case")
        else:
            sha, name = case.get("source_sha256"), case.get("source_file")
            page, split = case.get("page"), case.get("split")
            if (not valid_hash(sha) or not isinstance(name, str) or not name
                    or type(page) is not int or page < 1
                    or split not in ("development", "validation", "holdout")):
                reasons.append("missing_or_invalid_source_identity")
            else:
                path = root / name
                try:
                    if not path.is_file():
                        reasons.append("source_file_unavailable")
                    elif hashlib.sha256(path.read_bytes()).hexdigest() != sha:
                        reasons.append("source_hash_mismatch")
                    else:
                        documents.setdefault(sha, set()).add(split)
                        key = (sha, page)
                        if key in seen_pages:
                            reasons.append("duplicate_page")
                        seen_pages.add(key)
                        if case.get("source_kind") != "original_document":
                            reasons.append("original_document_unconfirmed")
                        if not valid_hash(case.get("page_text_sha256")):
                            reasons.append("missing_page_mapping")
                        elif page > page_count(path):
                            reasons.append("page_out_of_range")
                        elif page_text_hash(path, page) != case["page_text_sha256"]:
                            reasons.append("page_text_hash_mismatch")
                        group = case.get("reviewed_document_group")
                        if group is not None:
                            if not isinstance(group, str) or not group.strip():
                                reasons.append("invalid_document_group")
                            else:
                                groups.setdefault(group, set()).add(split)
                except (OSError, ValueError, subprocess.SubprocessError):
                    reasons.append("source_inspection_failed")
            image = case.get("image_sha256")
            if image is not None:
                if not valid_hash(image):
                    reasons.append("invalid_image_hash")
                elif image in seen_images:
                    reasons.append("duplicate_image")
                else:
                    seen_images[image] = i
        if not reasons:
            cases[-1]["status"] = "verified_byte_and_text_binding"
        errors.extend({"case": i, "reason": reason} for reason in reasons)
    for sha, splits in documents.items():
        if len(splits) > 1:
            errors.append({"source_sha256": sha, "reason": "cross_split_document", "splits": sorted(splits)})
    for group, splits in groups.items():
        if len(splits) > 1:
            errors.append({"group": group, "reason": "cross_split_reviewed_group", "splits": sorted(splits)})
    return {"pass": not errors, "errors": errors, "verified_documents": len(documents), "cases": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    result = verify(json.loads(args.manifest.read_text(encoding="utf-8")), args.manifest.parent)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["pass"] else 1)


if __name__ == "__main__":
    main()
