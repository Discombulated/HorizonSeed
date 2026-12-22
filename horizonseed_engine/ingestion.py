"""Ingestion + provenance + deterministic chunking.

Page numbers are reported only when the source actually carries page
markers (form feeds from pdftotext, or form feeds in a text file). A
canonical text with no form feeds -- e.g. the NDS canonical text -- has
unknown pages; offsets are the locator, and no default "p.1" is invented.
"""
import hashlib, os, re, subprocess, shutil, tempfile, time
from dataclasses import dataclass
from pathlib import Path
from dataclasses import field
import xml.etree.ElementTree as ET
from .registries import WHITESPACE

PDF_TIMEOUT_SECONDS = 30
# Hard cap on pdftotext output bytes. A small crafted PDF can expand to a
# huge text stream; output goes to a temp file (never captured unbounded
# into RAM) and anything over the cap is rejected unread.
PDF_MAX_OUTPUT_BYTES = 64 * 1024 * 1024


class PdfOutputTooLarge(ValueError):
    """Extracted PDF text exceeds the configured output cap."""


class PdfExtractionTimeout(ValueError):
    """pdftotext exceeded its time budget."""

def sha256_bytes(b): return hashlib.sha256(b).hexdigest()

def extraction_quality(text):
    """Garbled-glyph census for provenance. Ingestion never rewrites
    the text (offsets and hashes must stay those of the source);
    replacement/private-use/control glyphs are counted here and the
    quote-level evidence guard rejects any quote carrying them."""
    counts = {"replacement_chars": 0, "private_use_chars": 0,
              "control_chars": 0}
    for c in text:
        o = ord(c)
        if o == 0xFFFD:
            counts["replacement_chars"] += 1
        elif 0xE000 <= o <= 0xF8FF:
            counts["private_use_chars"] += 1
        elif (o < 0x20 and c not in "\t\n\r\f\x07\x08") or 0x7F <= o <= 0x9F:
            counts["control_chars"] += 1
    counts["garbled_chars"] = sum(counts.values())
    return counts

@dataclass
class Document:
    doc_id: str; title: str; source_path: str; version: str
    text: str; sha256: str; chars: int; page_starts: list
    source_sha256: str | None = None
    extraction_method: str = "provided_text"
    page_words: dict = field(default_factory=dict, repr=False)
    geometry_method: str | None = None
    geometry_error: str | None = None
    @property
    def has_page_markers(self):
        # page_starts is non-empty only when the source carried page
        # boundaries (pdftotext form feeds, incl. a single-page PDF, or
        # form feeds in text). Marker-less text gets [] = page unknown.
        return len(self.page_starts) >= 1
    def provenance(self):
        return {"doc_id": self.doc_id, "title": self.title, "version": self.version,
                "source_sha256": self.source_sha256, "extraction_method": self.extraction_method,
                "geometry_method": self.geometry_method, "geometry_error": self.geometry_error,
                "source_path": self.source_path, "sha256": self.sha256,
                "chars": self.chars,
                "pages": len(self.page_starts) if self.has_page_markers else None,
                "page_markers": self.has_page_markers,
                "page_note": (None if self.has_page_markers else
                              "unknown: source text has no page markers; use offsets"),
                "extraction_quality": extraction_quality(self.text)}
    def page_of(self, offset):
        """1-based page, or None when the source has no page markers."""
        if not self.has_page_markers:
            return None
        page = 1
        for i, s in enumerate(self.page_starts):
            if offset >= s:
                page = i + 1
        return page

def _page_starts(text):
    starts = [0]
    for i, c in enumerate(text):
        if c == "\f":
            starts.append(i + 1)
    return starts if len(starts) > 1 else []

def ingest_text(path, title=None, version="1"):
    p = Path(path); raw = p.read_bytes()
    text = raw.decode("utf-8")  # strict: BOM stays literal U+FEFF
    return Document(p.stem, title or p.stem, str(p), version, text,
                    sha256_bytes(raw), len(text), _page_starts(text), sha256_bytes(raw))

def _run_pdftotext(path, timeout=PDF_TIMEOUT_SECONDS,
                   max_output_bytes=PDF_MAX_OUTPUT_BYTES):
    """pdftotext -layout, output to a private temp file. Argv list only
    (no shell), hard timeout, stderr discarded (it can echo client file
    details), output size capped: the temp file is polled while
    pdftotext runs and the process is killed as soon as output exceeds
    the cap, so a crafted PDF cannot fill the disk before the timeout
    (the compose deployment's small /tmp tmpfs is a second bound)."""
    if not shutil.which("pdftotext"):
        raise RuntimeError("pdftotext (poppler-utils) not available")
    # A local path beginning with "-" would be parsed as a pdftotext
    # option; "./-name" names the same file unambiguously.
    pdf_arg = str(path)
    if pdf_arg.startswith("-"):
        pdf_arg = "./" + pdf_arg
    fd, out_path = tempfile.mkstemp(prefix="hs-pdf-out-", suffix=".txt")
    try:
        with os.fdopen(fd, "wb") as out_fh:
            proc = subprocess.Popen(
                ["pdftotext", "-layout", "-enc", "UTF-8", pdf_arg, "-"],
                stdout=out_fh, stderr=subprocess.DEVNULL)
            deadline = time.monotonic() + timeout
            while True:
                try:
                    proc.wait(timeout=0.05)
                    break
                except subprocess.TimeoutExpired:
                    pass
                if os.path.getsize(out_path) > max_output_bytes:
                    proc.kill(); proc.wait()
                    raise PdfOutputTooLarge(
                        f"extracted PDF text exceeds "
                        f"{max_output_bytes} bytes")
                if time.monotonic() >= deadline:
                    proc.kill(); proc.wait()
                    raise PdfExtractionTimeout(
                        "PDF text extraction timed out")
        if os.path.getsize(out_path) > max_output_bytes:
            raise PdfOutputTooLarge(
                f"extracted PDF text exceeds {max_output_bytes} bytes")
        with open(out_path, "rb") as fh:
            data = fh.read(max_output_bytes + 1)
    finally:
        try:
            os.unlink(out_path)
        except OSError:
            pass
    if proc.returncode != 0:
        raise ValueError("PDF could not be parsed by pdftotext")
    return data.decode("utf-8", errors="replace")

def _document_from_pdf_text(doc_id, title, source, version, out):
    pages = out.split("\f")
    if pages and pages[-1] == "":
        pages.pop()
    starts = []; pos = 0; parts = []
    for pg in pages:
        starts.append(pos); parts.append(pg); pos += len(pg) + 2
    text = "\n\n".join(parts)
    return Document(doc_id, title, source, version, text,
                    sha256_bytes(text.encode()), len(text), starts)

def _pdf_word_geometry(path, timeout=PDF_TIMEOUT_SECONDS, max_output_bytes=PDF_MAX_OUTPUT_BYTES):
    """Read Poppler word boxes. These are word bounds, not inferred cell borders."""
    with tempfile.TemporaryFile() as output:
        proc = subprocess.run(["pdftotext", "-bbox-layout", "-enc", "UTF-8", str(path), "-"],
                              stdout=output, stderr=subprocess.DEVNULL, timeout=timeout, check=False)
        if proc.returncode:
            raise ValueError("word geometry extraction failed")
        if output.tell() > max_output_bytes:
            raise PdfOutputTooLarge("word geometry exceeds output limit")
        output.seek(0)
        root = ET.parse(output).getroot()
    pages = {}
    for number, page in enumerate(root.findall(".//{*}page"), 1):
        words = []
        for word in page.findall(".//{*}word"):
            try:
                box = [float(word.attrib[k]) for k in ("xMin", "yMin", "xMax", "yMax")]
            except (KeyError, ValueError):
                continue
            if word.text:
                words.append({"text": word.text, "bbox": box})
        pages[number] = words
    if not pages:
        raise ValueError("word geometry contains no pages")
    return pages


def ingest_pdf(path, title=None, version="1", timeout=PDF_TIMEOUT_SECONDS,
               max_output_bytes=PDF_MAX_OUTPUT_BYTES, include_geometry=False):
    """Deterministic legacy method: pdftotext -layout, form-feed pages."""
    p = Path(path)
    digest = sha256_bytes(p.read_bytes())
    doc = _document_from_pdf_text(
        p.stem, title or p.stem, str(p), version,
        _run_pdftotext(p, timeout=timeout, max_output_bytes=max_output_bytes))
    if include_geometry:
        try:
            doc.page_words = _pdf_word_geometry(p, timeout, max_output_bytes)
            if len(doc.page_words) != len(doc.page_starts):
                raise ValueError("word geometry page count mismatch")
            doc.geometry_method = "pdftotext_bbox_layout"
        except (OSError, ValueError, ET.ParseError, subprocess.TimeoutExpired) as exc:
            doc.page_words = {}
            doc.geometry_error = type(exc).__name__
    if sha256_bytes(p.read_bytes()) != digest:
        raise ValueError("PDF changed during extraction")
    doc.source_sha256, doc.extraction_method = digest, "pdftotext_layout"
    return doc

def ingest(path, **kw):
    if str(path).lower().endswith(".pdf"):
        return ingest_pdf(path, **kw)
    kw.pop("include_geometry", None)
    return ingest_text(path, **kw)

# --- In-memory ingestion for the HTTP API ---------------------------------
# Submitted names are labels only: never used as filesystem paths, so a
# client cannot make the server read local files. Sanitised to a basename
# with control characters stripped; doc_ids are slugified and de-duplicated
# by the caller via `taken`.

def sanitise_name(name, fallback="document"):
    base = re.split(r"[/\\]", str(name or ""))[-1]
    base = "".join(c for c in base if c.isprintable()).strip()[:200]
    return base or fallback

def _doc_id(name, taken):
    stem = re.sub(r"\.[A-Za-z0-9]{1,8}$", "", name)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", stem).strip("_").lower() or "document"
    candidate, n = slug, 2
    while candidate in taken:
        candidate = f"{slug}_{n}"; n += 1
    taken.add(candidate)
    return candidate

def document_from_text(name, text, taken=None, version="submitted"):
    taken = taken if taken is not None else set()
    clean = sanitise_name(name)
    try:
        digest = sha256_bytes(text.encode("utf-8"))
    except UnicodeEncodeError:
        # e.g. lone surrogates from a JSON "\ud800" escape: client error,
        # not a server fault.
        raise ValueError(
            "submitted text is not valid Unicode (unpaired surrogate?)"
        ) from None
    return Document(_doc_id(clean, taken), clean, f"<submitted:{clean}>",
                    version, text, digest, len(text), _page_starts(text), digest)

def document_from_pdf_bytes(name, data, taken=None, version="submitted",
                            timeout=PDF_TIMEOUT_SECONDS,
                            max_output_bytes=PDF_MAX_OUTPUT_BYTES):
    """Extract text from submitted PDF bytes via pdftotext on a private
    temp file (0600, deleted immediately). No OCR: scanned/image PDFs
    yield little or no text and are rejected by the caller if empty."""
    if not data[:5] == b"%PDF-":
        raise ValueError("submitted file is not a PDF (missing %PDF- header)")
    taken = taken if taken is not None else set()
    clean = sanitise_name(name, fallback="document.pdf")
    fd, tmp = tempfile.mkstemp(prefix="hs-pdf-", suffix=".pdf")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        out = _run_pdftotext(tmp, timeout=timeout,
                             max_output_bytes=max_output_bytes)
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    doc = _document_from_pdf_text(_doc_id(clean, taken), clean,
                                  f"<submitted:{clean}>", version, out)
    doc.source_sha256, doc.extraction_method = sha256_bytes(data), "pdftotext_layout"
    return doc

def _snap(text, p, floor=0):
    if p >= len(text):
        return len(text)
    if p <= 0:
        return 0
    q = p
    # Bounded scan: never search before floor (the chunk window), so
    # whitespace-free text is linear, not quadratic. Returning floor
    # signals the caller to hard-cut.
    while q > floor and text[q - 1] not in WHITESPACE:
        q -= 1
    return q

def chunk_document(doc, size=4000, overlap=800):
    """Snap-rule chunking. Page fields are None without page markers.

    Termination is guaranteed for any input, including text with no
    whitespace at all (a single huge token, base64 blob, minified file):
    where the snap rule cannot advance, the chunk is hard-cut at the size
    limit and the next chunk starts at the previous end (overlap is
    dropped only in that pathological case). Where whitespace exists the
    boundaries are exactly the historical snap rule, so chunk hashes for
    ordinary documents are unchanged.
    """
    if (isinstance(size, bool) or isinstance(overlap, bool)
            or not isinstance(size, int) or not isinstance(overlap, int)
            or size <= 0 or not 0 <= overlap < size):
        raise ValueError("chunk size/overlap must be ints with "
                         "size > 0 and 0 <= overlap < size")
    text = doc.text; chunks = []; start = 0
    while True:
        if start + size >= len(text):
            end = len(text)
        else:
            end = _snap(text, start + size, floor=start)
            if end <= start:  # no whitespace in window: hard cut
                end = start + size
        chunks.append({"id": len(chunks), "doc_id": doc.doc_id, "start": start, "end": end,
            "sha256": sha256_bytes(text[start:end].encode()),
            "page_start": doc.page_of(start),
            "page_end": doc.page_of(max(start, end - 1))})
        if end >= len(text):
            break
        nxt = _snap(text, end - overlap, floor=start)
        # Overlap must still move forward; if a huge token defeats the
        # snap, continue from the previous end (no gap, no overlap).
        start = nxt if nxt > start else end
    return chunks
