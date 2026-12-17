# HorizonSeed phases 2–5 — fresh offline labelled validation protocol

Status: **pre-registered before any fresh fixture is generated or labelled and
before any evaluation run on fresh material.** This file is written first and
hashed (`PROTOCOL.sha256`, created immediately after this file) before
`generate_fixtures.py` is written or run, before classification sentences are
labelled, and before `run_validation_fresh.py` exists or is executed.
Thresholds below are fixed at that point and are not revised to fit results.
Any later amendment must be appended with date and reason, preserving this
original text.

Date: 2026-12-17. Scope: local, offline, deterministic. **No model calls.**
IR2023 is excluded entirely: not read, not used for fixtures, not tuned on
(held-out designation unresolved). The NDS canonical text
(`data/nds_canonical_text.txt`) is used for real-sentence background,
classification sentences, and the unadjudicated-candidate burden check; it is
a development/demo corpus the engine has already been exercised on, **not** a
held-out corpus, so nothing here estimates generalisation to unseen real
documents. These thresholds are prototype bars for this heuristic engine;
they are not Stage 1 pilot gates (M0/G3/G4/G5) and no number here may be
quoted against those gates.

## Why a fresh set, and what "fresh" does and does not mean

The existing `validation/` set was used to find and fix engine bugs; its
post-fix 12/12 thresholds are in-sample regression checks and its pre-fix run
(10/12) is that set's headline. This set exists to estimate the **current**
engine on material that played no part in those fixes: new sentence phrasings,
new topics (including topics outside the engine's specific-topic vocabulary),
new background templates, multi-pair documents, and a classification pool
disjoint from the old pool.

Honesty limits, stated in advance:

- The fixture author has read the engine source (`claims.py`, `pairing.py`,
  `verification.py`, `extraction.py`, `pipeline.py`) and the old
  `validation/RESULTS.md` before writing this protocol — necessary to define
  the ranking-score audit — so this set is fresh with respect to sentences,
  labels and thresholds, **not** blind with respect to engine design. Recall
  on authored tensions remains an upper bound for naturally phrased tensions.
- Authored sentences deliberately mix phrasings that use the engine's
  documented cue vocabulary with natural synonyms outside it (e.g. shortfall,
  backlog, rationed, overstretched). Which is which is not recorded per
  sentence; failures are reported by type/stratum, not explained away.
- **Run-once rule.** The evaluation is run exactly once to produce
  `results.json`/`RESULTS.md`, and that single run is the headline. No engine
  code is edited in this task, whatever the results; defects are reported,
  not fixed, so there is no post-fix number and no in-sample claim. If the
  harness itself crashes before producing results, the harness (never the
  fixtures, labels, thresholds or engine) may be fixed and re-run, with the
  crash disclosed in `RESULTS.md`. Deterministic regeneration of
  `fixtures.json` for a byte-for-byte integrity check is allowed and is not
  a re-evaluation.
- The generator may use only chunking, sentence splitting and normalisation
  (`chunk_document`, `split_sentences`, `normalise`/`normalised_length`) for
  eligibility asserts. It must not call `classify`, `extract_offline`,
  `pair_candidates` or `verify_pair`, so no engine behaviour on fresh
  sentences is observed before the single run. Real-NDS classification
  sentences are hand-labelled after generation and before the run.

## Fixture design (deterministic generator, seed 1357911)

`generate_fixtures.py` (seed `1357911`, `random.Random(seed)` only, sorted
JSON output) writes `fixtures.json` with full document texts, planted pairs,
control pairs, distractors, and the classification pool. Re-running it must
reproduce `fixtures.json` byte-for-byte.

Novelty check: the generator reads the old `validation/fixtures.json` **only**
to build an exclusion set (old authored planted/control/distractor quotes and
old classification-pool texts) and asserts that no fresh authored sentence is
a verbatim (normalised) repeat of an old one, and that fresh real-NDS
classification/background sentences exclude the old classification pool. Old
fixtures are not otherwise used.

- **32 planted documents, 48 planted pairs:** 20 single-pair documents,
  8 documents with 2 planted pairs, 4 documents with 3 planted pairs.
  Multi-pair documents stress the greedy one-pair-per-claim cap and make
  ranking precision@top non-trivial (the old set had one pair per document).
  Six planted tension types, 8 pairs each: `numeric_quantitative` (numeric
  target above a same-unit stated limit; units vary), `dependency`
  (independence/domestic aim vs external-dependency constraint),
  `instrument_vs_constraint`, `commitment_vs_commitment` (opposite
  polarity), `target_vs_constraint_timeline` (dated target vs
  cannot-before constraint, no numeric proof), `commitment_vs_constraint`.
- **Topic strata:** within each planted type, 4 pairs use topics inside the
  engine's specific-topic vocabulary (semiconductors, energy, workforce,
  supply chain, procurement) with fresh phrasings, and 4 use novel topics
  outside it (e.g. shipbuilding, munitions stockpiles, space launch,
  military housing, water infrastructure, rail freight, cyber operations,
  medical logistics). Headline denominators include both strata; results are
  also broken down by stratum. Novel-topic pairs can still pair via the
  numeric or dependency routes; where they cannot, that is a measured
  generalisation failure, not an exclusion.
- **Background strata:** half the planted documents and half the control
  documents use newly authored synthetic background templates; half use
  background assembled from real NDS sentences (70–300 chars, excluding the
  old classification pool).
- **12 clean control documents,** no planted positive, one hard-negative
  control pair each, six types × 2: `compatible_numeric` (target at or below
  a same-unit stated limit), `feasible_timeline` (capacity/constraint clears
  before the target date), `aligned_instrument_target`,
  `historical_constraint_resolved` (past shortage stated as since closed,
  plus a present commitment), `agreeing_commitments` (same-topic commitments
  of the same polarity), `unrelated_topic_pair` (target and constraint on
  different topics). Expected outcome: no verified candidate from the control
  pair.
- **Distractors:** 6 per document in fixed roles (historical/context,
  third-party capability, unrelated-topic constraint, aligned instrument,
  assumption/forecast, context statistic), freshly phrased, giving
  pairing/verification opportunities to produce false candidates and to steal
  greedy pairing slots from planted pairs.
- **Cross-chunk placement:** each planted/control pair's first member is
  placed early in the document and its partner late, such that **no single
  chunk** (engine chunking, size 4000, overlap 800) contains both members.
  Verified in the generator against `chunk_document` and recorded per pair;
  generation fails loudly rather than emitting a pair that shares a chunk.
  In multi-pair documents the early members are staggered early and the late
  members staggered late, each pair individually cross-chunk.

### Pre-registered eligibility, length, containment rules

A planted/control/distractor sentence is eligible iff all of the following
hold, and the generator asserts each one:

- normalised length (engine `normalised_length`) between 40 and 500 code
  points inclusive (`l_max=500`);
- exactly one normalised occurrence in its document;
- sentence-boundary aligned: recovered verbatim by `split_sentences` on the
  whole document;
- fully contained in at least one chunk, i.e. not split by a chunk boundary;
- its pair partner shares no containing chunk with it;
- document length between 7,000 and 13,000 characters;
- not a verbatim repeat of any old authored sentence (novelty check above).

No other exclusion is permitted after generation. Pairs the extractor misses,
the classifier mislabels, pairing does not select, or verification labels
`unsupported` stay in every denominator. Eligibility does not require the
classifier to agree with the design kind — disagreement is a measured
failure. Intended kind/topic are recorded as design labels only.

## Classification set: composition and labelling rules

72 sentences: 36 real NDS sentences sampled deterministically by the
generator (seeded sample of `split_sentences` output, length 40–300
characters, deduplicated, old classification pool excluded, no classifier
output consulted) and 36 authored synthetic sentences (6 per kind by design)
in fresh domains (health, housing, transport, climate, education, space,
agriculture, water). Labels are written by hand in
`classification_labels.json` after the pool is generated and before the
single run, applying these rules to the sentence's main predicate (same
rules as the old protocol, for comparability):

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
single annotator, same author as the fixtures, not blind to engine design;
synthetic sentences authored to the same rules. Accuracy is an upper-bound
diagnostic, not an unbiased estimate.

## Questions and metric definitions (all rates reported with denominators)

The harness mirrors the pipeline per document: chunk → `extract_offline`
(`l_max=500`, per-chunk cap 12) → `validate_occurrence` → `structure` →
deduplicate claims by `(doc_id, start, end)` → `pair_candidates` →
`verify_pair`. Raw vs deduplicated claim counts are reported (duplicate
claims from overlapping chunks). Predicted positive = a selected pair whose
`verify_pair` label is `conditional` or `demonstrated`. True positive = a
predicted pair whose unordered normalised quote pair equals a planted pair
in that document.

1. **Extractor quote validity (by construction).** `valid / selected` over
   every raw sentence occurrence selected from fixture documents, and
   separately from the full NDS text, plus failure-flag counts. The
   extractor copies source sentences; this checks plumbing, not extraction
   quality and not any model.
2. **Plant extraction recall.** Planted members extracted / all planted
   members; pairs with both members extracted / all planted pairs; broken
   down by background stratum and topic stratum. The per-chunk 12-quote cap
   is part of the system under test; cap failures count against recall.
3. **Pairing candidate recall@k and candidates/doc.** Recall@k for
   k ∈ {1, 3, 5, 10, 50}: planted pairs present in
   `pair_candidates(claims, max_pairs=k)` / all planted pairs (end-to-end)
   and / planted pairs with both members extracted (conditional). Note
   `pair_candidates` returns a greedy selection (each claim in at most one
   pair), so recall@k is post-greedy recall, not recall of the underlying
   scored list, which the engine does not expose. Candidates/doc = selected
   pairs (`max_pairs=50`) per document: mean, median, max for planted,
   control and all documents.
4. **Verification precision/recall + controls.** At `max_pairs=50`:
   precision = TP / predicted positives across all fixture documents
   (planted + controls); recall = TP / planted pairs; by planted type and
   topic stratum; label split (demonstrated vs conditional). Controls:
   control documents containing ≥1 verified candidate / 12, and control
   pairs themselves verified / 12. Diagnostics (not headline): direct
   `verify_pair` on each gold pair with both members extracted — planted
   pairs and control pairs — with a constructed pair dict
   (`score=0`, `shared_topics` = shared specific topics), giving a
   verification-only confusion (sensitivity on planted, specificity on
   controls) that separates verification failure from pairing failure; the
   constructed dict is disclosed because the engine does not expose pair
   construction for arbitrary claim pairs.
5. **Ranking precision@top and ranking-score audit.** Ranking is the
   pipeline's: verified candidates sorted by (label rank: demonstrated
   before conditional, then descending pairing score; ties keep
   `pair_candidates` order, which is descending score then claim-id order),
   truncated at the pipeline default `max_findings=10`.
   - Precision@k for k ∈ {1, 3, 5, 10}, pooled over all fixture documents:
     TP among the top-k returned candidates / candidates returned in the
     top-k (documents returning fewer than k contribute only what they
     return; documents returning zero are counted and reported separately,
     so empty slots neither inflate nor deflate precision — coverage is
     carried by the recall metrics). Also: mean reciprocal rank of the
     first TP in planted documents (0 if none), and the rank distribution
     of planted pairs that are returned.
   - End-to-end pipeline recall: planted pairs present in
     `analyse_documents` findings at the default `max_findings=10` / all
     planted pairs, run per document through the actual pipeline (not the
     harness mirror).
   - **Score audit.** The pairing score under audit is, from `pairing.py`:
     `2·|shared specific topics| + 4·numeric_tension + 3·dependency_tension
     + 1·opposite polarity + 1·cross-document` (the cross-document term
     cannot fire in single-document runs and is noted as unaudited here).
     Pre-registered audit questions: (a) score distribution of TP vs FP
     verified candidates (mean/median/range) and precision by score value —
     is precision monotone in score? (b) within-document inversions: FP
     candidates ranked above TP candidates in the same document, as a count
     and as a fraction of all within-document FP–TP pairs; (c) counterfactual
     precision@k under score-only ordering (label rank removed) computed
     from the same candidate set — diagnostic only, no tuning claim;
     (d) tie frequency among verified candidates and whether ties at the
     top-1/top-3 boundary are broken by claim-id (extraction) order rather
     than by any relevance signal. The score is a heuristic ordering key,
     not a calibrated probability; the audit reports whether it behaves
     like one on this set.
6. **NDS real text — unadjudicated candidate burden (not a false-positive
   rate).** The full NDS canonical text through the actual pipeline
   (`analyse_documents`, default settings). NDS has **no analyst labels**,
   so no candidate can be called a true or false positive. Reported:
   chunks, selected sentences, deduplicated claims, claim-kind counts,
   verified candidates returned, verified candidates per 100 deduplicated
   claims, label/type breakdown, and the candidate quotes for later analyst
   adjudication.
7. **Claim-kind classification accuracy.** `classify()` on the 72 labelled
   sentences: overall, unambiguous subset, real vs synthetic, confusion
   matrix, per-kind precision/recall with denominators.

## Pre-registered thresholds (prototype bars, fixed before running)

Bars are set for a fresh, harder set (novel topics, synonym phrasings,
multi-pair documents) and are deliberately not copied from the old set's
in-sample post-fix numbers. Missing a threshold is a finding to report, not
a reason to move the threshold, drop fixtures, relabel, or edit the engine.

| Metric | Threshold |
|---|---|
| Extractor quote validity, fixture docs (by construction) | ≥ 0.95 |
| Plant extraction, both members, all planted pairs | ≥ 0.75 |
| Pairing recall@10, conditional on both extracted | ≥ 0.60 |
| Pairing recall@50, conditional on both extracted | ≥ 0.70 |
| Candidates/doc, mean selected pairs, all fixture docs | ≤ 6.0 |
| Verification precision (planted + controls) | ≥ 0.60 |
| Verification recall, end-to-end vs planted pairs | ≥ 0.50 |
| Clean control docs containing ≥1 verified candidate | ≤ 3 / 12 |
| Ranking precision@1 (pooled) | ≥ 0.50 |
| Ranking precision@3 (pooled) | ≥ 0.50 |
| Pipeline end-to-end findings recall@10 (default max_findings) | ≥ 0.50 |
| NDS verified candidates per 100 deduplicated claims (burden only) | ≤ 10 |
| Classification accuracy, all 72 | ≥ 0.65 |
| Classification recall, constraint kind | ≥ 0.60 |

## Limitations stated in advance

- Authored tensions, single annotator, author not blind to engine design
  (above): every recall/accuracy number is an upper bound for naturally
  occurring, differently phrased material in unseen documents.
- Background sentences repeat across documents (synthetic templates; sampled
  NDS sentences); documents are not independent samples. NDS-background
  documents measure behaviour against real rhetoric as noise, not
  performance on real documents.
- One control pair per control document and authored distractors mean the
  false-positive opportunities are designed, not sampled from a real
  candidate stream; precision is precision against this design.
- Ranking precision@k excludes empty slots (definition above); read it
  together with recall and the zero-candidate document count.
- NDS candidates are unadjudicated; NDS is a development corpus. A low
  burden can mean under-detection, not absence of tensions.
- Context numbers from other tracks (old `validation/` pre-/post-fix, the
  Stage 1 fixture model run, the pilot rev1 G3 failure) are cited in
  `RESULTS.md` only as labelled context provided to this task; they are not
  re-measured here and no number here is comparable to pilot gates.

## Commands

```
python3 validation_fresh/generate_fixtures.py     # writes fixtures.json
python3 validation_fresh/run_validation_fresh.py  # writes results.json, RESULTS.md (run once)
python3 -m pytest tests_engine/test_validation_fresh.py -q
```

## Engine state at pre-registration (sha256, for no-edit verification)

The runner records the same hashes at run time; any difference means the
engine changed between protocol and run and must be disclosed.
```
3391baf78f8ce169a4c0eca98d787f9c61c1de00afdeb3f4550eb5cd019f41cf  horizonseed_engine/claims.py
b8756d3fd7d89339a4158696e3496f90bcccf45e76002f1c7c5d70baadbade9a  horizonseed_engine/pairing.py
75652d691d5a9542cb87db1281ba85e7942f081308e507b85a87aaf01a5df65a  horizonseed_engine/verification.py
6ceea4e3b244ce5c9e621032e8639b8a830ac51753871fea6dd4be3de16dbe8e  horizonseed_engine/extraction.py
76ca49d1ae7d1e8484b3916df826316833db1dcd45ea5bec0aacf1e5f566f1b0  horizonseed_engine/pipeline.py
0d9758cf1a8749c762475c690414fa10245b84df487940127c317d89ee98e0c2  horizonseed_engine/ingestion.py
4e34c60b0978b5523708b4670a6ce3f3e55e60dff21308108ded239d4ce4c82e  horizonseed_engine/validator.py
0a9e74591541b6bf478ae5e361e93c2c2610edf433af5c4f97ca2f06fea34923  horizonseed_engine/registries.py
```
