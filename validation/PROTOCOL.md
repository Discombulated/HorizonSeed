# HorizonSeed engine — offline labelled validation protocol

Status: **pre-registered before any evaluation run in this task.** This file is
written and hashed (`PROTOCOL.sha256`, created immediately after this file)
before the fixture generator is run, before any classification sentence is
labelled, and before `run_validation.py` is executed. Thresholds below are
fixed at that point and are not revised to fit results. Any later amendment
must be appended with date and reason, preserving this original text.

Date: 2026-12-17. Scope: local, offline, deterministic. **No model calls.**
IR2023 is excluded entirely: it is not read, not used for fixtures, and not
tuned on (held-out designation unresolved). The NDS canonical text
(`data/nds_canonical_text.txt`) is used for real-sentence background,
classification sentences, and the unadjudicated-candidate check; it is a
development/demo corpus the engine has already been exercised on, **not** a
held-out corpus, so nothing here estimates generalisation to unseen
documents. These thresholds are prototype bars for this heuristic engine;
they are not Stage 1 pilot gates (M0/G3/G4/G5) and no number here may be
quoted against those gates.

## Questions and metric definitions (all rates reported with denominators)

1. **Offline extractor quote validity.** Over every raw sentence occurrence
   selected by `extract_offline` from every chunk of the fixture documents
   (and, separately, of the full NDS text): `valid / selected`, where valid
   is `validate_occurrence(...).valid` at `l_max=500`, plus failure-flag
   counts. The extractor copies source sentences, so acceptance is
   **by construction**; this checks validator/extractor plumbing (duplicate
   sentences in a chunk can still be `ambiguous`), not extraction quality
   and not any model.
2. **Plant extraction recall.** Fraction of planted sentences extracted at
   least once from at least one chunk, and fraction of planted pairs with
   both members extracted. Denominator: all eligible planted
   sentences/pairs. The extractor's per-chunk cap (`max_quotes=12`) is part
   of the system under test; cap failures count against recall, they are
   not excluded.
3. **Pairing candidate recall@k and candidates/doc.** Pairing runs per
   document on claims deduplicated by `(doc_id, start, end)` (see
   Limitations: the pipeline itself does not deduplicate overlapping-chunk
   duplicates; the duplicate count is reported). Recall@k for
   k ∈ {1, 5, 10, 50} is `planted pairs present in pair_candidates(claims,
   max_pairs=k) / planted pairs`, reported both end-to-end (denominator:
   all planted pairs) and conditional on both members having been
   extracted. Note `pair_candidates` returns a greedy selection (each claim
   in at most one pair), so recall@k is post-greedy recall, not recall of
   the underlying scored list, which the engine does not expose.
   Candidates/doc = selected pairs per fixture document (mean, median,
   max), planted and control documents separately and combined.
4. **Verification precision/recall.** Predicted positive = a selected pair
   (`max_pairs=50`) whose `verify_pair` label is `conditional` or
   `demonstrated`. True positive = predicted pair that is a planted pair
   (unordered quote pair). Precision = TP / predicted positives across all
   fixture documents (planted + clean controls); recall = TP / planted
   pairs. Reported overall and by planted-pair type, with the label split
   (demonstrated vs conditional). Diagnostics, not headline metrics:
   (a) verification label when `verify_pair` is applied directly to each
   extracted planted pair, separating verification failure from pairing
   failure; (b) verified candidates arising in clean control documents.
5. **NDS real text — unadjudicated candidate burden (not a false-positive
   rate).** The full NDS canonical text is run through chunking,
   extraction, validation, structuring, deduplication, pairing and
   verification. NDS has **no analyst labels**, so no candidate can be
   called a true or false positive. Reported instead: selected and
   verified candidates for the document, verified candidates per 100
   deduplicated claims, label/type breakdown, and the candidate quotes
   themselves for later analyst adjudication. Any "false positives on
   NDS" phrasing elsewhere must carry this caveat.
6. **Claim-kind classification accuracy.** `classify()` accuracy on a
   hand-labelled set of ≥60 sentences (composition and labelling rules
   below): overall accuracy, accuracy on the unambiguous subset, confusion
   matrix, and per-kind precision/recall with denominators. Kinds:
   constraint, target, instrument, commitment, assumption, context.

## Fixture design (deterministic generator, seed 20261217)

`generate_fixtures.py` (seed `20261217`, `random.Random(seed)` only, sorted
JSON output) writes `fixtures.json` containing full document texts, planted
pairs, control pairs, distractors, and the real-sentence classification
pool. Re-running it must reproduce `fixtures.json` byte-for-byte.

- **30 planted documents** (15 synthetic NDS-like background, 15 background
  assembled from real NDS sentences), one planted pair each, cycling five
  planted tension types (6 documents each, 3 per background stratum):
  `numeric_quantitative` (numeric target above a same-unit stated limit),
  `dependency` (independence/domestic aim vs external-dependency
  constraint), `instrument_vs_constraint`, `commitment_vs_commitment`
  (opposite polarity), `target_vs_constraint_timeline` (dated target vs
  cannot-before constraint, no numeric proof). Planted sentences are
  authored templates with seeded slot variation (topic, numbers, years,
  programme names); intended kind/topics are recorded as design labels.
  Eligibility does **not** require the classifier to agree with the design
  label — disagreement is a measured failure, not an exclusion.
- **10 clean control documents** (5 per stratum), no planted positive,
  each with one hard-negative pair cycling five types (2 each):
  `compatible_numeric` (target at or below a same-unit stated limit),
  `aligned_instrument_target`, `historical_context_plus_commitment`,
  `capability_plus_target`, `unrelated_topics_target_constraint`.
  Expected outcome: no verified candidate from the control pair.
- **Distractors:** 5 per document in fixed roles (historical/context,
  third-party capability, unrelated-topic constraint, aligned instrument,
  assumption), giving pairing/verification opportunities to produce false
  candidates and to steal greedy pairing slots from planted pairs.
- **Chunk-boundary placement:** the first planted/control sentence is
  placed early in the document and its partner late, such that **no single
  chunk** (engine chunking, size 4000, overlap 800) contains both. This is
  verified in the generator against `chunk_document` and recorded per pair
  (chunk-id sets for each member); generation fails loudly rather than
  emitting a pair that shares a chunk.

### Pre-registered eligibility, length, containment rules

A planted/control sentence is eligible iff all of the following hold, and
the generator asserts each one:

- normalised length (engine `normalised_length`) between 40 and 500 code
  points inclusive (`l_max=500`);
- exactly one normalised occurrence in its document (no duplicate sentence
  that would make validation `ambiguous` by construction);
- sentence-boundary aligned: preceded and followed by whitespace or
  document edge, and recovered verbatim by `split_sentences` on the whole
  document;
- fully contained in at least one chunk (`chunk.start <= start` and
  `end <= chunk.end`), i.e. not split by a chunk boundary;
- its partner shares no containing chunk with it (above);
- document length between 6,000 and 12,000 characters.

No other exclusion is permitted after generation. In particular, pairs the
extractor misses, the classifier mislabels, pairing does not select, or
verification labels `unsupported` stay in every denominator above.

## Classification set: composition and labelling rules

72 sentences: 36 real NDS sentences sampled deterministically by the
generator (seeded sample of `split_sentences` output with length
40–300 characters, deduplicated, no classifier output consulted) and 36
authored synthetic NDS-like sentences (6 per kind by design). Labels are
written by hand in `classification_labels.json` **after** the pool is
generated and **before** `classify()` is run on any pool sentence, applying
these rules to the sentence's main predicate:

- **constraint** — states a present limitation, shortage, cap, dependency
  or inability bearing on action, even if it mentions a future date.
- **target** — states a desired end-state or numeric/dated goal, even if
  phrased with "will".
- **instrument** — states a means: programme, funding, procurement,
  building, policy action taken to achieve something.
- **commitment** — pledge, obligation or resolve ("will/must/shall…")
  without a numeric/dated goal and without a specified means.
- **assumption** — forecast, expectation or projection about the future.
- **context** — description, history, criticism of predecessors, or
  third-party capability, imposing no present limitation or commitment.

Ties are resolved by the main predicate; sentences where two readings are
genuinely defensible are labelled with the better reading and flagged
`ambiguous: true` (accuracy reported with and without them). Known bias:
the labeller is the fixture author, single-annotator, no inter-annotator
agreement; synthetic sentences were authored to the same rules. Accuracy
is therefore an upper-bound diagnostic, not an unbiased estimate.

## Pre-registered thresholds (prototype bars, fixed before running)

| Metric | Threshold |
|---|---|
| Extractor quote validity, fixture docs (by construction) | ≥ 0.95 |
| Plant extraction recall, both members, synthetic background | ≥ 0.80 |
| Plant extraction recall, both members, real-NDS background | ≥ 0.50 |
| Pairing recall@10, conditional on both extracted | ≥ 0.70 |
| Pairing recall@50, conditional on both extracted | ≥ 0.80 |
| Candidates/doc, mean selected pairs, all fixture docs | ≤ 5.0 |
| Verification precision (planted + controls) | ≥ 0.60 |
| Verification recall, end-to-end vs planted pairs | ≥ 0.60 |
| Clean control docs containing ≥1 verified candidate | ≤ 2 / 10 |
| NDS verified candidates per 100 deduplicated claims (burden only) | ≤ 10 |
| Classification accuracy, all 72 | ≥ 0.70 |
| Classification recall, constraint kind | ≥ 0.70 |

Missing a threshold is a finding to report, not a reason to move the
threshold, drop fixtures, or relabel.

## Bug-fix policy

If evaluation exposes a clear engine bug in `claims.py`, `pairing.py`,
`verification.py` or `validator.py` — a defect against the module's own
documented behaviour (e.g. unit/polarity handling, a label the quotes do
not support) — it may be fixed with a minimal, general change (never a
fixture-specific special case), plus a regression test in
`tests_engine/test_validation.py`. Procedure: first full run is preserved
as `results_pre_fix.json`; fixes are then applied; the evaluation is
re-run unchanged (same fixtures, labels, thresholds); `RESULTS.md` reports
pre- and post-fix numbers. Lexicon-coverage misses in classification are
findings, not automatically bugs: if a fix touches classification
behaviour, post-fix classification accuracy is labelled in-sample and the
pre-fix number remains the headline. No other engine files are touched;
in particular not `tools/hs3_stage1_pilot*`, `docs/hs3-stage1-pilot`,
`horizonseed_engine/server.py`, `Dockerfile`, or `ENGINE_README.md`.

## Limitations stated in advance

- Planted tensions are authored to the engine's stated candidate types;
  recall on them is an upper bound on recall for naturally occurring,
  differently phrased tensions. Exploratory probe types the engine does
  not claim (e.g. assumption-vs-target) are excluded from denominators.
- One planted pair per document and each claim in at most one planted pair
  means the greedy one-pair-per-claim cap is barely stressed.
- Background sentences (synthetic templates; real NDS sentences) repeat
  across documents; documents are not independent samples.
- The harness deduplicates claims by `(doc_id, start, end)` before
  pairing because overlapping chunks otherwise duplicate claims; the raw
  duplicate count is reported as a pipeline finding. Headline pairing /
  verification numbers are for the deduplicated claim set.
- Single-annotator labels, same author as fixtures (above).
- NDS candidates are unadjudicated (above); NDS is a development corpus.

## Commands

```
python3 validation/generate_fixtures.py        # writes fixtures.json
python3 validation/run_validation.py           # writes results.json, RESULTS.md
python3 -m pytest tests_engine/test_validation.py -q
```
