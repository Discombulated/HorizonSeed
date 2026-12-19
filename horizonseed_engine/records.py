"""Real pilot-extraction integration: analyse saved pilot records offline.

This module consumes an existing ``pilot-records.jsonl`` (one JSON object per
call attempt, as written by ``tools/hs3_stage1_pilot/run_pilot.py`` execute)
plus the source text the quotes were extracted from. It makes **no model
call, has no live client, and dispatches nothing**: it only re-validates the
recorded quotes against their chunk text with this engine's validator,
classifies the unsupported ones, and feeds the valid claims into the existing
structure -> pair -> verify -> pathway pipeline.

Honesty boundary (do not soften):
- The Stage 1 pilot HAS run (revision 1). Reported rev1 numbers: M0 93.94%,
  G5 98.33% (59/60), G3 unsupported 6.06% -- a FAIL against the <=5% gate --
  G4 1.04%, cap used 120/200 after rev1, cumulative 198/200. The G3 failure is not hidden here.
- The rev1 records are NOT on this machine, so those numbers are reported,
  not recomputed locally. Any records file supplied to this module must carry
  its own provenance (model / revision / prompt & chunk hashes / timestamps);
  without it, a file cannot be claimed to be the rev1 records.
- Rates computed here use this engine's validator reimplementation
  (including its provisional ``non_contiguous`` flag), not the pilot's pinned
  validator, so a recomputed M0/G3/G4/G5 here is an engine-side check, not a
  replacement pilot score.
- The offline demo path (pipeline.analyse) is unchanged: its sentence
  selector copies source sentences, so its acceptance is by construction and
  is not a model or pilot result.
"""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from .claims import structure
from .ingestion import chunk_document, ingest
from .pairing import pair_candidates
from .pathway import build_pathway
from .registries import normalise
from .validator import SPLICE_MARKERS, prepare_chunk, validate_occurrence
from .verification import verify_pair

# Reported revision-1 pilot outcome (records not local; see module docstring).
REPORTED_REV1 = {
    "M0_percent": 93.94,
    "G3_unsupported_percent": 6.06,
    "G3_threshold_percent": 5.0,
    "G3_pass": False,
    "G4_percent": 1.04,
    "G5_percent": 98.33,
    "G5_valid_calls": 59,
    "G5_attempted_calls": 60,
    "cap_used": 120,
    "cap_total": 200,
    "records_local": False,
}

UNSUPPORTED_CATEGORIES = (
    "explicit_marker_splice",
    "fragment_splice",
    "near_miss_small_edit",
    "truncation_or_extension",
    "paraphrase_no_anchor",
    "other",
)

RECORDS_LIMITATIONS = [
    "PILOT HAS RUN (revision 1), G3 GATE FAILED: reported rev1 M0 93.94%, "
    "G5 98.33% (59/60), G3 unsupported 6.06% against a <=5% threshold "
    "(FAIL), G4 1.04%, call cap 120/200 after rev1, cumulative 198/200. Do not quote the "
    "M0/G5 numbers without the G3 failure.",
    "Records provenance required: the rev1 pilot-records.jsonl is not on "
    "this machine, so the rev1 numbers above are reported, not recomputed "
    "here. A records file analysed by this path is only as trustworthy as "
    "the provenance recorded in it (model, revision, prompt/chunk hashes, "
    "timestamps, source hash); missing provenance is flagged, and an "
    "unprovenanced file must not be presented as the rev1 records.",
    "Rates in this report are recomputed with this engine's validator "
    "reimplementation (provisional non_contiguous flag included), not the "
    "pilot's pinned validator; they are an engine-side check on the supplied "
    "records, not a replacement pilot score.",
    "Unsupported-quote categories are deterministic heuristics over token "
    "overlap with the best-matching source sentence, for triage of the G3 "
    "failure; they are not analyst-adjudicated labels.",
    "Valid claims are de-duplicated by source span before pairing (the pilot "
    "repeats each chunk), so claim/candidate counts are not raw occurrence "
    "counts. Classification, topics and pairing remain heuristics; candidate "
    "pairs need analyst review and 'conditional' does not mean a "
    "contradiction was found.",
    "No model call was made by this analysis and no live model client "
    "exists in this package; this path only reads saved records. Nothing "
    "here authorises dispatch, further model calls, or prompt revision.",
    "Pages are unknown where the source text has no page markers; offsets "
    "are the locator. Historical precedent search is not built.",
]


# --- strict record parsing (mirrors the pilot runner, no repair) -----------

def parse_record_quotes(rec):
    """Strict schema parse, no repair. Returns list[str] or raises ValueError.

    Same contract as run_pilot.parse_record_quotes: an error record, a
    missing/non-string raw response, non-JSON content, or a payload that is
    not an object with a ``quotes`` list of strings is an invalid call.
    """
    if not isinstance(rec, dict):
        raise ValueError("record is not a JSON object")
    if rec.get("error"):
        err = rec["error"]
        raise ValueError(
            f"transport/error record: {err.get('type') if isinstance(err, dict) else err}")
    raw = rec.get("raw")
    if not isinstance(raw, str):
        raise ValueError("record has no raw response")
    data = json.loads(raw)
    content = data["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("message content is not a string")
    payload = json.loads(content)
    if not isinstance(payload, dict) or not isinstance(payload.get("quotes"), list):
        raise ValueError("payload is not an object with a quotes list")
    if not all(isinstance(q, str) for q in payload["quotes"]):
        raise ValueError("quotes list contains a non-string")
    return payload["quotes"]


def load_records(path):
    """Load pilot-records.jsonl. Returns (records, file_sha256).

    A malformed JSONL line becomes an error record (counted as an attempted,
    invalid call, exactly as the runner's score step counts it) rather than
    being silently dropped or repaired.
    """
    raw = Path(path).read_bytes()
    records = []
    for line in raw.decode("utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            rec = {"chunk_id": None, "error": {"type": "malformed_jsonl_line"}}
        if not isinstance(rec, dict):
            rec = {"chunk_id": None, "error": {"type": "record_not_an_object"}}
        records.append(rec)
    return records, hashlib.sha256(raw).hexdigest()


def load_chunks(chunks_path, doc):
    """Load an approved chunk-list JSON and verify it against the source.

    Fail-closed: a source_sha256 or per-chunk sha256 that does not match the
    supplied source raises ValueError, so quotes are never validated against
    the wrong text. Returns chunk dicts {id, start, end, sha256}.
    """
    data = json.loads(Path(chunks_path).read_text(encoding="utf-8"))
    chunks = data.get("chunks") if isinstance(data, dict) else data
    if not isinstance(chunks, list) or not chunks:
        raise ValueError("chunk file has no chunks list")
    source_sha = data.get("source_sha256") if isinstance(data, dict) else None
    if source_sha and source_sha != doc.sha256:
        raise ValueError(
            f"chunk list source_sha256 {source_sha} does not match source "
            f"{doc.sha256}; refusing to validate against mismatched text")
    out = []
    seen_ids = set()
    for c in chunks:
        if not isinstance(c, dict):
            raise ValueError(f"chunk entry is not an object: {c!r}")
        for field_name in ("id", "start", "end"):
            v = c.get(field_name)
            if isinstance(v, bool) or not isinstance(v, int):
                raise ValueError(
                    f"chunk {field_name} must be an int, got {v!r}")
        if c["id"] in seen_ids:
            raise ValueError(f"duplicate chunk id {c['id']}")
        seen_ids.add(c["id"])
        start, end = c["start"], c["end"]
        if not (0 <= start < end <= len(doc.text)):
            raise ValueError(f"chunk {c.get('id')} span [{start},{end}) outside source")
        sha = hashlib.sha256(doc.text[start:end].encode("utf-8")).hexdigest()
        if c.get("sha256") and c["sha256"] != sha:
            raise ValueError(
                f"chunk {c.get('id')} sha256 mismatch: file {c['sha256']}, "
                f"source slice {sha}")
        out.append({"id": c["id"], "doc_id": doc.doc_id,
                    "start": start, "end": end, "sha256": sha,
                    "page_start": doc.page_of(start),
                    "page_end": doc.page_of(max(start, end - 1))})
    return out


# --- unsupported-quote classifier -------------------------------------------
# Deterministic triage of *why* a quote is unsupported, with token-overlap
# evidence against the best-matching source sentence. Precedence (first match
# wins): explicit marker > truncation/extension (verbatim run + extra tokens
# at one end only, or a mid-word cut) > near-miss small edit (high
# containment in one sentence with a long verbatim run) > fragment splice
# (disjoint verbatim fragments, from different sentences or far apart,
# covering most of the quote) > paraphrase with no anchor (low containment,
# no long verbatim run) > other.

_TOKEN = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)?%?")
_SENTENCE = re.compile(r"[^.!?\n]+(?:[.!?]+|$)")


def _tokens(text):
    return _TOKEN.findall(normalise(text).lower())


def _sentences(chunk_text):
    """(start, end, text) sentence-ish spans of the chunk (offsets local)."""
    out = []
    for m in _SENTENCE.finditer(chunk_text):
        if m.group().strip():
            out.append((m.start(), m.end(), m.group().strip()))
    return out or [(0, len(chunk_text), chunk_text.strip())]


def _longest_run(quote_tokens, source_tokens):
    """Longest contiguous token run of the quote appearing in the source."""
    if not quote_tokens or not source_tokens:
        return 0
    src = " " + " ".join(source_tokens) + " "
    best = 0
    for i in range(len(quote_tokens)):
        for j in range(i + best + 1, len(quote_tokens) + 1):
            if " " + " ".join(quote_tokens[i:j]) + " " in src:
                best = j - i
            else:
                break
    return best


def _anchored_run(quote_tokens, source_tokens, from_start):
    """Length of the verbatim run anchored at the quote's start (or end)."""
    src = " " + " ".join(source_tokens) + " "
    n = len(quote_tokens)
    best = 0
    for k in range(1, n + 1):
        frag = quote_tokens[:k] if from_start else quote_tokens[n - k:]
        if " " + " ".join(frag) + " " in src:
            best = k
        elif from_start:
            break
    return best


def _fragment_cover(quote_tokens, chunk_text):
    """Greedy cover by disjoint verbatim fragments of >=3 tokens.

    Returns (fragment_count, covered_tokens, sentence_ids) where sentence_ids
    are the chunk sentences the fragments were found in. Fragments must not
    overlap in the source (same discipline as the runner's cover).
    """
    sentences = _sentences(chunk_text)
    sent_tokens = [_tokens(s[2]) for s in sentences]
    # Token stream of the whole chunk with a sentence id per token.
    stream, owner = [], []
    for si, toks in enumerate(sent_tokens):
        stream.extend(toks)
        owner.extend([si] * len(toks))
    used, fragments, covered, frag_sentences = [], 0, 0, set()
    i = 0
    while i < len(quote_tokens):
        best = None
        for j in range(len(quote_tokens), i + 2, -1):  # longest first, >=3
            frag = quote_tokens[i:j]
            for pos in range(len(stream) - len(frag) + 1):
                if stream[pos:pos + len(frag)] != frag:
                    continue
                if any(pos < e and s < pos + len(frag) for s, e in used):
                    continue
                best = (j, pos, pos + len(frag))
                break
            if best:
                break
        if best is None:
            i += 1
        else:
            fragments += 1
            covered += best[0] - i
            used.append((best[1], best[2]))
            frag_sentences.update(owner[best[1]:best[2]])
            i = best[0]
    return fragments, covered, frag_sentences


def classify_unsupported(quote, chunk_text):
    """Classify one unsupported quote, with token-overlap evidence.

    Returns a dict: category, rationale, markers_found, quote_token_count,
    best_source_sentence (+ chunk-local offsets), shared_token_count,
    containment (shared / quote tokens, multiset), jaccard,
    longest_verbatim_token_run, fragment_count, fragment_coverage.
    """
    q_tokens = _tokens(quote)
    sentences = _sentences(chunk_text)
    best = None  # (shared, containment, jaccard, start, end, text, s_tokens)
    q_counter = Counter(q_tokens)
    for start, end, text in sentences:
        s_tokens = _tokens(text)
        shared = sum((q_counter & Counter(s_tokens)).values())
        containment = shared / len(q_tokens) if q_tokens else 0.0
        union = sum((q_counter | Counter(s_tokens)).values())
        jaccard = shared / union if union else 0.0
        cand = (shared, containment, jaccard, start, end, text, s_tokens)
        if best is None or (cand[1], cand[2]) > (best[1], best[2]):
            best = cand
    shared, containment, jaccard, b_start, b_end, b_text, b_tokens = best
    chunk_tokens = _tokens(chunk_text)
    longest = _longest_run(q_tokens, chunk_tokens)
    frag_count, frag_covered, frag_sentences = _fragment_cover(q_tokens, chunk_text)
    frag_coverage = frag_covered / len(q_tokens) if q_tokens else 0.0
    markers = [m for m in SPLICE_MARKERS if m in quote]

    prefix_run = _anchored_run(q_tokens, chunk_tokens, from_start=True)
    suffix_run = _anchored_run(q_tokens, chunk_tokens, from_start=False)
    n = len(q_tokens)
    # Mid-word cut: first/last quote token is a strict prefix/suffix of a
    # source token and the rest of the quote is a verbatim anchored run.
    mid_word_cut = False
    if n >= 3:
        if prefix_run >= n - 1 and any(
                t != q_tokens[-1] and t.startswith(q_tokens[-1])
                for t in chunk_tokens):
            mid_word_cut = True
        if suffix_run >= n - 1 and any(
                t != q_tokens[0] and t.endswith(q_tokens[0])
                for t in chunk_tokens):
            mid_word_cut = True

    if markers:
        category = "explicit_marker_splice"
        rationale = f"explicit omission marker(s) {markers} in an unsupported quote"
    elif n and (mid_word_cut or
                (max(prefix_run, suffix_run) >= max(3, 0.6 * n)
                 and 0 < n - max(prefix_run, suffix_run) <= max(3, 0.2 * n))):
        category = "truncation_or_extension"
        rationale = ("mid-word cut at quote boundary" if mid_word_cut else
                     f"verbatim run of {max(prefix_run, suffix_run)}/{n} tokens "
                     "anchored at one end, extra tokens only at the other end")
    elif containment >= 0.75 and longest >= max(4, 0.5 * n):
        category = "near_miss_small_edit"
        rationale = (f"{containment:.0%} of quote tokens appear in the best "
                     f"source sentence with a {longest}-token verbatim run: "
                     "small edit (word/number substitution, insertion or "
                     "deletion) rather than a splice or paraphrase")
    elif frag_count >= 2 and frag_coverage >= 0.7 and len(frag_sentences) >= 2:
        category = "fragment_splice"
        rationale = (f"{frag_count} disjoint verbatim fragments from "
                     f"{len(frag_sentences)} different source sentences cover "
                     f"{frag_coverage:.0%} of quote tokens")
    elif containment < 0.5 and longest <= 3:
        category = "paraphrase_no_anchor"
        rationale = (f"only {containment:.0%} of quote tokens appear in the "
                     f"best source sentence and the longest verbatim run is "
                     f"{longest} token(s): no verbatim anchor")
    else:
        category = "other"
        rationale = ("unsupported but matches no splice / small-edit / "
                     "truncation / paraphrase pattern above; needs analyst "
                     "inspection")
    return {
        "category": category,
        "rationale": rationale,
        "markers_found": markers,
        "quote_token_count": n,
        "best_source_sentence": b_text,
        "best_sentence_chunk_start": b_start,
        "best_sentence_chunk_end": b_end,
        "shared_token_count": shared,
        "containment": round(containment, 4),
        "jaccard": round(jaccard, 4),
        "longest_verbatim_token_run": longest,
        "fragment_count": frag_count,
        "fragment_coverage": round(frag_coverage, 4),
        "fragment_sentence_count": len(frag_sentences),
    }


# --- records analysis ---------------------------------------------------------

def _rate(numerator, denominator, threshold=None, pass_if=None):
    rate = numerator / denominator if denominator else None
    out = {"numerator": numerator, "denominator": denominator,
           "rate": rate,
           "rate_percent": round(100 * rate, 2) if rate is not None else None}
    if threshold is not None:
        out["threshold"] = threshold
        out["pass"] = (None if rate is None else
                       rate <= threshold if pass_if == "le" else rate >= threshold)
    return out


def _provenance(records, records_sha256, chunks_source):
    def distinct(key):
        return sorted({str(r[key]) for r in records if r.get(key) is not None})
    prov = {
        "records_sha256": records_sha256,
        "chunks_source": chunks_source,
        "models": distinct("model"),
        "revisions": distinct("revision"),
        "prompt_sha256": distinct("prompt_sha256"),
        "chunk_sha256_values": len(distinct("chunk_sha256")),
        "http_statuses": distinct("http_status"),
        "records_with_started_utc": sum(1 for r in records if r.get("started_utc")),
        "reported_rev1": REPORTED_REV1,
        "note": ("Provenance is whatever the records file itself records. "
                 "The rev1 records are not local, so this file is not "
                 "verified as rev1 by this analysis."),
    }
    missing = [k for k in ("models", "revisions", "prompt_sha256")
               if not prov[k]]
    if prov["records_with_started_utc"] == 0:
        missing.append("started_utc")
    prov["provenance_missing"] = missing
    return prov


def analyse_from_records(records_path, source_path, chunks_path=None,
                         l_max=500, max_findings=10):
    """Analyse saved pilot records against their source text. Offline only.

    records_path: pilot-records.jsonl as written by the pilot runner.
    source_path: the source document the chunks were cut from.
    chunks_path: optional approved chunk-list JSON (verified against the
        source, fail-closed); without it, chunks are regenerated with the
        same 4000/800 snap rule and that fact is recorded in provenance.
    Valid claims feed the existing structure/pair/verify/pathway pipeline.
    """
    doc = ingest(source_path)
    if chunks_path:
        chunks = load_chunks(chunks_path, doc)
        chunks_source = f"approved chunk list: {chunks_path}"
    else:
        chunks = chunk_document(doc)
        chunks_source = ("regenerated locally with the 4000/800 snap rule "
                         "(no approved chunk list supplied)")
    by_id = {c["id"]: c for c in chunks}
    records, records_sha = load_records(records_path)

    occurrences, unsupported = [], []
    prepared_by_chunk = {}  # normalised-chunk cache (validator.prepare_chunk)
    valid_calls = empty_calls = 0
    invalid_call_reasons = Counter()
    claims = []
    for idx, rec in enumerate(records):
        cid = rec.get("chunk_id")
        try:
            quotes = parse_record_quotes(rec)
            if cid not in by_id:
                raise ValueError(f"unknown chunk_id {cid!r}")
            chunk = by_id[cid]
            # Cross-check any span the record itself claims for its chunk.
            if rec.get("chunk_start") is not None and (
                    rec["chunk_start"] != chunk["start"]
                    or rec.get("chunk_end") != chunk["end"]):
                raise ValueError(
                    f"record chunk span [{rec.get('chunk_start')},"
                    f"{rec.get('chunk_end')}) does not match chunk {cid} "
                    f"[{chunk['start']},{chunk['end']})")
        except Exception as exc:  # invalid call: counted, never repaired
            invalid_call_reasons[str(exc)] += 1
            continue
        valid_calls += 1
        if not quotes:
            empty_calls += 1
        chunk_text = doc.text[chunk["start"]:chunk["end"]]
        if cid not in prepared_by_chunk:
            prepared_by_chunk[cid] = prepare_chunk(chunk_text)
        for q in quotes:
            v = validate_occurrence(chunk_text, q, l_max=l_max,
                                    chunk_start=chunk["start"],
                                    prepared=prepared_by_chunk[cid])
            occ = {"chunk_id": cid, "record_index": idx, "quote": q,
                   "valid": v.valid, "failures": list(v.failures),
                   "evidence_valid": v.evidence_valid,
                   "evidence_failures": list(v.evidence_failures),
                   "qualifications": list(v.qualifications),
                   "cls": v.cls, "start": v.start, "end": v.end,
                   "norm_len": v.norm_len}
            occurrences.append(occ)
            if "unsupported" in v.failures:
                unsupported.append({**occ,
                                    **classify_unsupported(q, chunk_text)})
            # M0/G3/G4 below stay verbatim measurements; only
            # evidence-valid quotes (not TOC/heading/furniture/
            # garbled, qualification preserved) become claims.
            if v.evidence_valid:
                claims.append(structure(f"C{len(claims) + 1:04d}", doc, chunk, v))

    # De-duplicate valid claims by span before pairing (pilot repeats chunks).
    seen, deduped = set(), []
    for c in claims:
        key = (c.doc_id, c.start, c.end)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(c)
    claims = deduped
    claim_by_id = {c.claim_id: c for c in claims}
    candidates = []
    for pair in pair_candidates(claims):
        f = verify_pair(claim_by_id[pair["a"]], claim_by_id[pair["b"]], pair)
        if f["label"] != "unsupported":
            f["pathway"] = build_pathway(f)
            candidates.append(f)
    rank = {"demonstrated": 0, "conditional": 1}
    candidates.sort(key=lambda f: (rank[f["label"]], -f["score"]))
    candidates = candidates[:max_findings]

    total = len(occurrences)
    n_valid = sum(o["valid"] for o in occurrences)
    n_uns = sum("unsupported" in o["failures"] for o in occurrences)
    n_g4 = sum(1 for o in occurrences
               if {"ambiguous", "over_length", "non_contiguous"}
               & set(o["failures"]))
    breakdown = {}
    cat_counts = Counter(u["category"] for u in unsupported)
    for cat in UNSUPPORTED_CATEGORIES:
        breakdown[cat] = {
            "count": cat_counts.get(cat, 0),
            "share_of_unsupported": (round(cat_counts.get(cat, 0) / n_uns, 4)
                                     if n_uns else None),
            "share_of_raw_occurrences": (round(cat_counts.get(cat, 0) / total, 4)
                                         if total else None),
        }
    g3 = _rate(n_uns, total, threshold=0.05, pass_if="le")
    limitations = list(RECORDS_LIMITATIONS)
    if g3["pass"] is False:
        limitations.insert(1,
            f"THIS RECORDS FILE ALSO FAILS G3 on engine-validator "
            f"recomputation: unsupported {g3['rate_percent']}% "
            f"({n_uns}/{total}) > 5% threshold. See unsupported_breakdown "
            "for the triage categories; do not present this extraction as "
            "gate-passing.")
    extraction = {
        "method": ("saved pilot records re-validated offline against chunk "
                   "text with the engine validator; no model call made"),
        "records_file": str(records_path),
        "provenance": _provenance(records, records_sha, chunks_source),
        "calls_attempted": len(records),
        "valid_calls": valid_calls,
        "empty_calls": empty_calls,
        "invalid_call_reasons": dict(invalid_call_reasons),
        "raw_occurrences": total,
        "valid_occurrences": n_valid,
        "evidence_valid_occurrences":
            sum(o["evidence_valid"] for o in occurrences),
        "M0": _rate(n_valid, total),
        "G3_unsupported": g3,
        "G4_union": _rate(n_g4, total, threshold=0.10, pass_if="le"),
        "G4_components": {
            k: _rate(sum(k in o["failures"] for o in occurrences), total)
            for k in ("ambiguous", "over_length", "non_contiguous")},
        "G5_call_validity": _rate(valid_calls, len(records),
                                  threshold=0.95, pass_if="ge"),
        "unsupported_breakdown": breakdown,
        "note": ("M0/G3/G4/G5 recomputed with the engine validator on the "
                 "supplied records (see limitations: reported rev1 was "
                 "M0 93.94%, G3 6.06% FAIL >5%, G4 1.04%, G5 98.33% "
                 "59/60, cap 120/200 after rev1, cumulative 198/200; rev1 records are not local)."),
    }
    return {
        "demo_label": "pilot-records extraction (saved records, offline "
                      "re-validation), heuristic pairing",
        "limitations": limitations,
        "documents": [doc.provenance()],
        "chunks": len(chunks),
        "extraction": extraction,
        "occurrences": occurrences,
        "unsupported_quotes": unsupported,
        "claims": [c.to_dict() for c in claims],
        "candidate_pairs": candidates,
        "findings": candidates,
    }
