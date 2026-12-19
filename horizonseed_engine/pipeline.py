"""Offline demo pipeline: ingest -> chunk -> select sentences -> validate ->
structure -> pair candidates -> label -> evidence-only pathway.

This is a prototype of the output format. The extractor copies sentences
from the source, so validator acceptance is by construction: it is not a
model result, not a Stage 1 pilot result, and must never be quoted against
pilot gates (M0/G3/G4/G5). The Stage 1 pilot HAS run (revision 1: M0 93.94%,
G5 98.33% 59/60, G3 unsupported 6.06% FAIL against <=5%, G4 1.04%, cap used
120/200 after rev1, cumulative 198/200; rev1 records are not local) -- that is a separate, real extraction
result, analysed via records.analyse_from_records on saved records, and it
does not retroactively validate this offline demo. This engine is separate
from the pilot track and its pinned validator.
"""
from .ingestion import ingest, chunk_document
from .extraction import extract_offline
from .validator import prepare_chunk, validate_occurrence
from .claims import structure
from .pairing import pair_candidates
from .verification import verify_pair
from .pathway import build_pathway
from .precedent import search_precedents

LIMITATIONS = [
 "DEMO ONLY: offline deterministic sentence selector + heuristic pairing. "
 "Prototype of the output format, not evidence HorizonSeed finds contradictions.",
 "Sentence-selector acceptance is by construction (sentences are copied from "
 "the source). It is not a model result and not a Stage 1 pilot result. The "
 "Stage 1 pilot HAS run (revision 1) and its G3 gate FAILED; the reported "
 "figures live in ENGINE_README.md limitations (rev1 records are not on this "
 "machine) and are deliberately not headlined here. Do not quote any "
 "offline-demo rate against pilot gates, and never quote pilot M0/G5 "
 "without the G3 failure.",
 "Candidate pairs are heuristic proposals for analyst review. Conditional "
 "does not mean a contradiction was found.",
 "Classification, topics, subject-overlap pairing and verification are "
 "heuristics checked only on synthetic planted fixtures "
 "(validation/RESULTS.md; post-fix numbers there are in-sample). A fresh "
 "held-out set then found pairing recall@50 conditional 16/40 (novel topics "
 "3/21) and classification 57/72; validation v2 then passed 13/14 "
 "thresholds but FAILED control docs (4/12 with verified, limit 3) with "
 "commitment-vs-constraint extraction 1/8. The fixes those defects "
 "motivated were then checked on v3 (12/14, pairing recall FAIL) and, "
 "after further fixes, v4 (14/14, but same template families as v3 with "
 "new subjects, synthetic classification pool, author not blind; not a "
 "real-world accuracy estimate). Analyst-labelled real-document "
 "evaluation now exists for the NDS development corpus only "
 "(eval_realdoc/: single-annotator self-labels, not blind; baseline "
 "findings precision 0/1 and recall 0/4 against analyst tensions; "
 "post-fix numbers are in-sample). That is not a generalisation "
 "estimate. Historical criticism, resolved "
 "constraints and third-party capability are excluded as context, but "
 "other misclassifications remain possible.",
 "This engine's validator is a separate reimplementation (with a provisional "
 "non_contiguous flag, option B). The pilot uses only its pinned validator; "
 "no validity number from this engine counts for the pilot.",
 "Pages are unknown where the source text has no page markers; offsets are "
 "the locator. Precedent matches are analogy only: historical cases "
 "are source-checked minimal facts, synthetic cases are labelled "
 "mechanism illustrations and are not evidence.",
 "No model call was made on the offline path. The local-model path is "
 "opt-in only (disabled by default, model scope, identity-checked) and "
 "unvalidated. "
 "Separate from PR #38; nothing here authorises dispatch or model calls.",
]

def analyse(paths, l_max=500, extractor=extract_offline, max_findings=10):
    """Analyse local files (CLI path). See analyse_documents for the core."""
    return analyse_documents([ingest(p) for p in paths], l_max=l_max,
                             extractor=extractor, max_findings=max_findings)

def analyse_documents(docs, l_max=500, extractor=extract_offline,
                      max_findings=10, extraction_mode="offline"):
    """Analyse already-ingested Documents (HTTP API path: text/PDF bytes
    submitted in memory, never server filesystem paths). Same demo
    heuristics and limitations as analyse().

    extraction_mode="model" only with an explicitly constructed
    model_extraction.ModelExtractor (identity-checked per call); the
    result then labels itself as local-model extraction, still demo /
    unvalidated, with validator rejection counts reported honestly
    (acceptance is NOT by construction on that path)."""
    if isinstance(l_max, bool) or not isinstance(l_max, int) or l_max <= 0:
        raise ValueError("l_max must be a positive int")
    if max_findings is not None and (
            isinstance(max_findings, bool)
            or not isinstance(max_findings, int) or max_findings < 0):
        raise ValueError("max_findings must be a non-negative int or None")
    docs = list(docs)
    # Same-stem files (a/report.txt, b/report.txt) must not collide:
    # dedup keys and evidence attribution are doc_id-based.
    taken, unique_docs = set(), []
    for doc in docs:
        if doc.doc_id in taken:
            from dataclasses import replace as _replace
            n = 2
            while f"{doc.doc_id}-{n}" in taken:
                n += 1
            doc = _replace(doc, doc_id=f"{doc.doc_id}-{n}")
        taken.add(doc.doc_id)
        unique_docs.append(doc)
    docs = unique_docs
    claims = []; validations = []; chunk_meta = []
    for doc in docs:
        for chunk in chunk_document(doc):
            chunk_meta.append(chunk)
            text = doc.text[chunk["start"]:chunk["end"]]
            prepared = prepare_chunk(text)
            for q in extractor(text, l_max=l_max):
                v = validate_occurrence(text, q, l_max=l_max,
                                        chunk_start=chunk["start"],
                                        prepared=prepared)
                validations.append(v)
                # Verbatim-valid is not evidence: TOC/heading/page-
                # furniture/garbled quotes and quotes that drop their
                # context qualification never become claims.
                if v.evidence_valid:
                    claims.append(structure(f"C{len(claims)+1:04d}", doc, chunk, v))
    # Dedup exact spans AND near-duplicates from chunk overlap: a claim
    # whose span is >=70% covered by a longer kept claim in the same doc
    # (truncated/fragment copies) is dropped, keeping the longest form.
    # Real-doc eval: 9/172 baseline NDS claims were such duplicates.
    seen=set(); deduped=[]
    for c in sorted(claims, key=lambda c: -(c.end - c.start)):
        key=(c.doc_id,c.start,c.end)
        if key in seen: continue
        span=max(1,c.end-c.start)
        if any(k.doc_id==c.doc_id and
               max(0,min(k.end,c.end)-max(k.start,c.start))>=0.7*span
               for k in deduped):
            continue
        seen.add(key); deduped.append(c)
    claims=sorted(deduped, key=lambda c:(c.doc_id,c.start))
    by_id = {c.claim_id: c for c in claims}
    candidates = []
    rejected_candidates = []
    for pair in pair_candidates(claims):
        f = verify_pair(by_id[pair["a"]], by_id[pair["b"]], pair)
        if f["label"] != "unsupported":
            f["pathway"] = build_pathway(f)
            # Analogy only, provenance-labelled (synthetic cases are
            # mechanism illustrations, never evidence; see precedent.py).
            f["precedents"] = search_precedents(
                f["types"], " ".join(e["quote"] for e in f["evidence"]),
                limit=2)
            candidates.append(f)
        else:
            # Audit preservation (V5): rejected pairs keep quotes, gate
            # verdicts/reasons and candidate types. Abstention is data;
            # discarding it would make specificity unmeasurable.
            rejected_candidates.append(f)
    rank = {"demonstrated": 0, "conditional": 1}
    candidates.sort(key=lambda f: (rank[f["label"]], -f["score"]))
    # Pre-truncation count recorded before the cap: top-k is not a total.
    pre_truncation_count = len(candidates)
    for i, f in enumerate(candidates, 1):
        f["rank_pre_truncation"] = i
    candidates = candidates[:max_findings]
    rejection = {k: sum(1 for v in validations if k in v.failures)
                 for k in ("unsupported", "ambiguous",
                           "over_length", "non_contiguous")}
    for k in ("table_of_contents", "heading_only", "page_furniture",
              "glued_heading", "replacement_or_garbled_glyphs",
              "context_qualification_omitted", "truncated_word"):
        rejection[k] = sum(1 for v in validations
                           if k in v.evidence_failures)
    accepted = sum(1 for v in validations if v.evidence_valid)
    verbatim_accepted = sum(1 for v in validations if v.valid)
    if extraction_mode == "model":
        demo_label = "demo, local-model extractor (opt-in), heuristic pairing"
        limitations = [
         "DEMO ONLY: opt-in local-model quote extraction + heuristic "
         "pairing. Prototype of the output format, not evidence "
         "HorizonSeed finds contradictions, and not a Stage 1 pilot "
         "result (pilot G3 FAILED; see ENGINE_README.md).",
         "Model identity was checked exactly on every call "
         "(meta.model_identity); quotes still had to pass the "
         "deterministic verbatim validator -- rejected quotes are "
         "counted in extraction.rejection_reasons, never repaired. "
         "Extraction quality on real documents is unvalidated.",
        ] + LIMITATIONS[2:]
        extraction = {
          "method": "local model verbatim-quote extraction (opt-in, "
                    "identity-checked) + deterministic validator",
          "selected_sentences": len(validations),
          "validator_accepted": accepted,
          "verbatim_accepted": verbatim_accepted,
          "note": "Validator acceptance is measured, not by "
                  "construction. Not a pilot result; do not quote "
                  "against pilot gates.",
          "rejection_reasons": rejection}
    else:
        demo_label = "demo, offline extractor, heuristic pairing"
        limitations = LIMITATIONS
        extraction = {
          "method": "offline deterministic sentence selector (copies source sentences)",
          "selected_sentences": len(validations),
          "validator_accepted_by_construction": accepted,
          "verbatim_accepted": verbatim_accepted,
          "note": "Acceptance is expected by construction. Not a model result, "
                  "not a pilot result, no rate is reported.",
          "rejection_reasons": rejection}
    return {
      "demo_label": demo_label,
      "limitations": limitations,
      "documents": [d.provenance() for d in docs],
      "chunks": len(chunk_meta),
      "extraction": extraction,
      "claims": [c.to_dict() for c in claims],
      "candidate_pairs": candidates,
      "findings": candidates,
      "finding_count": len(candidates),
      "candidate_count_pre_truncation": pre_truncation_count,
      "rejected_candidates": rejected_candidates,
      "rejected_candidate_count": len(rejected_candidates)}
