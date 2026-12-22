"""Replayable offsets into the exact supplied text, with no inferred PDF offsets.

Offsets are zero-based, half-open Unicode code-point offsets. Whitespace may
be collapsed for matching, but the returned slice always comes from the input.
"""
from bisect import bisect_right
import hashlib
import re

VERSION = "source-provenance/1"


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class _PageIndex:
    def __init__(self, text, offset, page):
        self.text, self.offset, self.page = text, offset, page
        self.starts, self.source_starts, self.source_ends = [], [], []
        words = []
        pos = 0
        for match in re.finditer(r"\S+", text):
            if words:
                pos += 1
            self.starts.append(pos)
            self.source_starts.append(match.start())
            self.source_ends.append(match.end())
            words.append(match.group())
            pos += len(match.group())
        self.normal = " ".join(words)

    def source_span(self, start, end):
        first = bisect_right(self.starts, start) - 1
        last = bisect_right(self.starts, end - 1) - 1
        return (self.source_starts[first] + start - self.starts[first],
                self.source_starts[last] + end - self.starts[last])


def _line_hyphen_candidate(page, normal):
    """Find a source span after a possible line-end hyphen join.

    The join is an interpretation. Its result is never a verbatim binding.
    """
    pattern = re.compile(r"(?<=[A-Za-z])-[ \t]*\r?\n[ \t]*(?=[a-z])")
    cuts = list(pattern.finditer(page.text))
    if not cuts:
        return []
    chars, positions, cursor = [], [], 0
    for cut in cuts:
        chars.append(page.text[cursor:cut.start()])
        positions.extend(range(cursor, cut.start()))
        cursor = cut.end()
    chars.append(page.text[cursor:])
    positions.extend(range(cursor, len(page.text)))
    joined = _PageIndex("".join(chars), 0, page.page)
    found, start = [], joined.normal.find(normal)
    while start >= 0 and len(found) < 2:
        a, b = joined.source_span(start, start + len(normal))
        found.append((positions[a], positions[b - 1] + 1))
        start = joined.normal.find(normal, start + 1)
    return found


def bind_claims(doc_id, text, claims, *, extraction_method="provided_text",
                source_manifest=None, document_version=None):
    """Bind claim dictionaries to unique source spans on their reported page.

    A text without form feeds has unknown page numbers. Ambiguous or rewritten
    quotes remain unresolved. PDF byte coordinates are never inferred.
    """
    manifest_errors = []
    has_pages = "\f" in text
    parts = text.split("\f")
    digest = _sha(text)
    manifest_pages = {}
    if source_manifest is not None:
        if not isinstance(source_manifest, dict):
            manifest_errors.append("invalid_manifest")
        else:
            if source_manifest.get("version") != "pdf-source-manifest/1":
                manifest_errors.append("unsupported_manifest_version")
            if source_manifest.get("text_sha256") != digest:
                manifest_errors.append("text_hash_mismatch")
            if source_manifest.get("complete") is not True:
                manifest_errors.append("incomplete_extraction")
            if source_manifest.get("page_count_matches") is not True:
                manifest_errors.append("page_count_unconfirmed")
            if source_manifest.get("coordinate_system") != "unicode_code_points_half_open":
                manifest_errors.append("unsupported_coordinates")
            if document_version is not None and source_manifest.get("document_version") != document_version:
                manifest_errors.append("document_version_mismatch")
            rows = source_manifest.get("pages")
            if not isinstance(rows, list) or len(rows) != len(parts):
                manifest_errors.append("page_count_mismatch")
            else:
                cursor = 0
                for number, (part, row) in enumerate(zip(parts, rows), 1):
                    if not isinstance(row, dict) or (
                        row.get("page") != number or row.get("start") != cursor
                        or row.get("end") != cursor + len(part)
                        or row.get("text_sha256") != _sha(part)
                        or row.get("document_id") != doc_id
                        or row.get("pdf_sha256") != source_manifest.get("pdf_sha256")
                        or row.get("method") not in ("pdftotext", "tesseract")
                        or row.get("sparse") is not False
                    ):
                        manifest_errors.append(f"invalid_page_{number}")
                    else:
                        manifest_pages[number] = row
                    cursor += len(part) + 1
            if not isinstance(source_manifest.get("pdf_sha256"), str) or not re.fullmatch(
                    r"[0-9a-f]{64}", source_manifest["pdf_sha256"]):
                manifest_errors.append("invalid_pdf_hash")
        if not manifest_errors:
            has_pages = True
    pages, offset = [], 0
    for number, part in enumerate(parts, 1):
        pages.append(_PageIndex(part, offset, number if has_pages else None))
        offset += len(part) + 1
    records = []
    for claim in claims:
        quote = claim.get("quote")
        normal = " ".join(quote.split()) if isinstance(quote, str) else ""
        page = claim.get("page")
        candidates = pages
        if has_pages and isinstance(page, int) and not isinstance(page, bool):
            candidates = [p for p in pages if p.page == page]
        matches = []
        if normal:
            for p in candidates:
                start = p.normal.find(normal)
                while start >= 0:
                    end = start + len(normal)
                    a, b = p.source_span(start, end)
                    matches.append((p, a, b))
                    if len(matches) > 1:
                        break
                    start = p.normal.find(normal, start + 1)
                if len(matches) > 1:
                    break
        record = {"claim_id": claim.get("claim_id"), "doc_id": doc_id,
                  "text_sha256": digest, "extraction_method": extraction_method,
                  "provenance_version": VERSION, "document_version": document_version,
                  "pdf_sha256": None, "page": None,
                  "start": None, "end": None, "source_text": None,
                  "pdf_byte_offsets": None, "extraction_confidence": None}
        if len(matches) == 1:
            p, a, b = matches[0]
            record.update(status="bound", page=p.page, start=p.offset + a,
                          end=p.offset + b, source_text=p.text[a:b])
            if not manifest_errors and p.page in manifest_pages:
                row = manifest_pages[p.page]
                record.update(extraction_method=row["method"],
                              pdf_sha256=row["pdf_sha256"],
                              document_version=source_manifest.get("document_version"),
                              extraction_confidence=row.get("confidence"))
        else:
            record["status"] = "ambiguous" if matches else "unresolved"
            if not matches and normal:
                recovered = [(p, a, b) for p in candidates
                             for a, b in _line_hyphen_candidate(p, normal)]
                if len(recovered) == 1:
                    p, a, b = recovered[0]
                    record.update(status="reconstructed", page=p.page,
                                  start=p.offset + a, end=p.offset + b,
                                  source_text=p.text[a:b],
                                  transformation="possible_line_end_hyphen_join")
        records.append(record)
    return {"version": VERSION, "text_sha256": digest,
            "coordinate_system": "unicode_code_points_half_open",
            "manifest_errors": manifest_errors,
            "complete": not manifest_errors and bool(records) and all(r["status"] == "bound" for r in records),
            "records": records}
