"""Build a review-only inventory of current-extractor photo-caption blocks.

This tool never edits the v2.6 caption exclusion list. It maps candidate caption
text into the pinned historical Poppler source using whitespace-only
normalization and renders page images with the detected blocks outlined.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_PDF_SHA256 = "ef923286a1619be687e3f42320ba9830232a78c57c967826eaa5b381c5031cc2"
EXPECTED_CANONICAL_SHA256 = "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb"
EXPECTED_PAGE_SIDECAR_SHA256 = "53ca480933e3145af351af2f965711c30e85592d1f6176aeb0aada15d36aeefe"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _collapse_with_offsets(text: str) -> tuple[str, list[int], list[int]]:
    """Collapse whitespace runs while retaining raw start/end offsets per char."""
    chars: list[str] = []
    starts: list[int] = []
    ends: list[int] = []
    i = 0
    while i < len(text):
        if text[i].isspace():
            j = i + 1
            while j < len(text) and text[j].isspace():
                j += 1
            if chars and chars[-1] != " ":
                chars.append(" ")
                starts.append(i)
                ends.append(j)
            i = j
        else:
            chars.append(text[i])
            starts.append(i)
            ends.append(i + 1)
            i += 1
    if chars and chars[-1] == " ":
        chars.pop()
        starts.pop()
        ends.pop()
    return "".join(chars), starts, ends


def map_caption_to_canonical(caption: str, canonical: str, base_offset: int = 0) -> dict:
    normalized_caption = re.sub(r"\s+", " ", caption).strip()
    normalized_source, starts, ends = _collapse_with_offsets(canonical)
    if not normalized_caption:
        return {"mapping_status": "EMPTY_CAPTION", "matches": []}
    matches = []
    cursor = 0
    while True:
        position = normalized_source.find(normalized_caption, cursor)
        if position < 0:
            break
        finish = position + len(normalized_caption)
        raw_start = starts[position]
        raw_end = ends[finish - 1]
        matches.append({
            "start": raw_start + base_offset,
            "end": raw_end + base_offset,
            "canonical_excerpt": canonical[raw_start:raw_end],
        })
        cursor = position + 1
    if len(matches) == 1:
        status = "MAPPED_UNIQUE"
    elif len(matches) > 1:
        status = "AMBIGUOUS_MULTIPLE"
    else:
        status = "NOT_FOUND"
    return {"mapping_status": status, "matches": matches}


def build_caption_candidates(pdf_path: Path, canonical_path: Path, page_sidecar_path: Path, output_dir: Path) -> dict:
    pdf_path, canonical_path, output_dir = Path(pdf_path).resolve(), Path(canonical_path).resolve(), Path(output_dir).resolve()
    pdf_bytes = pdf_path.read_bytes()
    pdf_sha = sha256(pdf_bytes)
    canonical_bytes = canonical_path.read_bytes()
    canonical_sha = sha256(canonical_bytes)
    canonical = canonical_bytes.decode("utf-8")
    page_sidecar_bytes = Path(page_sidecar_path).read_bytes()
    page_sidecar_sha = sha256(page_sidecar_bytes)
    if page_sidecar_sha != EXPECTED_PAGE_SIDECAR_SHA256:
        raise ValueError("historical reproduction page-table SHA-256 mismatch")
    page_sidecar = json.loads(page_sidecar_bytes.decode("utf-8"))
    if (page_sidecar.get("status") != "PDF_SOURCE_VERIFIED_BY_REPRODUCTION"
            or page_sidecar.get("cleaned_text_sha256") != canonical_sha
            or page_sidecar.get("cleaned_text_chars") != len(canonical)
            or page_sidecar.get("pdf_pages") != 34
            or not all(page_sidecar.get("byte_identity_checks", {}).values())):
        raise ValueError("historical reproduction page table is not bound to canonical source")
    page_offsets = page_sidecar.get("page_offsets", [])
    page_diagnostics = page_sidecar.get("page_diagnostics_against_recovered_canonical", [])
    if len(page_offsets) != 34 or len(page_diagnostics) != 34:
        raise ValueError("historical reproduction page table must cover all 34 pages")
    page_map = {}
    expected_start = 0
    for page, diagnostic in zip(page_offsets, page_diagnostics):
        start, end = page["start_char"], page["end_char_exclusive"]
        pdf_page = page["pdf_page"]
        page_text = canonical[start:end]
        separator = page.get("separator_after", "")
        if (start != expected_start or diagnostic.get("pdf_page") != pdf_page
                or diagnostic.get("exact_sequential_match") is not True
                or diagnostic.get("canonical_start_char") != start
                or diagnostic.get("canonical_end_char_exclusive") != end
                or len(page_text) != page["page_chars"]
                or sha256(page_text.encode("utf-8")) != page["page_sha256"]
                or canonical[end:end + len(separator)] != separator):
            raise ValueError(f"historical page map validation failed on PDF page {pdf_page}")
        page_map[pdf_page] = {"start": start, "end": end}
        expected_start = end + len(separator)
    if expected_start != len(canonical):
        raise ValueError("historical page map does not cover complete canonical text")
    if pdf_sha != EXPECTED_PDF_SHA256:
        raise ValueError("source PDF SHA-256 mismatch")
    if canonical_sha != EXPECTED_CANONICAL_SHA256 or len(canonical) != 63020:
        raise ValueError("canonical Run 27 text SHA-256/character-count mismatch")

    output_dir.mkdir(parents=True, exist_ok=True)
    extracted_path = output_dir / "current-extractor-cleaned.txt"
    from pdf_text_extraction import extract_pdf_text

    extraction = extract_pdf_text(pdf_path, extracted_path)
    extraction_sidecar_path = Path(extraction["removed_blocks_path"])
    sidecar_bytes = extraction_sidecar_path.read_bytes()
    sidecar = json.loads(sidecar_bytes.decode("utf-8"))
    if sidecar["cleaned_text_sha256"] != sha256(extracted_path.read_bytes()):
        raise ValueError("current extractor sidecar does not bind to its cleaned text")
    if sidecar["cleaned_text_sha256"] != extraction["cleaned_text_sha256"]:
        raise ValueError("current extractor return value and sidecar disagree")

    if sidecar.get("pdf_pages") != 34:
        raise ValueError("current extractor did not return the expected 34-page PDF")

    caption_blocks = [
        block for block in sidecar["removed_blocks"]
        if block.get("reason") == "PHOTO_CAPTION"
    ]
    candidates = []
    by_page: dict[int, list[dict]] = {}
    for block in caption_blocks:
        page_record = page_map.get(int(block["page_pdf"]))
        if page_record is None:
            mapped = {"mapping_status": "PAGE_NOT_MAPPED", "matches": []}
        else:
            mapped = map_caption_to_canonical(
                block["text"], canonical[page_record["start"]:page_record["end"]],
                base_offset=page_record["start"],
            )
        candidate_id = f"pdf{int(block['page_pdf']):02d}-block{int(block['block_no']):03d}"
        row = {
            "candidate_id": candidate_id,
            "pdf_page": int(block["page_pdf"]),
            "block_no": int(block["block_no"]),
            "bbox": block["bbox"],
            "font_size": block.get("font_size"),
            "text": block["text"],
            "text_sha256": sha256(block["text"].encode("utf-8")),
            **mapped,
        }
        candidates.append(row)
        by_page.setdefault(row["pdf_page"], []).append(row)

    image_names = []
    with fitz.open(pdf_path) as doc:
        for page_no, page_candidates in sorted(by_page.items()):
            page = doc[page_no - 1]
            for row in page_candidates:
                page.draw_rect(fitz.Rect(*row["bbox"]), color=(1, 0, 0), width=2)
            image_name = f"pdf-page-{page_no:02d}-caption-review.png"
            page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False).save(output_dir / image_name)
            image_names.append(image_name)
            for row in page_candidates:
                row["review_image"] = image_name

    mapping_counts = {
        status: sum(row["mapping_status"] == status for row in candidates)
        for status in ("MAPPED_UNIQUE", "AMBIGUOUS_MULTIPLE", "NOT_FOUND", "EMPTY_CAPTION")
    }
    result = {
        "schema_version": "run27-caption-exclusion-candidates-v1",
        "status": "PENDING_REVIEW",
        "review_required": True,
        "automatic_exclusion_authorized": False,
        "canonical_source": {
            "path": str(canonical_path.relative_to(ROOT)),
            "sha256": canonical_sha,
            "characters": len(canonical),
        },
        "source_pdf": {
            "path": str(pdf_path.relative_to(ROOT)),
            "sha256": pdf_sha,
            "git_blob": "377176b8b7e4cff6441c6cea4116a8495e807d7c",
        },
        "current_extractor": {
            "path": "tools/pdf_text_extraction.py",
            "sha256": sha256((ROOT / "tools/pdf_text_extraction.py").read_bytes()),
            "cleaned_text_sha256": sidecar["cleaned_text_sha256"],
            "sidecar_sha256": sha256(sidecar_bytes),
            "ocr_pages": sidecar["ocr_pages"],
            "removed_block_count": sidecar["removed_block_count"],
        },
        "caption_candidate_count": len(candidates),
        "mapping_counts": mapping_counts,
        "candidate_blocks": candidates,
        "page_review_images": image_names,
        "review_rule": (
            "Compare every outlined block with its page image. Do not infer a canonical "
            "offset from a non-unique or missing text match. Keep the exclusion list "
            "PENDING_REVIEW until a reviewer confirms each interval and its reason."
        ),
    }
    (output_dir / "caption-candidates.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output_dir / "current-extractor.removed-blocks.json").write_bytes(sidecar_bytes)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--canonical-text", type=Path, required=True)
    parser.add_argument("--page-sidecar", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = build_caption_candidates(args.pdf, args.canonical_text, args.page_sidecar, args.output_dir)
    print(json.dumps({
        "status": result["status"],
        "caption_candidate_count": result["caption_candidate_count"],
        "mapping_counts": result["mapping_counts"],
        "page_review_images": result["page_review_images"],
        "automatic_exclusion_authorized": result["automatic_exclusion_authorized"],
    }, indent=2))


if __name__ == "__main__":
    main()
