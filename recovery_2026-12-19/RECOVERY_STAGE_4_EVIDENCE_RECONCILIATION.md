# HorizonSeed Recovery Stage 4 — Evidence Reconciliation (2026-12-19)

Line 1 (worst / non-improving numbers first): No experiment in this
reconciliation establishes independent real-document discovery precision,
recall, agreement, or extraction fidelity. The strongest real-document
surfaces are: P37 G2 owner-led exploratory — 0 discoveries, 6,313/6,313
kernel findings UNKNOWN, 5,619 raw candidate tensions, independent metrics
NOT EVALUABLE; Decision D — 26 conditional, 0 demonstrated, owner
(unblinded, single reader) 0/26 genuine, n=26, Wilson 95% [0.000, 0.129],
not independent precision; Netherlands diagnostic — proven TP 0 / FP 0
(precision undefined, 0/0), analyst-queue precision@20 0/20 strict,
n=20, Wilson 95% [0.000, 0.161], single reader, n=1 document; China unseen
(n=1 document) — 0 findings, PROVEN precision NOT EVALUABLE (0/0);
Stage 1 pilot/fixtures G3 FAILED (70/1155 = 6.06%, n=1155, Wilson 95%
[0.048, 0.076]; 61/1165 = 5.24%, n=1165, Wilson 95% [0.041, 0.067];
gate ≤5%); frozen deterministic checks development target 7/18, n=18,
Wilson 95% [0.203, 0.614], in-sample, 0 PROVEN, real-text proven
precision undefined (0/0). Synthetic scores (e.g. validation_v4 14/14
thresholds, pairing 45/46) are synthetic, in-sample-family, and are not
real-document accuracy.

Line 2 (earlier false / overclaimed claims carried into this record, as
stated in the files read): blind-run claim for Progress 283 was false
(target read by parent before run; all scores in-sample); "10 verified
citations" overclaimed; Progress 283 Phase 2 "exit criteria met"
withdrawn; deterministic-checks v1 42 PROVEN had proof gates off that
path and were identity errors; precision@20 1/20 was
relevance-by-surfacing with a false pairing; lenient half-credit recall
deleted; first mutation final 40/40 was contaminated (holdout misses
used for fixes); sum/percent/pace PROVEN-without-gates demoted to
CANDIDATE; Japan 15 table_percent candidates and target item T06 were
explained by the revised-base footnote, not document disagreements
(development target 8/18 → 7/18, in-sample); 9 further Japan suppressed
entries (6 Agriculture sign-flipped, 1 NF3, 2 Waste) are suppressed,
unverified, not explained; China-dev "valid tensions adjudicated 9/9"
overclaimed — Progress 284 reclassified 3/9 out of tension, surviving
tension/trade-off/dual-use 6/9, n=9, Wilson 95% [0.354, 0.879],
in-sample, author re-adjudication; China "131 table rows" was a parser
classification defect; cleaned-canonical G3 counterfactual (3.03% /
2.49%) is not a pass; "300 tests passed in CI" is not established by
repo files (local only, ENG-020 open, conflicting cancelled-run report
recorded in `docs/engineering/RECOVERY_AUDIT_2026-12-17.md`).

## Method and scope

- Read-only reconciliation, 2026-12-19. No engine, test, model, or
  experiment was run for this stage. The only computations were
  SHA-256 hashing of files already on disk, manifest-entry hash
  verification by hashing, and Wilson 95% interval arithmetic on
  counts already recorded in the files.
- Nothing was reconstructed from memory. Where a protocol, hash, run
  id, config, output, or adjudication could not be found in the files
  read, this document says "not findable in files read" rather than
  filling the gap.
- Status vocabulary: **valid** = measured as designed within its
  stated scope; **incomplete** = designed/prepared but a required
  stage (signing, acquisition, labelling, adjudication) did not
  happen; **exploratory** = run without independent adjudication, so
  no precision/recall/agreement claim; **rejected** = adversarial
  review or measurement rejected the candidate/claim for its stated
  purpose; **indeterminate** = artefacts insufficient in-repo to
  establish what happened or what it measured.
- Rules applied throughout: synthetic ≠ real; precision at 0/0 is
  undefined / NOT EVALUABLE, never 0% or 100%; NOT EVALUABLE ≠ pass;
  in-sample / exposed / owner-adjudicated labels are preserved;
  every rate carries k/n and a Wilson 95% interval where a rate is
  stated (intervals computed for this reconciliation from recorded
  counts, or copied where the source file already computed them —
  both are labelled by the counts shown).
- Hashes below are SHA-256 computed 2026-12-19 from the current
  on-disk bytes, unless explicitly described as "recorded in" a file.
  Where a computed hash matches a recorded hash, that match is stated.
- Project root: `~/workspace/projects/HorizonSeed`. All paths below
  are relative to that root unless stated otherwise.

## Summary table

| Experiment | Status | Headline measured result (scope-labelled) | Independent adjudication? |
|---|---|---|---|
| P37 G1 corpus acquisition/acceptance | valid (acquisition only) | 5 documents / 7 files / 439 pp, 7/7 source hashes match signed record; IN/AU blocked, UK reserve, SG 3-file collection | n/a (acquisition) |
| P37 G2 owner-led exploratory | exploratory; independent evaluation incomplete | 2,528 claims; 6,313 kernel UNKNOWN, 0 violated/satisfied; 0 discoveries; 5,619 raw class-A candidates; independent precision/recall/fidelity NOT EVALUABLE | No — deferred |
| Decision D engine run | exploratory; analyst evaluation incomplete | 26 conditional (JP 10 at cap, US 7, IN 9), 0 demonstrated; owner unblinded 0/26 genuine, Wilson [0.000, 0.129] | No |
| Decision D 90-case author packet | incomplete (separate author exercise) | 90 cases populated, quotes verified 180/180 verbatim; strata are author designation, not labels | No |
| Historical v1 Stage A | exploratory baseline; Stage B incomplete/sealed | 18 conditional (JP 10 at cap, US 4, IN 4), 0 demonstrated; not a forecasting test | No |
| Historical v2 corrective | exploratory, unadjudicated | Passed candidates JP 3/20, US 1/7, IN 3/5; precision/recall/correspondence NOT EVALUABLE | No |
| China unseen (frozen deterministic layer) | valid as one-shot abstention measurement; discovery NOT EVALUABLE | 0 findings, n=1 document, independent/unseen at run; PROVEN precision undefined (0/0) | No (owner scoring pending in report) |
| China development iteration | exploratory, in-sample/exposed | 0 strict contradictions; 15 candidates (9 tension + 6 needs-evidence as first reported), 0 PROVEN; later reclassified (see Progress 284) | Author only |
| Progress 283 Phases 0–2 | valid as in-sample diagnosis; Phase 2 design only | Phase 1 strict 0/18, n=18, Wilson [0.000, 0.176], in-sample; controls 0/5; proven precision undefined (0/0) | No |
| Final-orders / follow-up / devphase deterministic iterations | exploratory, in-sample development | Target 8/18 → 7/18 in-sample; Japan candidates 142 → 18 → 3 in-sample; mutation holdout first runs failed/contaminated (see §9) | Owner/author only |
| Progress 284 adversarial validation | valid as adversarial measurement (synthetic + in-sample); semantic capability claim rejected | Actor false relationships 16/18 synthetic; dependency misses 9/9 synthetic; China strict 0/9 in-sample; parser row retention 107/152 synthetic | Author re-adjudication only |
| Netherlands Defence Vision 2035 diagnostic | exploratory diagnostic, n=1 document | Proven TP 0/FP 0 (precision undefined 0/0); queue P@20 0/20 strict, 3/20 generous, single reader | Single reader only |
| NDS real-document labels (`eval_realdoc`) | exploratory, in-sample development | Baseline findings precision 0/1, recall 0/4; current in-sample 4/4 vs 4 gold tensions, Wilson [0.510, 1.000], do not generalise | Single annotator, not blind |
| Run 27 / NDS model extraction (v2.6) | indeterminate in-repo | No 972/972 (or equivalent) record findable in files read; only design/draft and pilot-runner documents found | Not findable |
| Stage 1 pilot rev0/rev1 + fixtures + revision 2 (G3) | valid measurement; G3 gate FAILED; revision-2 denominator incomplete in-repo | G3 70/1155 (rev1), 61/1165 (fixtures), 6.91% rev2 (denominator not recorded in ledger); cap 198/200 | Validator-scored; no analyst adjudication |
| Cleaned-canonical counterfactual | valid as counterfactual explanation; rejected as a pass | Pilot G3 would-be 35/1155 = 3.03%, fixtures 29/1165 = 2.49%; explicitly not a pass | n/a |
| Frozen deterministic checks (`895b016a…40a4`) | valid freeze record; unseen evaluation incomplete except China n=1 | Dev target 7/18 in-sample; controls 0/5 in-sample; 0 PROVEN; China unseen 0 findings | No |
| V5 fresh validation | incomplete: prepared, unsigned, unrun | No documents acquired, no run, no labels; thresholds frozen on paper only | No |
| Synthetic validation sets (`validation*`, examples, mutation, parser/actor corpora) | valid within synthetic scope; rejected as real-world accuracy | Fresh set 10/14 thresholds (pairing 16/40); v4 14/14 in-sample-family synthetic | Author-labelled synthetic |
| Adversarial reviews (P37 candidate, P48/P51/P52/P53, swarm, 284) | valid as reviews; several candidates rejected for freeze | P48/P51/P52/P53: DO NOT FREEZE; P37 candidate: approve with explicit limitations (exploratory basis only) | Reviewer agents, synthetic probes |


---

## 1. Progress 37 (P37) — G1 corpus and G2 owner-led exploratory run

Files read: `progress37/PROTOCOL_PROGRESS37.md`,
`progress37/FREEZE_RECORD.md`, `progress37/SOURCE_ACQUISITION_G1.md`,
`progress37/G1_CORPUS_ACCEPTANCE_RECORD.md`,
`progress37/G1_CLOSEOUT_ADDENDUM_2026-12-18.md`,
`progress37/OPTION_A_V2_SIGNING_CLOSEOUT_2026-12-18.md`,
`progress37/P37_OWNER_LED_EXPLORATORY_AMENDMENT_V1.md`,
`progress37/PRE_REFREEZE_ADVERSARIAL_REVIEW_2026-12-18.md`,
`progress37/P37_OWNER_LED_ADVERSARIAL_REVIEW_V1.md`,
`progress37/ASSIGNMENT_B_FREEZE_V2_UNSIGNED.md` (head),
`progress37/g2_owner_led_exploratory_2026-12-18/G2_OWNER_LED_RESULTS.md`,
`progress37/G2_FORENSIC_DIAGNOSIS_2026-12-18.md` (head).

### Protocol / design
- Protocol: `progress37/PROTOCOL_PROGRESS37.md`, SHA-256 computed
  `1076545761ecfd01558dd7df6943e70f784eaf605523e64b54a26194d60c0d64`,
  matching `progress37/FREEZE_RECORD.md`. Prepared 2026-12-18;
  gates G0 (sign freeze, authorises G1 only) → G1 acquisition →
  G2 run → G3 analyst Phase 1 → G4 analyst Phase 2/unseal.
  Pass thresholds, if wanted, to be adopted before G4 unsealing;
  "Not evaluable is not passed" (protocol text).
- Option A v2 (metrics/thresholds): `progress37/OPTION_A_V2_2026-12-18.md`,
  SHA-256 computed
  `cc2390013f0706f1bd43f8e55bac83891aff7f924d83d33a245082cad7a92f43`,
  matching the signing close-out. Signed by Vineet 2026-12-18 09:11 IST
  per `OPTION_A_V2_SIGNING_CLOSEOUT_2026-12-18.md`; signing did not
  authorise G2. Thresholds adopted include fabricated quotes 0;
  quote/locator fidelity ≥95%; claim-kind ≥80%; qualification
  preservation ≥90%; numeric-semantics error ≤10%; graph-edge
  validity ≥80%; discovery precision ≥50%; specificity ≥80%;
  correct abstention ≥80%; per document, never pooled;
  NOT EVALUABLE ≠ passed; zero findings → precision null.
  Uncertainty classification (epistemic vs structural) report-only.
- Scoring contract v2: `progress37/SCORING_CONTRACT_P37_V2.md`,
  SHA-256 computed
  `0f14fd4abb161086763dbbd1e21b9a8476e89f14558b727773f01678fbe913ef`.
  G2 runbook v2: `progress37/G2_RUNBOOK_P37_V2.md`, SHA-256 computed
  `39cb2db5d8c1dffe316539c5d46a59d58f91a50870e003585432766615c33e4e`.
  Both match hashes recorded in the owner-led amendment.
- Owner-led exploratory amendment:
  `progress37/P37_OWNER_LED_EXPLORATORY_AMENDMENT_V1.md` — defers
  independent analysts and fidelity checkers, forbids any independent
  precision/agreement/adjudication/fidelity claim, preserves Option A
  v2 thresholds and Assignment B as design only. File carries an
  appended owner signature line dated 2026-12-18; signing the
  amendment did not itself authorise G2 (separate authorisation
  required, and the G2 results file records that it was given
  2026-12-18 11:40 IST).

### Source documents (G1)
- Acquisition: `progress37/SOURCE_ACQUISITION_G1.md`, SHA-256 computed
  `dcc878b1fc840ea2dbfa54c6ff72d664ae625635422c90bdddaa5d918a6c9189`,
  acquired 2026-12-18 ~01:07–01:14 IST, G0-signed acquisition only.
- Acceptance: `progress37/G1_CORPUS_ACCEPTANCE_RECORD.md`, SHA-256
  computed
  `949b5d21d3e0233b5da76e62078ffa1e781ba4b7796d0d27161127a8841cb87b`;
  signed 2026-12-18 for G2 preparation only (not G2 execution).
- Corpus: 5 documents, 7 files, 439 pages. Computed SHA-256 of each
  file in `progress37/sources/` matches the signed record exactly:
  - P37-FI Finland Defence Report 2021, 65 pp, 935,550 B,
    `05e7a2456f71e234a40b450eb694c985298b387ea96d5178fdd0d011e9381dd5`
  - P37-DE Germany National Hydrogen Strategy 2020, 32 pp,
    1,374,844 B,
    `be4148a1b985c2a4daff8f966ccbf8d7e7bcbec83e2990823af5138367696c0c`
    (PDF metadata title differs; cover/imprint verified — recorded
    metadata discrepancy, not an integrity failure)
  - P37-IE Ireland National Development Plan 2021–2030, 184 pp,
    11,314,309 B,
    `0a47f4de750f75b5106a04aa936f633206ebffed051c36afcc28684b6c5190cd`
  - P37-UK UK Skills for Jobs White Paper 2021 (reserve), 80 pp,
    1,120,201 B,
    `5262c182328de71b2803323c41e17acfa699074d552731d457767d75981cc8c0`
  - P37-SG-a Singapore Green Plan Annex A, 7 pp, 113,399 B,
    `78ebe8cf907c6cf67c37c7607b28e2eaeaca1dee3ca0c8495cf2c250fff22be6`
  - P37-SG-b Singapore COS 2021 factsheet, 10 pp, 460,335 B,
    `085fedc769df477f97587837b5926c4a801de9fca32864f88a85aca6199cb94a`
  - P37-SG-c Singapore COS 2022 joint release, 61 pp, 1,123,909 B,
    `4defb6b381f57947252cd377d28551bc2654982cdd9494685413252d1863dd2e`
- Losses/substitutions recorded: P37-IN (India NEP 2020) blocked
  (official paths 404/closed), UK activated as predeclared
  same-stratum reserve before any engine output; P37-AU blocked
  (official PDF timeout), no reserve, Germany–Australia
  cross-document arm unavailable and not to be replaced by an
  invented pairing. Singapore is a 3-file official collection
  (78 pp), not a single plan document. None of the corpus is
  certified held-out; "no document-specific prior exposure found"
  is explicitly not the same claim.
- Caveat recorded in `G1_CLOSEOUT_ADDENDUM_2026-12-18.md`: SG-b/SG-c
  appear in `SOURCE_ACQUISITION_G1.md` only as bare hash lines; full
  acquisition details are in the signed acceptance record. The trail
  is complete across the two files; the acquisition manifest alone
  is not self-contained for SG-b/SG-c.

### Engine snapshot / config
- Original snapshot: `progress37/engine_snapshot/` (36 files),
  `MANIFEST.sha256` SHA-256 computed
  `3a32c82c1f3850e948fa90396329abffa0c22ae607aec3f97a66bf868bdd6bd8`;
  manifest entries verified by hashing for this reconciliation:
  36/36 match (paths relative to `progress37/`).
- Candidate snapshot actually run at G2:
  `progress37/engine_snapshot_v2_candidate/` (36 files),
  `MANIFEST.sha256` SHA-256 computed
  `4c524561ab79c07af2d725636110d4952b113c7c923276198b16f34b94def6f7`;
  manifest entries verified: 36/36 match. Pre-refreeze adversarial
  review recommended "approve with explicit limitations" as a
  defensible exploratory basis (original snapshot contained
  false-verdict defects the swarm fixed); approval was not a
  validation claim.
- Config (per G2 results file): offline integrated pipeline
  `run_integrated`, `l_max=500`, no model calls, no network, no
  tuning, no filtering. Phase 1 ingestion/extraction sealed and
  hashed before Phase 2; Phase 2 re-extracts internally and Phase 1
  claims were byte-identical to Phase 2 claims in all five units
  (deterministic), explicitly not phase independence inside the
  pipeline.

### Run / outputs
- Run: owner-led exploratory G2, executed 2026-12-18 after separate
  G2 authorisation (11:40 IST per results file). No run id beyond
  the directory name is recorded in the files read.
- Output directory:
  `progress37/g2_owner_led_exploratory_2026-12-18/`.
  Key computed SHA-256:
  - `G2_OWNER_LED_RESULTS.md`
    `31d16f126114fade8f7caaed65490b099b1ebaace9a548ccd8439f019a78ba28`
  - `OUTPUT_MANIFEST.json`
    `10c1f7696019ca0addbdc055c7089ef3a1d3382227f866e393f8999d4b88ef9a`
  - `reconciliation.json`
    `c72f06cd8287c6d8057b521a8982672b33e4e9db985e6cae91b1991f27b53929`
  - `preflight.json`
    `d8758318f9473c9130f2d8fbc835001690b469531d6ff8d67642522bb940fba8`
  - `postflight.json`
    `404bc70bc7818a0d5b6895597bdd120d798d76f94713538c52617b658e4bff5b`
  - `phase1/P37-DE.json` `c4b0e48de46238ea107c45884ee9a76fcaa450c5000f5680e8acfcf3b60bd037`
  - `phase1/P37-FI.json` `040862743d0ebf5d38f493421a5dcdc9cbaa0cff4808954de71ecf9a3e959066`
  - `phase1/P37-IE.json` `67aae09795f928218640ec2faa8cd083fa80ab21210030760190ab5299d281c1`
  - `phase1/P37-SG.json` `0b38beb686eaedd091c8b9a5b16cb4355e31c1b6e330f0528650d8045ed315d0`
  - `phase1/P37-UK.json` `dcc3b4dcbc9763585f5a49aafb00156daa98396175faa20932f8848df055e67f`
  - `phase2/P37-DE.json` `2e020aa0e686d6d67c5dc279d858e714ec8b7f72bda0be4d1dd097b619cffe26`
  - `phase2/P37-FI.json` `28388029bfc382308d1e4b12bcf315bc38aeaecfe1137f42e4b8d8fb3d87158e`
  - `phase2/P37-IE.json` `4dec89efc90ec5f7fe01bacca47278e3626432418f265d3cf5224c4efbe8207d`
  - `phase2/P37-SG.json` `f4ed7acd65f80d00728be90b5291fc675388a369e7222289ddc38b1a6a5b356d`
  - `phase2/P37-UK.json` `cf721bdcbf887f69e9e32a5d47abf9faeb45a4625e96e1ee487ce9b1b8f13e1d`
- Preflight/postflight recorded `all_ok`: original snapshot 36/36,
  candidate snapshot 36/36, corpus 7/7 vs signed G1, protocol/
  scoring/runbook/limitations/amendment/Assignment B hashes matched
  (as recorded; this reconciliation independently re-verified the
  two snapshot manifests and the seven source hashes above).

### Measured result / adjudication
- Per unit (claims / kernel violated-satisfied-unknown / discoveries /
  raw class-A): FI 412 / 0-0-1128 / 0 / 671; DE 194 / 0-0-532 / 0 /
  424; IE 1167 / 0-0-2786 / 0 / 2370; UK 493 / 0-0-1118 / 0 / 2031;
  SG 262 / 0-0-749 / 0 / 123. Totals are counts only, never pooled
  for scoring: 2,528 claims from 3,149 validations, 29 rejected
  validations preserved; 6,313 kernel findings, all UNKNOWN
  (gap records, not incompatibility verdicts); 0 discoveries;
  5,619 raw class-A `candidate_only_not_a_finding` hypotheses, each
  with a competing compatible reading (5,898 class B); adversarial
  verification weakened all except 25 SG tensions judged
  undecidable; none refuted, none survived. Numeric
  demands/capacities/groups = 0 and temporal links = 0 in every
  document. Graph: 430 edges / 2,649 nodes.
- Adjudication: none independent. Analysts (Vivek, Rochelle, Yogesh)
  and fidelity checkers (Rithik Wilson, Arunjoy Datta) named in
  Assignment B v2 (unsigned in the file read; surnames/contacts/
  declarations/payment unrecorded, nobody contacted, no packet
  issued). Independent discovery precision, unique discoveries after
  blind clustering, analyst agreement/adjudication, fidelity scores,
  extraction-fidelity certification, recall/specificity:
  **NOT EVALUABLE**. Raw class-A counts are not precision
  denominators until blind deduplication exists. No Option A v2
  threshold was passed or failed by this run.
- Forensic diagnosis (`G2_FORENSIC_DIAGNOSIS_2026-12-18.md`): zero
  discoveries was structurally guaranteed by graph starvation
  (only actor→claim and 13 claim→dependency-leaf edges; every
  SATISFIED/VIOLATED facet gated on structures the graph never
  supplies). Diagnostic analysis of a preserved baseline, not
  independent validation, not a benchmark; the five P37 documents
  must not be tuned against and then reported as an independent
  benchmark.

### Limitations / status
- **G1: valid** as an acquisition/acceptance record within its
  scope. **G2: exploratory** (immutable baseline of candidate-engine
  behaviour on real documents); **independent evaluation:
  incomplete** (G3/G4 never run). Limitations carried: SG 3-file
  collection, UK reserve, DE–AU arm unavailable, none certified
  held-out, claim-to-graph extractor and unified finding schema
  missing/unvalidated, extraction fidelity unvalidated, 487 tests
  local not CI (as recorded), V5 unsigned, G3 failed, cap 198/200,
  IR2023 B3 indeterminate.

## 2. Decision D

Files read: `decision_d/PROTOCOL_FROZEN_2026-12-17.md` (via freeze
record/config), `decision_d/FREEZE_RECORD.md`,
`decision_d/engine_run_2026-12-17/RUN_REPORT.md`,
`decision_d/engine_run_2026-12-17/run_config.json`,
`decision_d/OWNER_REVIEW_26_FINDINGS.md`.

### Protocol / sources / snapshot / config
- Protocol: `decision_d/PROTOCOL_FROZEN_2026-12-17.md`, SHA-256
  computed
  `7433ab6bc5b8a5d74b99767a27948cb8c3a27428b3dfb1e5a79e1c284412489e`,
  matching the freeze record. Frozen before case population; no
  engine tuning against the documents, no model calls, no dispatch.
  No pass/fail threshold adopted.
- Freeze record: `decision_d/FREEZE_RECORD.md`, SHA-256 computed
  `661810ff85aee5bb8f6ff68da46bce7124e77018c3ceb67d00f7ac5ece2725cb`,
  matching `run_config.json`.
- Sources (computed hashes match freeze record):
  - `decision_d/sources/japan-nc7-2017.pdf` (JP-NC7), 304 pp,
    8,434,001 B,
    `7450285cac5797c387c9914f9fb8b8b3e2c851c21d399505d182f0a782cd6340`
  - `decision_d/sources/us-nss-2000.pdf` (US-NSS2000, owner-supplied),
    84 pp, 529,339 B,
    `7d1097ff99b4d2c9f474c06978ac6c349a66dc2a50556d7d84af222ab29bed16`
  - `decision_d/sources/india-budget-speech-2016-17.pdf` (IN-BS2016),
    77 pp, 505,600 B,
    `a9649e4da849d8e82cad0e33753213902463890146ffd860e7f1fb8f4f08082f`
  - A fourth file, `us-nss-2000-PROVISIONAL-third-party.pdf`
    (SHA-256 computed
    `1ed74254aa167d527a38e8a2f008c3619343ea013605d4568c3531bac9bc7bb7`),
    is present in `sources/`; the run used the owner-supplied
    `us-nss-2000.pdf` above per the run report table.
- Engine snapshot: `decision_d/engine_snapshot_frozen_2026-12-17/`
  (21 files), `MANIFEST.sha256` SHA-256 computed
  `3e16b62d4b65cd575f669f4cc4cea7aa614cfa3a84c3cbf32842fcf000b179bf`;
  manifest entries verified by hashing: 21/21 match (paths relative
  to the `horizonseed_engine/` subdirectory).
- Config (`run_config.json`, SHA-256 computed
  `7145f464d910b23ca873d1b686128bf61dfbf8e335fc40f7e8d954c18bae056a`):
  run date 2026-12-17; offline deterministic extractor + heuristic
  pairing; no model call/network/tuning/dispatch; one CLI invocation
  per PDF; defaults `l_max=500`, `max_findings=10`, chunking
  4000/800; Python 3.12.3; pdftotext 24.02.0.

### Run / outputs / result
- Output directory `decision_d/engine_run_2026-12-17/`;
  `MANIFEST.sha256` entries verified by hashing: 22/22 match.
  Key computed SHA-256: `RUN_REPORT.md`
  `e987d7101d7ad76a8ad0c7da832dd7ec6d0d19c80846347e2dc726e47127bc9d`;
  `run_summary.json`
  `ce199f481029b2e38e5dc8707949cde122cfbe79273e59b22978e5da3ec817de`;
  `raw/JP-NC7.findings.json`
  `2a2c0c8b2217b61035d15917a2c4385db7fb0042a422082a175bed3a00ac7808`;
  `raw/US-NSS2000.findings.json`
  `bc764527bc1f6fadb5825174fef52f5d33ad179e797d8c4ef1b693ecec0ca0cf`;
  `raw/IN-BS2016.findings.json`
  `90ce19cb1c3f1f2706f7d8dfc30c7a765db4efa15af30b0e30a6dbe9b0a16968`.
- Results per document (never pooled): JP-NC7 532 chunks, 977
  claims, 10 findings returned **at the max_findings=10 cap**
  (top-10, not a total; pre-truncation count not recorded by this
  engine version), 10 conditional / 0 demonstrated; US-NSS2000 95
  chunks, 702 claims, 7 findings, 7 conditional / 0 demonstrated;
  IN-BS2016 57 chunks, 478 claims, 9 findings, 9 conditional /
  0 demonstrated. Total 26 conditional candidates, 0 demonstrated.
  Citation verification recorded: 52/52 evidence quotes verbatim
  substrings at stated offsets, 52/52 page locators match.
- Separate 90-case author packet (30/document, 10 genuine +
  10 plausible-unsupported + 10 ordinary-control strata, blinded
  D-001..D-090, seed 20261217; 180/180 quotes verified verbatim):
  author-designated strata, explicitly **not** labels for the 26
  engine findings and not in the analyst packet. Analyst packet for
  the 26 findings: F-001..F-026, randomised seed 2026121701, sealed
  key separate.

### Adjudication / limitations / status
- Adjudication: no analyst verdict exists. Owner review
  (`OWNER_REVIEW_26_FINDINGS.md`, unblinded single reader): none a
  contradiction; 15 compatible, 9 unrelated word-share, 2 extraction
  junk; "~0% precision owner reader unblinded not analyst review"
  (file's own wording). As a count: genuine 0/26, n=26, Wilson 95%
  [0.000, 0.129] — an owner-read count, **not** independent precision.
- Exposure: no document-specific prior exposure found in inspected
  records; generic climate/finance cue vocabulary pre-existed and is
  disclosed; deleted/unrecorded use unauditable; none certified
  held-out. The run is recorded exposure: tuning on these
  findings/labels requires a new fresh set.
- **Status: exploratory** engine baseline; **analyst evaluation
  incomplete** (analysts not recruited, no threshold adopted).

## 3. Historical policy-event v1 (Stage A) and v2 (corrective)

Files read: `historical_policy_event_v1/PROTOCOL_STAGE_A.md`,
`SUMMARY_STAGE_A.md`, `CUTOFF_RECORD.md`,
`OWNER_ASSESSMENT_STAGE_A.md`;
`historical_policy_event_v2/README.md`, `COMPLETION_REPORT.md`,
`summary.json`.

### v1 Stage A
- Protocol frozen 2026-12-17 before execution
  (`PROTOCOL_STAGE_A.md`, SHA-256 computed
  `16b4b8e861d04d7056ac6b6099c918ee20d5fad2304a8c2bbf3c5938cf15fd1d`):
  Stage A only; no web search, model calls, outcome inference, or
  tuning after first execution. Sources: the exact Decision D three
  documents (hashes in §2). Engine: V5 frozen snapshot
  (`validation_v5/engine_snapshot`, 22 files, manifest SHA-256
  `d5e8b5ac20c194ea17139ab5ae3389b8257da5a4ccf520a92c3c6ee3c4707a74`;
  entries verified 22/22 for this reconciliation), offline
  extractor + heuristic pairing + incompatibility gates; defaults
  `l_max=500`, `max_findings=10`, chunking 4000/800.
- Cutoffs/horizons: JP-NC7 cutoff 2017-12-31 (horizon to
  2018-12-31); US-NSS2000 cutoff 2000-12-31; IN-BS2016 cutoff
  2016-02-29. Blindness explicitly not pristine: documents already
  run in Decision D and engine redesigned in response; built-in
  precedent analogies (36 total) preserved in raw JSON, excluded
  from analyst packet, not outcome evidence; cue vocabulary is
  modern, not period knowledge.
- Outputs: `historical_policy_event_v1/`; `MANIFEST.sha256`
  (SHA-256 computed
  `e44afa997718fd66d318be37a0d1a91180aa60da58c95d1f5f5130e2b84a2030`)
  entries verified 28/28. `summary.json` SHA-256 computed
  `251cf1c62a46b20ad2dbf8c40e1af6ff716ad3c117afa69f68269d5982192a79`;
  `SUMMARY_STAGE_A.md` SHA-256 computed
  `e17e521ea9f3dec95e8b022ce25b147509de727f656a5dce2337120cf4f51cd1`.
- Result (per document, never pooled): JP-NC7 532 chunks, 957
  claims, 26 candidates pre-truncation, 10 returned at cap
  (16 cap-excluded preserved as count only — individual records not
  in frozen engine output, recorded preservation gap), 1 rejected;
  US-NSS2000 95 chunks, 555 claims, 4 pre-truncation, 4 returned,
  1 rejected; IN-BS2016 57 chunks, 373 claims, 4 pre-truncation,
  4 returned, 2 rejected. Total 18 returned, blinded H-001..H-018,
  all conditional, 0 demonstrated.
- Adjudication: none. Analysts not recruited; Phase 1 independent
  observations must freeze before Phase 2 packet issue; Stage B
  outcome evaluation **not conducted** (sealed separate stage).
  Engine does not produce the full structured
  vulnerability/scenario record (actors, causal chain, indicators,
  horizon); findings are conditional claim pairs. Owner assessment:
  "Not historical forecasting test… Keep baseline, no
  rerun/tune/unseal."
- **Status: exploratory preserved baseline; incomplete** as an
  evaluation (no analyst labels, Stage B sealed/unrun). No
  precision/recall/specificity or predictive-accuracy claim is
  supported.

### v2 corrective
- Design: isolated corrective (`historical_policy_event_v2/`),
  separate from v1/Decision D/V5, baselines untouched; generic
  rule-based vulnerability candidates → conditional causal scenarios
  → one-year assessment; no web/model calls/outcome information/
  document-specific rules; same cutoffs, horizon +12 months.
  Code `vulnerability.py` SHA-256 computed
  `fb248ce6682b5d37ad09cbf19355af7f1df6cf8a3faa28fc5ea2625a6dc64208`;
  6 pytest tests local (not CI) per completion report — recorded,
  not rerun here.
- Outputs: per-document JSON+PDF in `reports/`; `summary.json`
  SHA-256 computed
  `44e2f7737399a4b81e8b6bfa8d5b94b0a8481784f6f80f625d74180aecd35e5f`;
  `MANIFEST.sha256` entries verified 8/8. Source hashes in
  `summary.json` match the Decision D source hashes in §2.
- Result: candidate accounting reconciles per document —
  JP-NC7: 20 considered, 16 gate-rejected, 1 duplicate-rejected,
  3 passed/displayed, 3 scenarios; US-NSS2000: 7 considered,
  6 rejected, 1 passed, 1 scenario; IN-BS2016: 5 considered,
  2 rejected, 3 passed, 3 scenarios. (Passed shares of considered:
  3/20, 1/7, 3/5 — accounting counts only, not precision/recall.)
- Adjudication: passed candidates **unadjudicated**; spot-check
  visibly includes weak/false positives (recorded in README).
  Precision/recall/specificity/historical correspondence/
  predictive value: **NOT EVALUABLE** without independent analysts
  + sealed Stage B. Analyst assessment and Stage B not completed.
- **Status: exploratory, unadjudicated; incomplete** as an
  evaluation. Not forecasting evidence, not production (files' own
  wording).


## 4. China arms-control white paper — unseen run, then development

Files read: `evaluations/unseen/china_arms_control_2025/REPORT.md`,
`pre_run_manifest.json`; `china_dev_2026-12-19/REPORT.md`.

### 4a. Unseen one-shot run (frozen deterministic layer)
- Protocol/design: one-shot run of the frozen deterministic numeric
  layer only, after pre-execution integrity checks; entrypoint
  `extract_pdf_text_layout` + `analyse_layout_text`, exactly once
  (0.299 s, exit 0, as recorded). A first harness launch failed at
  import before any engine code executed or output existed; harness
  fixed, frozen file hash re-verified, then the single engine run
  executed; `run_once.py` now refuses to run again because
  `raw_output.json` exists (all as recorded in the report).
- Source: China arms-control white paper (Nov 2025), owner-supplied
  Safari print of the MFA web page, 27 pp, 289,270 B, SHA-256
  recorded `67cacf34dddba3a480aa0fa3e1d2be7ba1dc32d9942aa22386cd1be4391e134a`
  (source PDF lives outside the project tree at the path recorded
  in `pre_run_manifest.json`; not re-hashed here). Extraction
  `pdftotext -layout -enc UTF-8` twice pre-run, byte-identical:
  `extracted_layout.txt` SHA-256 computed
  `cf5bdbe125073ad8810b720e84b4bedb88143145f134a8d077e8d3341ddc0b70`
  (104,303 B), matching the manifest.
- Engine: frozen `progress283/phase1/deterministic_checks.py` at
  SHA-256 `895b016ae047cf18a2ff996f842a5e53049ad466104ed97ea2db2cc4be5b40a4`
  (82,000 B; see §10 — the preserved copy
  `china_dev_2026-12-19/deterministic_checks.before.py` hashes to
  exactly this value, computed for this reconciliation; the live
  `progress283/phase1/deterministic_checks.py` has since changed
  under authorised development, see §4b). Stdlib-only execution
  path + pdftotext 24.02.0, Python 3.12.3; repo dirty/untracked, so
  reproducibility rests on recorded hashes, not git (recorded
  limitation).
- Outputs: `evaluations/unseen/china_arms_control_2025/`;
  `REPORT.md` SHA-256 computed
  `ee3384b7fdecc3c066ab90c91686f95ec4b6b0bfc0098a907b705a149747ab4b`;
  `pre_run_manifest.json`
  `ef09a9fd2e39c4e233aac3b26b6e5f4a69029be7c0b1368bb327f48a42d4feaf`;
  `raw_output.json`
  `e2be1a43d50434ab0f6696e57b60b73a18b12b2d6b235e01d67aa9628216ce58`.
- Result (independent, n=1 document): **0 findings** (PROVEN 0,
  CANDIDATE 0). PROVEN precision **NOT EVALUABLE (0/0)**;
  independent precision/recall/agreement/accuracy NOT EVALUABLE
  (no independent labels). Stats: 601 sentences, 252 quantities
  (232/252 without unit; footer/URL junk recorded), 131 parsed
  "table rows" (later shown to be a parser classification defect —
  prose/footer/date lines in a document with zero percent signs and
  no data tables). Suppression audit counters both 0; other checks
  expose no suppression counts (recorded limitation), so whether
  genuine discrepancies were suppressed upstream is NOT EVALUABLE
  from frozen output.
- Interpretation recorded in the report and preserved here: correct
  abstention by the numeric layer on numeric evidence **and**
  candidate-generation scope failure for the semantic product
  question; zero findings must not be read as "document is
  consistent". Structural/semantic detection NOT EVALUABLE from
  this run. Document is now exposed: future use is development
  data, never unseen evidence again.
- **Status: valid** as a one-shot frozen-system abstention
  measurement on one unseen document; **incomplete/indeterminate**
  for discovery capability, precision, recall, and extraction
  fidelity (all NOT EVALUABLE as recorded).

### 4b. Development iteration on the same (now exposed) document
- Authorised development; in-sample/exposed throughout, nothing
  here is unseen evidence. Parser table-like gate fixed the
  131-row defect (China rows 131 → 0; India 843 → 176, Japan
  3,358 → 816, US 223 → 1 rows, findings unchanged 5/3/0 on those
  in-sample layout texts). General semantic layer added (absolute
  commitment × same-actor capability/action, same domain;
  absolute-claim flag), tier always CANDIDATE; added 0 findings on
  India/Japan/US layout texts. Tests 29 passed local (not CI),
  recorded, not rerun here. Code moved
  `895b016a…40a4` (frozen) →
  `24dbeb92b17735d613fa6c5893565e8d5f34c3aa3c906bdf6fc0ac5285f8c623`
  (development, not frozen); the latter is the current computed
  SHA-256 of `progress283/phase1/deterministic_checks.py`.
- Result as first reported: valid strict contradictions **0**
  against an owner target of 10 (0/10, n=10, Wilson 95%
  [0.000, 0.278], in-sample); 9 tensions + 6 needs-evidence =
  15 candidates, all CANDIDATE, 0 PROVEN, proven precision
  NOT EVALUABLE (0/0). "Valid tensions adjudicated 9/9" was
  author-adjudicated and was later overclaim-corrected by
  Progress 284 (§7): surviving tension/trade-off/dual-use 6/9,
  n=9, Wilson 95% [0.354, 0.879], in-sample. Outputs:
  `china_dev_2026-12-19/REPORT.md` SHA-256 computed
  `70d37825841f7326b3f030f44823221fe68f27020d975d70caa1cc75d3b562c6`;
  `findings.json`
  `abc8dc101c0e98864fefa91e4f254ac6dd402bef28c1548ac68013d6ad05d9c2`.
- **Status: exploratory, in-sample/exposed, author-adjudicated.**
  Candidate precision on unseen prose NOT EVALUABLE (report's own
  wording).

## 5. Progress 283 — Phases 0–2

Files read: `progress283/PROGRESS283_REPORT.md`,
`progress283/phase1/PREREGISTRATION.md`,
`progress283/phase1/SCORING.md`, `progress283/reviewA/A_PER_ITEM_TABLE.md`,
`progress283/phase1/FREEZE*.sha256`.

- Design: Phase 0 diagnosis; Phase 1 generic exact-rational
  deterministic checks (tie-out, sum-vs-total, percent-vs-base,
  pace, target-vs-projection) with rounding envelopes,
  quotes/offsets/page, ranked; Phase 2 quote-grounded semantic-frame
  design + pre-registered protocol/labelling sheet (design only, no
  model calls). No model calls, commit, freeze, or analyst contact
  in Progress 283 itself. v236 snapshot preserved (manifest
  `b722dff2…855` as recorded; not re-verified here).
- Pre-registration: `progress283/phase1/PREREGISTRATION.md`,
  SHA-256 computed
  `83ec7b867c56f311e73e16ae4b4bf7b1efa19cf6f4e43cbe2f73a7fca4efc2e9`,
  matching `FREEZE.sha256`. Disclosure preserved: parent agent had
  read the 18-item + 5-control development target (one unblinded
  reader) before the run; the Phase 1 builder froze generic code
  before reading the target and disclosed v1–v4 iterations, each
  hashed before its run (`FREEZE.sha256` v1 code
  `6d745165…5863`; `FREEZE_V4.sha256` v4 code `ea619d58…b4`).
  The target is an in-sample development set, never validation.
  No pass/fail threshold for recall/precision; hard threshold was
  PROVEN-tier soundness (0 PROVEN attributable to rounding alone).
- Sources: the Decision D three documents (India/Japan/US),
  extracted with `pdftotext` (no `-layout`) for Phase 1 scoring;
  India 78 pp / 1,008 quantities, US 85 pp / 162, Japan 305 pp /
  8,785 (as recorded; page counts differ by one from Decision D
  records due to extraction mode — both records preserved as-is).
- Outputs: `progress283/PROGRESS283_REPORT.md` SHA-256 computed
  `0e1e6b74231e3eb7472bb7ac9f55c5f47783fcadb33e4e11b395964f4bec2b24`;
  `phase0/PHASE0_REPORT.md`
  `20cb750e5e34c614aa4197f1daf56eb78ef47d1d52004080063ba0ae7c0a5868`;
  `phase1/findings_first_run.json`
  `1a1e9cf4b5fa057cc61bb381a5e747c4608d2cf098546dc554a2e9c7b1eb6f5b`;
  `phase1/findings.json`
  `5d59d90fcf1bca9e22ea7983de12023aba95bf3904777793ba351f2f502aa6ce`;
  `phase1/scoring.json`
  `3f6104f0bd5bda1ba66621e1fe90e578417d145915406641b4070f0cd3a0bdf5`.
  Failed first runs retained.
- Phase 0 result: 24 missed synthetic clashes, one root each —
  unfamiliar paraphrase 20 (demand cue missing 18, capacity cue 2),
  dependency-vs-prohibition no proof path 2, ambiguous resource 1,
  table 1. Extraction 24/24, candidates 23/24, demand-typed 4/24.
  P37 numeric pattern matched 0/2,528 claims; temporal pattern
  0 matches. Synthetic diagnosis, not real-document accuracy.
- Phase 1 result (in-sample): v1 first run 42 PROVEN, all identity
  errors, retained (proof gates were not on this path — corrected
  record); v4 primary India 5, US 0, Japan 485 findings, 0 PROVEN;
  controls flagged 0/5, n=5, Wilson 95% [0.000, 0.435], in-sample.
  Strict recall **0/18**, n=18, Wilson 95% [0.000, 0.176],
  in-sample; partly 3/18 (quote surfaced, wrong pairing — not
  found); missed 15/18; lenient half-credit deleted by correction.
  Precision@20 v4 1/20, n=20, Wilson 95% [0.009, 0.236], in-sample,
  relevance-by-surfacing only. Precision over all findings not
  adjudicated (recorded deviation from pre-registration).
  Proven precision **undefined (0/0)** on real text. 12/18 items
  are conditional/semantic, outside the numeric check types.
  Synthetic tests 22/22 recorded (not rerun here) — synthetic ≠ real.
- Phase 2: design + protocol + blank labelling sheet only.
  "10 verified citations" and "exit criteria met" overclaims
  withdrawn by correction (review A). Model/corpus/caps, independent
  labeller, thresholds, freeze: owner decisions, none taken.
  Independent precision/recall/fidelity NOT EVALUABLE.
- **Status: valid** as an in-sample development diagnosis with
  retained failures; **exploratory/incomplete** as evaluation;
  Phase 2 is a design, not a measured system.

## 6. Deterministic-checks iterations after 283 (final orders, follow-up, devphase)

Files read: `final_orders_2026-12-19/REPORT.md`,
`followup_2026-12-19/REPORT.md` (head + mutation section via report
lines), `devphase_2026-12-19/REPORT.md` (head/sections).
All scores in-sample development on India/Japan/US layout text
unless labelled mutation/synthetic. No model calls/commit/push/
freeze/analyst contact in these steps (as recorded).

- Final orders (2026-12-19): layout extraction + in-place exact-
  Fraction checks (label→value swap, prose-vs-table,
  percent-vs-table, table percent, target-vs-projection,
  removals-vs-table, pace-vs-deadline, need-vs-provision, table
  column sum); code SHA-256 recorded
  `907835ad44e49cb31f5c8394799676e3288f49c26c3a144caf58f2fc23545cc9`.
  Development target strict 8/18, n=18, Wilson 95% [0.246, 0.663],
  in-sample (numeric items T01–T06/C08/C09 8/8, n=8, Wilson
  [0.676, 1.000], in-sample); controls 0/5 in-sample; 0 PROVEN.
  Unmutated candidates: India 14, Japan 142 (flood), US 0.
  Mutation (planted blocks appended to real India layout text,
  ground truth by construction — tests check logic, not extraction
  from mutated PDFs): first run development figure 39/40, label
  0/40, percent 1/40, need 40/40; holdout total 0/40, pace 35/40,
  rounding 33/40 (n=40 each). Fixes then used holdout misses, so
  final 40/40 per operator is **contaminated/in-sample, not clean
  holdout**. Outputs: `final_orders_2026-12-19/REPORT.md` SHA-256
  computed
  `7e5a821315b185ba6fe37f8ca240c2288959b556ced5bb0a7d691df6b6e53677`;
  `results.json`
  `6c08a518af7daa4bdd9d5b58752a22e92de0ad897f9db42a0634f3fa09b30963`.
- Follow-up 1–4: identity fixes cut Japan 142 → 18, India 14 → 5
  (the 5 real known items), US 0, in-sample; target unchanged 8/18
  in-sample; controls 0/5 in-sample. Sum/percent/pace
  PROVEN-without-gates demoted; `deterministic_checks.py` then
  emitted no PROVEN. Code `907835ad…cc9` →
  `2992c619d2ed147dd8c3ff434bbdb0ce51e2571eaddb0f3a19e06f47a393056a`.
  z3 5.5.0 cross-check of the exact-rational solver: agreement
  300/300, n=300, Wilson 95% [0.987, 1.000], **synthetic** random
  rational systems. New mutation holdout (percent operators, single
  frozen run): stated_percent_shift 11/40, n=40, Wilson
  [0.161, 0.428]; amount_cell_shift 13/40, n=40, Wilson
  [0.201, 0.480] — failed. Outputs:
  `followup_2026-12-19/REPORT.md` SHA-256 computed
  `f50c2589fff6ad351b935cd1a74cf3ef5bd4d061bf39d5efd0d461c9961caa65`;
  `mutation_results.json`
  `16d6da9918dae4df94ea1ca2a3e4e7ff9b67183f5713785a8906c16ee47a45dc`.
- Devphase (identity, no distance gates): ±5pp/sign distance gates
  removed; revised-base footnote identity added. Japan's 15
  table_percent candidates adjudicated 15/15 explained by the
  revised-base footnote (n=15, Wilson [0.796, 1.000], in-sample),
  T06 likewise; development target fell 8/18 → **7/18**, n=18,
  Wilson [0.203, 0.614], in-sample; controls 0/5 in-sample;
  Japan candidates 18 → 3, India 5, US 0, in-sample; 0 PROVEN.
  Old percent holdout became development regression 0/40 + 0/40
  (n=40 each, Wilson [0.000, 0.088], development) because sampled
  sites sit in revised-base tables with undisclosed denominator —
  undetectable in principle there, as recorded. Code
  `2992c619…56a` →
  `895b016ae047cf18a2ff996f842a5e53049ad466104ed97ea2db2cc4be5b40a4`
  (the later frozen hash, §10). Tests 26 passed local (not CI),
  recorded. Outputs: `devphase_2026-12-19/REPORT.md` SHA-256
  computed
  `889cb0574660d17e7dd5e08afcfb7f7c16d741d393f0ee5d658711979febb8e5`;
  `results_after.json`
  `c074400412ce41ca7097cada93c8fb96731a5e032363784d505e9d22de8cb521`.
- **Status: exploratory in-sample development.** Real-text precision
  NOT EVALUABLE (PROVEN 0/0 undefined); table_percent had no
  surviving development finding and no valid mutation pool at
  freeze; identity rules synthetic-tested only (freeze record).

## 7. Progress 284 — adversarial validation & semantic generalisation

Files read: `progress284/REPORT.md` (full). China results
IN_SAMPLE/EXPOSED/OWNER-ADJUDICATED; synthetic results are
development measurements authored knowing the regexes; datasets
never pooled. No model calls/commit/push/freeze/analyst contact/
P37 run. Tests local, not CI (recorded, not rerun here).

- Verdict recorded: **FAIL — current architecture does not support
  the claimed (semantic) capability.** Deterministic numeric layer
  remains the defensible part; semantic layer is keyword/domain
  matching (9 hard-coded domains, China-text action phrases), no
  actor attribution, no scope/time/qualifier representation, no
  paraphrase/dependency generalisation.
- A/B (China, in-sample): quote fidelity 24/24 exact at offsets,
  pages 24/24 (n=24, Wilson [0.862, 1.000], in-sample), one
  truncation, one duplicate span. Strict contradictions 0/9, n=9,
  Wilson [0.000, 0.299], in-sample; structural tension 3,
  policy trade-off 2, dual-use 1, scope mismatch 2, invalid 1;
  surviving tension/trade-off/dual-use 6/9, Wilson [0.354, 0.879],
  in-sample, author re-adjudication — not precision. Needs-evidence
  6: unsupported-in-document 3, external-verification-required 3,
  contradicted-by-document 0/6, Wilson [0.000, 0.390], in-sample.
- C/D (synthetic development, 58 mini-documents): actor-attribution
  false relationships 16/18, n=18, Wilson [0.672, 0.969], synthetic;
  genuine tensions missed 8/10, Wilson [0.490, 0.943], synthetic;
  overall correct 19/58, Wilson [0.221, 0.456], synthetic; misses
  23/30 expected-fire; false relationships 16/28 expected-none;
  dependency paraphrase misses **9/9**, n=9, Wilson [0.701, 1.000],
  synthetic (no dependency domain exists).
- E (synthetic labelled parser corpus, 206 snippets: 152 true-row,
  54 not-row; category-weighted by construction, not real-document
  rates): row retention 107/152 = 70.4%, Wilson [0.627, 0.771];
  false acceptance 12/54 = 22.2%, Wilson [0.132, 0.349];
  numeric-cell retention 215/304; exact cell multiset 90/152;
  structured header/unit/footnote association 0/150, 0/28, 0/11
  (fields do not exist).
- Candidate fix (separate, not frozen, not merged):
  `progress284/candidate/deterministic_checks_candidate.py`
  SHA-256 computed
  `76da3693f175fb5bda98b27e7569ebd5da7537799b7591bc6d7fb96350469c11`,
  matching the report. Measured in-sample/synthetic only: parser
  TP 107 → 110/152, FP unchanged 12/54; actor false 16/18 → 7/18;
  overall correct 19/58 → 28/58 synthetic in-sample; China
  unchanged 15 candidates, 0 PROVEN, in-sample. Guard authored
  after seeing the synthetic cases — in-sample, not a general
  solution.
- Outputs: `progress284/REPORT.md` SHA-256 computed
  `5335c97520dcb7216301cfd93ad2f312da010f99637d8441804107c01d42a0e5`;
  `A_B_results.json`
  `6a931fdec69fc2b883237c634a27b1cc03759188f5f8b23c845a896aa98472a2`;
  `C_D_results.json`
  `add4bb0216c929fb938d30681c10c377f75981f2aa647c39caa2205f97da0bb5`;
  `E_results.json`
  `de633fbaed6095157f96a038c6b286620acf9fcb554d5e0fe05f1e5056e7ce49`;
  `candidate_measurement.json`
  `090be7c5582f1ee2f4dfc7822f019fd902d9324b813de6eb171fedfa21927eda`.
  Untouched/hash-verified per report: frozen baseline
  `895b016a…40a4`, development code `24dbeb92…c623`, China PDF and
  extracted text hashes as in §4.
- **Status: valid** as an adversarial measurement within its
  synthetic + in-sample scope; the semantic capability claim is
  **rejected**. Real-prose precision/recall/agreement NOT
  EVALUABLE; PROVEN precision NOT EVALUABLE (0/0).

## 8. Netherlands Defence Vision 2035 — real-document diagnostic

Files read: `realdoc_nl2035/REALDOC_NL2035_REPORT.md`.

- Design: owner-requested run on one defence document not in P37,
  V5, Decision D, Historical, NDS, or IR2023 sets; no tuning
  against it before the run; now diagnostic material, must not be
  reported as an independent benchmark after any fix motivated by
  it. No pre-registered labelling; single-reader adjudication.
- Source: Netherlands Ministry of Defence, *Defence Vision 2035*
  (Oct 2020), official PDF, 64 pp, 1,091,233 B, SHA-256 computed
  `59d3e3c355bde283c884b3ca5371d95cc34e440bd21203bdb250119457bd3e5f`,
  matching the report. Input A `pdftotext -layout` 239,297 chars,
  SHA-256 recorded
  `81ada3e1a77f99ee3ca372ae2b148889cff96673eb33652d676f9bcf6095065d`;
  input B reading-order 175,664 chars (controlled comparison).
- Engine: live code at run time, bridge/discovery
  `5.2.0-progress277-v231` (version strings as recorded; no snapshot
  hash for the exact live tree is recorded in the report — snapshot
  identity is therefore **not findable** beyond the version strings
  and preserved outputs). No model calls. Bridge 24.6 s, discovery
  28.7 s (recorded).
- Outputs: `realdoc_nl2035/REALDOC_NL2035_REPORT.md` SHA-256
  computed
  `b61372031f13e649e527a5aac57d8ed0f97cca4488a3f78c2d149302b8180503`;
  `bridge_output.json`
  `77dfef2fdcaa718e426f53c42093cab5858794c88e99bdd2a3f5440e2cc65654`;
  `discovery_output.json`
  `7a2db2188093637f5beef5248d6b649eb67d195381859939616be102069c4d1e`;
  `bridge_reading_output.json`
  `a248b70768f7d9b73d6f77eae5570413f1dfa378a8458dd205d4f1b851b334e8`.
- Result (input A): 1,631 claims (833 unknown); 243 typed
  propositions; proof objects 0; kernel satisfied 3 / violated 0 /
  unknown 2,290; hypotheses 109 (0 survived); discovery candidates
  200; analyst queue 100, all priority score exactly 30.0.
  Manual adjudication (single reader): proven surface TP 0, FP 0,
  **precision undefined (0/0)**; analyst-queue precision@20
  **0/20 strict**, n=20, Wilson [0.000, 0.161]; 3/20 generous,
  Wilson [0.052, 0.360]; discovery top-15 TP 0/15, Wilson
  [0.000, 0.204]. Extraction sample (seed 42, n=30): clean complete
  sentences ~10/30, column-spliced ~5/30, fragments/headings ~15/30
  (approximate counts as recorded). Input B: splices 0/30 in
  same-seed sample, proofs still 0 — layout mode manufactures much
  of the garbage (recorded conclusion).
- **Status: exploratory diagnostic, n=1 document, single
  adjudicator.** Establishes candidate precision@20 on this
  document/surface only; general precision/recall and formal
  independent precision/agreement/fidelity NOT EVALUABLE.


## 9. NDS development labels and Run 27

Files read: `eval_realdoc/RESULTS.md`,
`docs/engineering/EXPERIMENT_AND_BENCHMARK_LEDGER.md`,
`docs/experiments/run27-pilot-runner-draft-20261211.md` (head);
searched `docs/`, `eval_realdoc/` for Run 27 / 972 records.

### 9a. NDS (`eval_realdoc/`)
- Design: single-annotator agent self-labels, not blind to baseline
  output, NDS is a development corpus, post-fix numbers in-sample,
  no model calls. Gold tensions are candidate-worthy judgements,
  not proven contradictions. Protocol `eval_realdoc/PROTOCOL.md`
  SHA-256 computed
  `320108d571d50f0454e79a6444015188f81acb80fe798ff1494e1ef8ac5291df`;
  `RESULTS.md`
  `fc3792507c090525b782670df5d6bbea505a2aaaf427c9b3f91d51daa9cbde49`;
  `results.json`
  `6efa14879091d7e043dbb914e2044d8a26206e4af3556d6e37b5081a83ea3343`.
  Source canonical text `data/nds_canonical_text.txt` SHA-256
  computed
  `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb`
  (63,464 B), matching pinned hashes in pilot documents;
  `data/2026-national-defense-strategyHorizon.pdf` SHA-256 computed
  `ef923286a1619be687e3f42320ba9830232a78c57c967826eaa5b381c5031cc2`.
  Engine snapshot hash for the labelled runs: **not findable** in
  the files read (results describe baseline / fix round 1 / round 2
  without a snapshot manifest).
- Result: classification exact accuracy baseline 0.802 → round 1
  0.913 → current 0.942, in-sample, n=172 labelled baseline claims
  (per-kind 1.000s rest on tiny gold counts, e.g. instrument n=3,
  constraint n=1 — must not be quoted as capabilities).
  Findings vs 4 gold tensions: baseline strict precision 0/1,
  n=1, Wilson [0.000, 0.794]; recall 0/4, n=4, Wilson
  [0.000, 0.490]; current in-sample precision/recall 4/4, n=4,
  Wilson [0.510, 1.000] — perfect on four judgements in the
  document the fixes were derived from; estimates nothing about
  unseen documents (report's own wording). IR2023 aggregate-only
  run (pre-round-2 engine): 488 claims, 8 unadjudicated conditional
  candidates, burden 1.64/100 claims; not inspected/labelled/tuned
  on, not rerun; burden is not precision or recall.
- **Status: exploratory, in-sample development.** Generalisation,
  constraint-detection capability, and contradiction validity not
  established.

### 9b. Run 27 (v2.6 model extraction)
- What is findable in-repo: design/draft documents only —
  `docs/experiments/run27-pilot-runner-draft-20261211.md` (baseline-
  only pilot design: 3 repeats × 6 inputs, 18-attempt hard cap,
  model `nvidia/nemotron-3.5-super-vl-120b-a12b`, temperature 0,
  pinned source commit `58431f34…af82`, frozen Pass 1 context
  commit `52f24435…c753`, context.json SHA-256 recorded
  `5adda5a0…9b53`; pilot workflow "has never run" and execution
  not authorised by that document, as written),
  `run27-pass1-context-capture-v1.md`,
  `run27-pass1-context-capture-recovery.md`,
  `run27-pilot-provider-terms-checklist-20261211.md`, and runner/
  analyser tools under `tools/`. `benchmark/runs/` is empty.
- What is **not findable** in the files read: any Run 27 execution
  record, run id, raw/parsed response archive, or a "972/972
  recorded responses" (or equivalent) result. A search for `972`
  across repo markdown/JSON/text found only hash substrings, years,
  offsets, and claim ids — no such count. This reconciliation
  therefore does **not** confirm or deny that such a run happened
  outside the repo; it records that the repo evidence available
  here cannot establish its protocol, source hash, engine/prompt
  snapshot, config, outputs, adjudication, or measured result, and
  that a response-completion count would in any case not establish
  natural contradiction-detection accuracy.
- **Status: indeterminate in-repo.** Any external claim about
  Run 27 needs its artefacts (records + hashes + provenance)
  brought into the repo or a named location before it can be
  reconciled.

## 10. Stage 1 pilot / fixtures (G3) and frozen deterministic checks

Files read: `docs/engineering/EXPERIMENT_AND_BENCHMARK_LEDGER.md`,
`docs/hs3-stage1-pilot/G3_ARTIFACT_AUDIT_AND_REVISION2.md`,
`docs/hs3-stage1-pilot/CLEANED_CANONICAL_G3_COUNTERFACTUAL.md` (head),
`freeze_2026-12-19/FREEZE_RECORD.md`.

### 10a. Pilot rev0 / rev1, fixtures, revision 2
- Gates (preregistered): M0 ≥90%, G1 ≥15/18, G2 ≥7/9, **G3 ≤5%**,
  G4 union ≤10%, G5 ≥95%, G6 flag only; overall pass = all of
  G1/G2/M0/G3/G4/G5. L_max 500. Model
  `nvidia/nemotron-3.5-super-vl-120b-a12b`, temperature 0.
  Cap 200 attempts across prompt versions; **198/200 used, 2 left**
  (ledger + freeze records). Prompt v1
  `docs/hs3-stage1-pilot/prompt-v1.md` SHA-256 computed
  `fb7e26a728f722266e3be071b80dcb709fdca7f83390c8ae7d2de0143f6e3be4`;
  chunk list `NDS_pilot_chunk_list_corrected.json` SHA-256 computed
  `53140b8c3d9420afa8fd81a3236f91c3ca3decbcc68a62395b1c18b226e4f829`;
  NDS canonical `42863194…20cb` (§9a); fixtures preregistration
  `docs/hs3-stage1-fixtures/PREREGISTRATION.md` SHA-256 computed
  `e837106ff70f25dab3a6be9b6b6f430b891eb81054cefa1fc7465b23cb86eceb`;
  `fixtures.json`
  `8513b655bd6ead808cabdd5e32b92ca7aaa54d811d1f0d40a4b91ed21bb6cf54`.
- Rev0 (run 50028861944): 20 NDS chunks × 3, prompt v1,
  max_tokens 4096, thinking on → 0/60 valid calls, 0 raw
  occurrences, M0/G3/G4 null (undefined, not 0), G5 0/60.
  Operational failure, no result. Artefact zips recorded with
  SHA-256 `d28f7f6f…6559` (pilot-records) and `5476a182…9605`
  (results) in the G3 audit; the zips themselves live outside the
  project tree (`~/workspace/browser_downloads/…`) and were not
  re-hashed here.
- Rev1 (run 50038408878): same chunks/prompt, max_tokens 8192,
  thinking off → M0 1085/1155 = 93.94%, n=1155, Wilson
  [0.924, 0.952]; G5 59/60, n=60; G4 12/1155 = 1.04%;
  **G3 70/1155 = 6.06%, n=1155, Wilson [0.048, 0.076] — FAIL**
  vs ≤5%. Ledger evidence status: "verified — recomputed exactly
  from artifacts". Note the artefact-location history: the earlier
  G3 audit (2026-12-17) recorded rev1/fixture artefacts as **not
  present anywhere in ~/workspace** at that time, with metrics
  verified only arithmetically (and an inferred denominator);
  the later cleaned-canonical document records rev1 + fixture
  records downloaded to `~/workspace/browser_downloads/sess-3326693817/`
  and a sanity anchor reproducing the recorded metrics exactly.
  The raw records are not inside the project tree; this
  reconciliation did not re-hash them.
- Fixtures Phase 1 (run 50043976157): 18 planted claims / 9 pairs
  in 18 chunks + 2 controls, prompt v1 unchanged, preregistered →
  G1 18/18, n=18, Wilson [0.824, 1.000]; G2 9/9, n=9, Wilson
  [0.701, 1.000]; M0 1104/1165 = 94.76%; G4 9/1165 = 0.77%;
  G5 60/60; **G3 61/1165 = 5.24%, n=1165, Wilson [0.041, 0.067]
  — overall FAIL (G3)** despite perfect planted recall. Plants are
  salient invented sentences; planted recall does not measure
  natural-text recall and does not offset G3.
- Revision 2: prompt-v2 furniture rule, chunks [0,3,6,9,12,15] × 3
  = 18 calls, descriptive only, preregistered decision rule →
  **G3 6.91% FAIL**; denominator **not recorded** in the ledger
  (evidence status: parent-reported 2026-12-17), so no k/n or
  Wilson interval can be stated here. Prompt revision alone did
  not fix G3. Cap arithmetic: 60 + 60 + 60 + 18 = 198/200.
- Unsupported mechanism (rev1): 70 occurrences / 23 unique;
  near_miss 44, fragment_splice 12, punctuation_case_only 9,
  no_near_match 5; dominant mechanism page-furniture joins.
- Cleaned-canonical counterfactual (offline re-score, no model
  calls): pilot G3 would-be 35/1155 = 3.03%, M0 96.97%; fixtures
  G3 29/1165 = 2.49%, M0 97.51%; 0 regressions; sanity anchor
  exact. **Not a pass** — the model saw different text; true G3
  under that design is unmeasured; rev1/fixtures G3 failures stand
  under the preregistered canonical. Outputs:
  `docs/hs3-stage1-pilot/CLEANED_CANONICAL_G3_COUNTERFACTUAL.md`
  SHA-256 computed
  `f7a8c456ae19106e58858c34d7c804d4970e456c90215684024361767ee97f46`;
  `g3-cleaned-counterfactual-rescore.json`
  `3467bd0bd193eac20201eb114f98567036571b67c9885c952c80885ad70ffb7f`;
  `G3_ARTIFACT_AUDIT_AND_REVISION2.md`
  `90e2f31bb547b84c7d09e8bffe4548cfdebcb00470de51de820bfe5d2b95f0cf`.
- What Stage 1 does not show: contradiction-finding ability,
  natural-text recall, IR2023 performance (unsigned, held-out
  unresolved, never tuned on — B3 indeterminate).
- **Status: valid measurement; G3 gate FAILED** (rev1, fixtures,
  revision 2); rev0 operational failure; counterfactual valid as
  mechanism explanation, **rejected** as a pass. Revision-2
  denominator **incomplete** in-repo.

### 10b. Frozen deterministic checks (2026-12-19 freeze)
- Freeze record: `freeze_2026-12-19/FREEZE_RECORD.md`, SHA-256
  computed
  `a1a4db0cd1040182558534a0a9d3413f53de5999449c6363e5b1d09aa2028fd5`;
  `suppressed_unverified.json`
  `3d65d3b75fed0e9f500b610dc68aa00b07f3516337e6cc75cf1be34d7e6ad690`.
- Frozen file: `progress283/phase1/deterministic_checks.py` at
  SHA-256
  `895b016ae047cf18a2ff996f842a5e53049ad466104ed97ea2db2cc4be5b40a4`,
  frozen at owner instruction 2026-12-19 before any unseen document
  was supplied; no code change in the freeze step; hash identical
  to the devphase after-hash (§6). Preserved copies hashing to
  exactly this value (computed here):
  `china_dev_2026-12-19/deterministic_checks.before.py` (82,000 B).
  The live `progress283/phase1/deterministic_checks.py` now hashes
  to `24dbeb92…c623` after authorised China development (§4b) and
  the Progress 284 candidate to `76da3693…9c11` (§7) — neither is
  the frozen file; the freeze record itself is unchanged.
- Scores at freeze (all in-sample): development target 7/18, n=18,
  Wilson [0.203, 0.614]; controls flagged 0/5, n=5, Wilson
  [0.000, 0.435]; India 5 / Japan 3 / US 0 candidates; 0 PROVEN;
  percent regression 0/40 development. Known risks recorded:
  `table_column_sum` 20% same-aggregate gate (genuine >20%
  discrepancies silently skipped — recall zero by construction
  there), `prose_vs_table` 5% reporting threshold (≤5% genuine
  disagreements suppressed), table_percent 0 surviving development
  findings / no valid mutation pool, header identity requires year
  columns, semantic items missed/needs-evidence. Japan suppressed
  under revised-base footnote: 24 total, 15 adjudicated explained,
  9 suppressed-unverified (6 Agriculture sign-flipped implying
  −10.02% to −12.78% revisions, 1 NF3 +24.95%, 2 Waste
  +15.42%/+17.47%) — suppression is not evidence the footnote
  explains them; open for owner adjudication.
- Unseen use of the frozen hash: China one-shot (§4a), 0 findings,
  n=1 document. Next step recorded at freeze (owner supplies unseen
  documents, run once at this hash, owner scores, no tuning after)
  remains otherwise **incomplete**.
- **Status: valid freeze record; unseen evaluation incomplete**
  beyond China n=1. Real-text proven precision undefined (0/0),
  NOT EVALUABLE ≠ pass.

## 11. V5 fresh validation

Files read: `validation_v5/FREEZE_RECORD.md`,
`validation_v5/EXPOSURE_AUDIT.md`, `validation_v5/DOCUMENT_SELECTION.md`,
`validation_v5/PROTOCOL_V5_FROZEN.md` (head + gate sections).

- Design: 8 new unseen real documents (CA defence, DE security,
  NZ capability, AU defence, IE climate, UK industrial, IN health,
  ZA fiscal; minimum 6 to proceed), frozen snapshot, blinded
  independent analysts (3), precision/recall (excerpt-bounded)/
  citation/agreement/usefulness/burden, specificity and abstention
  arms. Anti-contamination: no tuning on Decision D or on V5;
  excluded corpora include NDS, IR2023, Decision D documents, and
  validation/eval/demo documents.
- Protocol: `validation_v5/PROTOCOL_V5_FROZEN.md`, SHA-256 computed
  `59daa856627d9742a5c920fbdce5c4671676e8b60d55b190130ffb6375eec43d`,
  matching the freeze record. (A separate earlier design document,
  `docs/engineering/FRESH_VALIDATION_PROTOCOL_V5.md`, SHA-256
  computed
  `43464bd85000a079f48820bf2ac14497da2c92dc63454170a01158193fcc44e6`,
  describes itself as "design ready to freeze; not frozen" — the
  `validation_v5/` copy is the one pinned in the freeze record;
  the two files differ and must not be conflated.)
- Freeze record: `validation_v5/FREEZE_RECORD.md`, SHA-256 computed
  `a06003a993fdb77b2d7e65f9c1f66022c2dc4e7ac302135071c3063f7562b5a4`.
  Status in file: **prepared 2026-12-17, awaiting owner signature
  (gate G0); not signed, not run.** No V5 document downloaded,
  extracted, or run; no analysts recruited; no model calls (cap
  198/200). Signing G0 would authorise only G1 acquisition.
  Engine snapshot `validation_v5/engine_snapshot/` (22 files),
  manifest SHA-256
  `d5e8b5ac20c194ea17139ab5ae3389b8257da5a4ccf520a92c3c6ee3c4707a74`,
  entries verified 22/22 (this snapshot was later also used for
  Historical v1, §3). Tests at freeze: 387 passed local, not CI
  (recorded).
- Thresholds frozen on paper (immutable after signing): strict
  precision ≥30% with Wilson lower >15%; useful ≥50%;
  per-document gross-failure floor; excerpt recall ≥50% with Wilson
  lower >30% (gold ≥30 else NOT EVALUABLE); citation ≥98%, zero
  fabricated; kappa ≥0.40; median usefulness ≥3; specificity ≥80%
  (no type <60%); correct abstention ≥80%; findings ≥20 total and
  ≥1 in ≥6/8 documents; evidence valid/partly ≥80%. Overall pass
  = all gates; not evaluable ≠ passed. Precision undefined (null)
  at zero findings.
- Exposure audit: no document-specific prior exposure found in
  inspected records; generic-vocabulary and unauditable-use caveats
  recorded; **none of the eight certified held-out**. Document
  selection frozen pre-acquisition with same-stratum reserves;
  acquisition (official bytes/SHA-256/pages) is gate G1 and has not
  happened, so no source hashes exist.
- **Status: incomplete — prepared, unsigned, unrun.** No measured
  result exists; V5 licenses no capability claim. Note also that
  later work (Netherlands diagnostic, China) used documents outside
  the V5 list; whether any future V5 run remains uncontaminated
  depends on the anti-contamination rules in the protocol, not on
  this reconciliation.

## 12. Synthetic datasets and validation sets

Files read: `validation/RESULTS.md`, `validation_fresh/RESULTS.md`,
`validation_v2/RESULTS.md`, `validation_v3/RESULTS.md`,
`validation_v4/RESULTS.md` (heads/tables),
`docs/engineering/EXPERIMENT_AND_BENCHMARK_LEDGER.md`,
`examples/README.md`. Common limits recorded in each: offline
heuristic engine, authored synthetic fixtures, author not blind to
engine design, NDS development corpus, IR2023 excluded, no model
calls; extractor quote validity is by construction (sentences
copied from source) and must never be quoted against pilot gates.
**Synthetic ≠ real** in every row below.

| Set | Protocol SHA-256 (recorded; fixtures SHA-256 computed matches) | Result (synthetic) | Scope status |
|---|---|---|---|
| `validation/` (old) | protocol `491b8da6…a6c9f`; fixtures `2f523872095d24dcd0b39bdfb6f573447acdc16507e21dc9b34cab866ed5e5aa` | Pre-fix headline 10/12 thresholds; post-fix 12/12 in-sample on same fixtures (pairing recall@10 conditional 28/28 post-fix vs 21/28 pre-fix; verification precision 28/29 post-fix vs 18/22 pre-fix) | Pre-fix valid synthetic headline; post-fix in-sample regression only |
| `validation_fresh/` | protocol `a2a7911e…7ded`; fixtures `63484fe7229f59cd0be202eb5a746ef1a41f3542da22789308005314c4e7dd7e`; seed 1357911; run 2026-12-17T11:52Z | **10/14 thresholds**; pairing recall@10 conditional 16/40 = 40.0%, n=40, Wilson [0.264, 0.554] FAIL (≥60%); verification recall 16/48, Wilson [0.217, 0.475] FAIL; verification precision 16/26, Wilson [0.425, 0.776] | Single pre-registered run; honest fresh synthetic headline. Caveat: engine file hashes at run ≠ protocol appendix (parallel edits to 3 files; at-run hashes are the executed files) — scores not fully reproducible until snapshot archived/diff reviewed (recovery audit) |
| `validation_v2/` | protocol `80e6faa3…8807`; fixtures `49721378714cb25a662f707c510801d4e3acb4bb9e5a83585096d8e3a1abc3c3` | 13/14 (control-docs gate FAIL 4/12); pairing conditional 37/38; verification precision 37/42, recall 37/48 | Run once, then used for fixes → in-sample for next |
| `validation_v3/` | protocol `0942bb56…4914`; fixtures `d2583d11ddc712a51854f6347d3bfe9ef2bb808c71100b6da6a2021847d94a97` | 12/14 (pairing conditional 24/41 FAIL); verification precision 24/26, recall 24/48 | Same |
| `validation_v4/` | protocol `a18591d2…5b85`; fixtures `88bd19c23865ea76052b5d61738c313528355b330be738b8e8f74e4722e70057` | 14/14; pairing conditional 45/46, n=46, Wilson [0.887, 0.996]; verification precision 45/45, Wilson [0.921, 1.000]; recall 45/48; controls 0/12; classification 72/72 by construction | Same template families as v3, new subjects; **not a real-world accuracy estimate** |

- Output hashes computed: `validation/results.json`
  `2e1bf6707a3a0b4385c65218bdf483d9de19eb8067aa941a3714114e1f6d4015`;
  `validation_fresh/results.json`
  `f302bcf700a73b87308c467cf978173985fe95ef0f20a0a37411189ee5c5f02c`;
  `validation_v2/results.json`
  `38fd71200944326f4b50f3c67bf202baab4f69ee197f170e3435e33b97d23756`;
  `validation_v3/results.json`
  `823bee5270137e1ec10ffa10f79b57a980532f1e4bfaccd6a3a491d022169fcb`;
  `validation_v4/results.json`
  `e177e511a4c47fbd9cec28aeef31dc509da735acac4cae227ffc9ba1eb2b321b`.
  Engine snapshot identity for v2–v4 runs: **not findable** as a
  snapshot manifest in the files read (results record protocol/
  fixtures hashes and `model_calls=0` only).
- Other synthetic corpora reconciled elsewhere in this document:
  Progress 283 Phase 0 (24 synthetic clashes), deterministic-checks
  synthetic tests (22/22, later 26/29/39 local recorded counts),
  mutation sets (§6; planted, by construction, first holdout runs
  failed/contaminated), z3 cross-check 300/300 synthetic (§6),
  Progress 284 actor/paraphrase (58 mini-documents) and parser
  (206 snippets) corpora (§7), Stage 1 planted fixtures (§10a),
  `examples/` synthetic scorer example (2 invented cases; expected
  TP 1, FP 0, FN 0, TN 1; "not a benchmark", manually authored
  saved findings, zero API calls).
- Legacy evaluations recorded in the ledger (not independently
  re-read here beyond the ledger): V4.2.1 claim-pair replay
  TP 24 / FN 0 / FP 0 / TN 56 (replay only, not raw-document
  recall); V4.3-R1 independently adjudicated raw-document
  TP 0 / FN 6 / FP 4, P/R/F1 0.0 (governing raw-document result in
  the ledger); V4.3-R2 26 API attempts all HTTP 403, not
  semantically evaluable, generated 0/6/0 invalid and never to be
  quoted. Artefact paths/hashes for these legacy runs were **not
  findable** in the files read for this stage.
- **Status: valid within synthetic scope** (fresh set is the honest
  headline); **rejected** as real-document accuracy, precision, or
  recall evidence.

## 13. Adversarial reviews

Files read: `progress37/PRE_REFREEZE_ADVERSARIAL_REVIEW_2026-12-18.md`
(head), `progress37/P37_OWNER_LED_ADVERSARIAL_REVIEW_V1.md`,
`progress48/ADVERSARIAL_REVIEW_PROGRESS48_2026-12-18.md` (head),
`progress51/ADVERSARIAL_REREVIEW_V4_2026-12-18.md` (head),
`progress52/ADVERSARIAL_REVIEW_V5_2026-12-18.md` (head),
`progress53/ADVERSARIAL_SELF_REVIEW_V6_2026-12-18.md`,
`docs/engineering/swarm_2026-12-18/00_SWARM_ENGINEERING_RECORD.md`
(head), `docs/engineering/RECOVERY_AUDIT_2026-12-17.md`,
`progress284/REPORT.md` (§7). Probes in these reviews were
synthetic (disposable copies / `/tmp`), read-only against
snapshots; synthetic probe failure is evidence about code paths,
not a real-document rate.

| Review | Candidate / subject | Verdict recorded | Integrity recorded |
|---|---|---|---|
| Swarm engineering record 2026-12-18 (5 audits + reviewer) | Live engine vs frozen P37 snapshot | Major false-verdict defects fixed in live code only (17 files diverge from frozen snapshot); G2 must run frozen snapshot or explicit re-freeze; 466 tests local, not CI | Frozen P37 snapshot manifest `3a32c82c…bd6bd8` re-verified 36/36 (also re-verified here) |
| P37 pre-refreeze adversarial review | `engine_snapshot_v2_candidate` | **Approve with explicit limitations** as defensible P37 exploratory basis; residuals reproduced but none manufactures a false demonstrated finding on the integrated path; approving without limitations would overclaim | Original 36/36, candidate 36/36, corpus 7/7, Option A v2 hash matched (all re-verified here where applicable) |
| P37 owner-led amendment review | Owner-led exploratory amendment V1 | Defensible exploratory basis with limitations; not independent validation; loopholes (owner dedup denominator, phase separability, `__pycache__`, post-output tuning) named with mitigations | Hashes as in §1 |
| Progress 48 review | `engine_snapshot_v3_candidate` (evidence bridge) | **DO NOT FREEZE** — reproduced defects can manufacture kernel VIOLATED and survives-with-independent-evidence from false/fabricated inputs; bridge not wired to any CLI entrypoint | Manifest `8eb66df6…a00614`, 37/37 OK recorded |
| Progress 51 re-review | `engine_snapshot_v4_candidate` | **DO NOT FREEZE v4** — new P0 false-violated paths (negated/bounded/attributed numerics) and fabricated typed evidence still manufactures survival | Manifest `fedd98d1…20c9`, 37/37 OK recorded |
| Progress 52 review | v5 candidate (formal methods) | **DO NOT FREEZE** — ordinary paraphrases manufacture `proven_violated` in four classes; registry forgery manufactures survival; independent precision/agreement/fidelity NOT EVALUABLE | Manifest `4fcad91d…5d95`, 38/38 OK recorded; suite 555 passed local, not CI |
| Progress 53 self-review | v6 candidate (semantic) | **DO NOT FREEZE v6** — fresh paraphrases in same classes still manufacture proven/survival verdicts (bounds, attribution, negation/withdrawal, modality, registry); list-based gates leak the next synonym | 229 synthetic probes; suite 607 passed local, not CI (recorded) |
| Progress 284 (§7) | China semantic layer + parser | Semantic capability claim **rejected** (FAIL verdict); candidate parser/abstention fix measured in-sample/synthetic only, not frozen | Frozen/dev/China hashes verified before/after per report |
| Recovery audit 2026-12-17 | Whole-project evidence state | G3 root cause = page furniture; IR2023 no freeze approved / held-out unresolved / protocol unsigned in governing repo record; fresh-eval hash mismatch (protocol vs at-run); "300 in CI" not citable (ENG-020 open, conflict unresolved) | Read-only audit; no code/dispatch/model calls |

- Review file hashes computed: P37 pre-refreeze review
  `fc202da58f91202f8b5544bd0a18a2ec8286b1f2fd4446cabe4e6840690ce72e`;
  Progress 48 review
  `c647d306826a28e7442ad04ef83517297b2b3b03dd58f8c4381b6576f2da1f57`;
  Progress 51 re-review
  `f3627e2d7403016cb330658fcd17eab09960cf521382e216eac2c3992a72af5e`;
  Progress 52 review
  `458f7366a5efc29c14fda6599f8b85e154e8f4435b3e2988b950de99ea149b88`;
  Progress 53 self-review
  `32f1d03d0f29a36de481280c290e9027ac1130c8619b0783ca371c6b74244b71`.
- Pattern across P48→P53, as recorded by the reviewers themselves:
  each fix closed the enumerated repro strings and the next review
  found fresh paraphrases in the same defect classes manufacturing
  false demonstrated/survival verdicts. No candidate in that chain
  was frozen as an evaluation baseline on the strength of these
  reviews. Later iteration reports (progress54–282) exist in the
  tree as reports/snapshots; reconciling each intermediate version
  was outside this stage's named scope, and no claim about them is
  made here beyond the endpoints reconciled above (Netherlands
  v231 diagnostic §8, Progress 283/284 §§5–7).
- **Status: valid as reviews; P48/P51/P52/P53 candidates rejected
  for freeze; P37 candidate approved only as an exploratory basis
  with limitations.**

## 14. Cross-experiment reconciliation — what the evidence does and does not support

Supported, within scope:
1. Deterministic plumbing and provenance where snapshots/manifests
   exist: P37 G1 corpus hashes, P37 G2 raw outputs, Decision D and
   Historical v1/v2 manifests, V5 snapshot, frozen deterministic
   hash, and China extraction all re-verified by hashing for this
   stage (manifest entries: P37 original 36/36, P37 candidate
   36/36, Decision D snapshot 21/21, Decision D run 22/22,
   Historical v1 28/28, Historical v2 8/8, V5 snapshot 22/22).
2. Fail-closed proven surfaces returning nothing false **and**
   nothing true on real documents: P37 G2 0 demonstrated /
   6,313 UNKNOWN; Decision D/Historical 0 demonstrated;
   Netherlands proven TP 0 / FP 0 (precision undefined 0/0);
   China unseen 0 findings; deterministic layer 0 PROVEN at freeze.
   Abstention is measured; discovery is not.
3. Candidate generation without identity/attribution floods or
   mislabels: P37 5,619 raw candidates; Japan deterministic flood
   142 → 3 in-sample after identity fixes; Netherlands queue
   P@20 0/20 strict single-reader; China semantic layer actor
   false relationships 16/18 synthetic.
4. Stage 1 verbatim extraction is close to but below its gate:
   G3 failed three times (6.06%, 5.24%, 6.91% vs ≤5%, cap
   198/200); page furniture is the dominant recorded mechanism;
   cleaned-canonical counterfactual explains, does not pass.
5. Synthetic performance is real but synthetic: fresh validation
   10/14 with pairing 16/40 is the honest synthetic headline;
   v4 14/14 and planted-fixture 18/18 + 9/9 are in-sample-family /
   planted-salience results.

Not supported by any experiment reconciled here:
- Independent real-document discovery precision, recall,
  specificity, correct-abstention rate, inter-rater agreement, or
  extraction fidelity (every such metric is NOT EVALUABLE, owner/
  author-adjudicated, single-reader, or in-sample). NOT EVALUABLE
  is not a pass, and 0/0 precision is undefined, not 0% or 100%.
- Historical forecasting / predictive accuracy (Stage B sealed and
  unrun in both v1 and v2; v2 passed candidates unadjudicated).
- Semantic/structural discovery as claimed (Progress 284 FAIL
  verdict; P37 forensic graph starvation; Netherlands lexical
  mechanism labels).
- Run 27 capability or completion claims (indeterminate in-repo).
- Production/GA/demo-ready status, CI test passage, or
  held-out status for any corpus (none certified held-out;
  ENG-020 open; tests recorded local throughout).

Open gates that remain owner decisions (recorded, not taken here):
independent analyst/fidelity recruitment and labelling for P37/
Decision D/Historical; V5 signing/acquisition/run; Stage 1 new cap
+ cleaned-canonical adoption + larger preregistered G3 run;
IR2023 freeze/held-out/protocol decisions; unseen-document
evaluation of the frozen deterministic hash beyond China n=1 with
labels fixed before outputs; semantic representation/attribution
redesign before any renewed capability claim.

## 15. Files read for this reconciliation

Primary: `recovery_inventory_2026-12-19/REPORT.md`;
`progress37/` protocol, freeze, G1 acquisition/acceptance/closeout,
Option A v2 signing close-out, owner-led amendment, pre-refreeze
and owner-led adversarial reviews, Assignment B v2 (head),
G2 results, G2 forensic diagnosis (head);
`decision_d/` freeze record, run report, run config, owner review;
`historical_policy_event_v1/` protocol, summary, cutoff, owner
assessment; `historical_policy_event_v2/` README, completion
report, summary.json;
`evaluations/unseen/china_arms_control_2025/` report, pre-run
manifest; `china_dev_2026-12-19/REPORT.md`;
`progress283/` report, phase 1 preregistration/scoring/freeze
hashes, review A; `final_orders_2026-12-19/REPORT.md`;
`followup_2026-12-19/REPORT.md`; `devphase_2026-12-19/REPORT.md`;
`progress284/REPORT.md`; `realdoc_nl2035/REALDOC_NL2035_REPORT.md`;
`eval_realdoc/RESULTS.md`;
`docs/engineering/EXPERIMENT_AND_BENCHMARK_LEDGER.md`,
`RECOVERY_AUDIT_2026-12-17.md`, `REPRODUCIBILITY_BENCHMARK_REPORT.md`,
swarm record (head), `docs/experiments/run27-pilot-runner-draft-20261211.md`
(head); `docs/hs3-stage1-pilot/G3_ARTIFACT_AUDIT_AND_REVISION2.md`,
`CLEANED_CANONICAL_G3_COUNTERFACTUAL.md` (head);
`freeze_2026-12-19/FREEZE_RECORD.md`;
`validation_v5/` freeze record, exposure audit, document selection,
protocol (head/gates); `validation*/RESULTS.md` (×5);
`examples/README.md`; adversarial reviews P48/P51/P52/P53 (heads/
full as noted in §13).

Not read / not reconciled in this stage: intermediate
progress36–282 iteration reports and snapshots beyond the named
endpoints; sealed keys/mappings (existence and hashes recorded
where the source files record them; contents not used); raw model
records outside the project tree (pilot/fixtures downloads);
analyst packets' contents beyond design/counts. No existing file
was modified, deleted, committed, or pushed; the only write is
this document.
