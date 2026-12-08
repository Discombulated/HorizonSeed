"""Canonical, block-based caption/callout exclusions for Run 27 v2.6."""
from __future__ import annotations

import re


MARGIN_CHARS = 300
WHOLE_PAGE_KINDS = {"whole_page"}


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _phrase_spans(source: str, phrase: str) -> list[tuple[int, int]]:
    pieces = re.split(r"(\s+)", phrase)
    pattern = "".join(
        r"\s+" if piece.isspace() else re.escape(piece)
        for piece in pieces if piece != ""
    )
    return [match.span(1) for match in re.finditer(f"(?=({pattern}))", source)]


def _page_record(sidecar: dict, pdf_page: int) -> dict:
    matches = [p for p in sidecar["page_records"] if p["pdf_page"] == pdf_page]
    if len(matches) != 1:
        raise ValueError(f"PDF page {pdf_page} does not map to exactly one historical page record")
    page = matches[0]
    if page.get("source") == "ocr" or page.get("status") != "exact_match":
        raise ValueError(f"PDF page {pdf_page} is OCR or lacks exact historical mapping")
    return page


def derive_blocks(source: str, sidecar: dict, register: dict) -> list[dict]:
    """Resolve visual blocks from exact text; never accept guessed offsets."""
    if register.get("schema_version") != 2:
        raise ValueError("caption exclusion register schema_version must be 2")
    blocks = register.get("blocks")
    if not isinstance(blocks, list) or not blocks:
        raise ValueError("caption exclusion register must contain at least one block")
    derived = []
    seen_ids = set()
    for block in blocks:
        block_id = block.get("id")
        if not block_id or block_id in seen_ids:
            raise ValueError("every exclusion block requires a unique ID")
        seen_ids.add(block_id)
        page = _page_record(sidecar, block.get("pdf_page"))
        kind = block.get("kind")
        if kind == "whole_page":
            start = page["canonical_char_start"]
            end = page["canonical_char_end"]
            derived.append({
                "id": block_id, "kind": kind, "pdf_page": page["pdf_page"],
                "start": start, "end": end, "margin_chars": 0,
                "fallback": False, "fragments": [],
                "reason": block.get("reason", "whole_page_exclusion"),
            })
            continue
        if kind not in {"photo_caption", "callout"}:
            raise ValueError(f"unsupported exclusion block kind: {kind}")
        fragments = block.get("fragments")
        if not isinstance(fragments, list) or not fragments:
            raise ValueError(f"{block_id}: block requires ordered fragments")
        mapped = []
        failure = None
        previous_end = -1
        for fragment in fragments:
            text = fragment.get("text", "")
            normalized = normalize(text)
            if not normalized:
                failure = "empty_fragment"
                break
            matches = _phrase_spans(source, normalized)
            if len(matches) != 1:
                failure = f"fragment_match_count_{len(matches)}"
                break
            start, end = matches[0]
            if start < previous_end:
                failure = "fragments_out_of_reading_order_or_overlapping"
                break
            if not (page["canonical_char_start"] <= start < end <= page["canonical_char_end"]):
                failure = "fragment_not_on_registered_pdf_page"
                break
            previous_end = end
            mapped.append({
                "id": fragment.get("id"),
                "text": text,
                "normalized_text": normalized,
                "start": start,
                "end": end,
                "normalized_length": len(normalized),
                "match_count": 1,
            })
        if failure:
            start = page["canonical_char_start"]
            end = page["canonical_char_end"]
            derived.append({
                "id": block_id, "kind": kind, "pdf_page": page["pdf_page"],
                "start": start, "end": end, "margin_chars": 0,
                "fallback": True, "fallback_reason": failure,
                "fragments": mapped, "reason": block.get("reason", "whole_page_fallback"),
            })
            continue
        start, end = mapped[0]["start"], mapped[-1]["end"]
        derived.append({
            "id": block_id, "kind": kind, "pdf_page": page["pdf_page"],
            "start": start, "end": end, "margin_chars": MARGIN_CHARS,
            "fallback": False, "fragments": mapped,
            "reason": block.get("reason", kind),
        })
    return derived


def nearest_block_distance(offset: int, block: dict) -> int:
    start, end = block["start"], block["end"]
    if start <= offset <= end:
        return 0
    return start - offset if offset < start else offset - end


def find_nearest_exclusion(offset: int, blocks: list[dict]) -> tuple[int | None, dict | None]:
    candidates = [(nearest_block_distance(offset, block), block) for block in blocks]
    if not candidates:
        return None, None
    return min(candidates, key=lambda item: (item[0], item[1]["id"]))


def is_excluded_by_block(offset: int, block: dict) -> bool:
    distance = nearest_block_distance(offset, block)
    return distance <= block["margin_chars"]
