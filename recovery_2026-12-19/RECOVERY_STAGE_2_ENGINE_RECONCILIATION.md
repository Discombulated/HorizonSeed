# Recovery Stage 2 — Engine reconciliation
Line 1: Worst number: GitHub main engine is 19 files vs live local 44; 25 live modules absent from GitHub, 13 of 19 shared modules differ, only 6/19 identical. Tests: GitHub 11 vs local 107, 96 local-only, 8/11 shared differ.
Line 2: False/overclaimed corrected: no single authoritative engine exists across all layers; live engine equals v236 snapshot exactly (44/44 identical) but deterministic numeric layer lives outside the engine package in three versions (frozen 895b016a, development 24dbeb92, candidate 76da3693), and semantic capability claim failed Progress 284 adversarial validation.

## Isolated remote inspection
Fresh clone at `~/horizonseed-recovery-2026-12-19/github_clone` (outside workspace; original untouched).
- GitHub main HEAD `6450d5205290950228a73b71d4fb31c7553daa8f`, 208 tracked files.
- Local HEAD d92f7c0 is not an object in the fresh clone; remote hs3-stage1-pilot-runner is d5305207 — local pilot branch diverged/never pushed in current form.
- Local origin/main dc31276 is stale.

## Content comparison (SHA-256)
Live engine (`horizonseed_engine/`, 44 files) vs GitHub main engine (19):
- Identical 6, changed 13 (__init__, claims, cli, extraction, feasibility, ingestion, model_client, pairing, pipeline, records, server, validator, verification), GitHub-only 0.
- Live-only 25: adversarial_verification, analyst_queue, auth, clearance, discovery, evidence_bridge, fidelity_gate, formal, hypothesis_generation, incompatibility, integrated_pipeline, model_extraction, proof_eligibility, semantics, reasoning/ (11 files).
Live tests (107) vs GitHub tests (11): identical 3, changed 8, local-only 96, GitHub-only 0.
Live vs snapshots: progress37/engine_snapshot 36 common/17 identical; v2 candidate 36/32; progress281 v235 43/37 (+proof_eligibility new); progress282 v236 44/44 identical — live engine IS the v236 candidate, byte for byte.

## Deterministic layer (separate from engine package)
- Frozen `china_dev_2026-12-19/deterministic_checks.before.py` SHA-256 895b016a…40a4 (unseen-China baseline, immutable).
- Development `progress283/phase1/deterministic_checks.py` 24dbeb92…c623 (table gate + semantic tension layer; China in-sample).
- Candidate `progress284/candidate/deterministic_checks_candidate.py` 76da3693…c11 (parser sign/percent fixes + epistemic guard; synthetic in-sample measured, not merged/frozen).

## Authoritative-version decision
No single authoritative version is defensible:
- Best recoverable development baseline: live engine = v236 snapshot (44 files) + tests_engine (107), because byte-identical snapshot exists and 1,080 local tests were reported (local, not CI, ENG-020 open; not rerun in recovery).
- Best documented experimental baseline: frozen deterministic 895b016a for numeric checks (only version with a controlled unseen run: China 0 findings); development 24dbeb92 / candidate 76da3693 are in-sample improvements, not validated replacements.
- Best evaluation evidence: none establishes real-document precision/recall (NOT EVALUABLE; proven precision undefined 0/0 on China/Netherlands/P37).
- GitHub main represents an early 2026-12-17 upload, superseded in every shared module that changed; it is provenance, not current code.
- Known limitations: semantic layer keyword/domain matching (actor false 16/18 synthetic, dependency paraphrase 9/9 missed, Progress 284 verdict FAIL); parser retains 107/152 synthetic true rows; wrapper/proof eligibility unified in v236 but recall on varied phrasing 0/24 synthetic; CI unverified.
