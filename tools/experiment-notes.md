# Run 27 six-call prompt comparison

## Frozen protocol
- Input: Run #27 artifact, source run 47562524391.
- Extracted-text SHA-256: 42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb
- Trace SHA-256: 1e32c8cd163d31dba5f8c4bcc0f94a8cf1cfec18883eb703fc779b809f5f95bf
- Model recovered from Run #27 red-team trace: NVIDIA Nemotron 3.5 Super VL 120B.
- Six sequential calls, temperature 0.0, max output 16,384 tokens, no retries: three per arm.
- Every call records temperature, top_p (omitted/provider default), seed (not set), prompt hash, finish reason, token usage and elapsed time. These are request settings, not proof of deterministic hosted inference.
- The production red-team detector defaults to temperature 0.0 (unless HORIZONSEED_RED_TEAM_TEMPERATURE overrides it). Pass 1 and the other Pass 2 agents use temperatures in the 0.2-0.4 range. This comparison is specifically for the red-team agent and cannot establish whole-pipeline stability.
- Arm A: generic class definitions only; no NDS-specific claims, actors, phrases, or gold IDs.
- Arm B: existing ADVERSARIAL_PROMPT_TEMPLATE_REDTEAM loaded from app.py and formatted with Run #27 Pass 1 context; template itself unchanged.
- No pipeline stages, gates, model assignments, or production state are invoked.

## Gold set
- Canonical gold file: tools/nds_gold_set.json, source claude_gold_set_v1.
- G1: Class A, strict detector fit possible (arguable; could be B).
- G2: Class B, strict detector fit poor.
- G3: Class C, strict detector fit poor.
- G4: Class D, strict detector fit poor.
- N1 and N2 are negative controls. Any matching finding is a false positive.
- G2 evidence quote 1 is on PDF page 6 although its sentence begins on page 5. Quote matching must use the full normalised extracted document text, never page-isolated text.
- Page convention and memo text-layer verification requirements are recorded in the gold JSON.
- Quote overlap is mechanical evidence only. A gold hit still requires at least two cited evidence quotes and human confirmation that the finding states the same underlying tension. Do not equate quote overlap alone with semantic correctness.

## Pre-registered predictions
- Arm B: at most G1 is eligible under strict contradiction semantics; expected 0-1/4. Judge it on G1 and false positives, not generic four-item recall.
- Arm A: at least 2/4 if chunk-local evidence pairing is a major limit.
- Arm A false positives: predict roughly 1-2 unsupported or overcalled findings per repeat; report actual count per run and adjudicate, do not treat raw candidate count as FP count.
- Run #26 overlap: predict at least one of its two finding themes will recur in at least one Arm A repeat. More specifically, expect 0-1/3 repeats to reproduce the 5%-versus-3.5% part-whole false alarm and 1-2/3 to reproduce the burden-sharing/capability-feasibility theme. Count semantic overlap only after blinded adjudication.
- Report all three repeats separately. Do not select the best repeat.
- For each gold item, report k/3 repeats with a qualifying finding per arm, not a single best-run score.
- N1 and N2 remain negative controls; either match is a false positive.

## Run-to-run comparison still required
Run #26 and Run #27 used identical extracted-text hashes and identical app.py blob SHA. Their traces diverged from Pass 1 onward (226 vs 181 extraction events; 47 vs 41 created cards; 37 vs 34 API calls; 2 vs 0 final findings). The traces do not record per-call temperature, top_p, seed, finish reason or usage. The code default for the red-team detector is temperature 0.0, but the historical run-specific environment override is not recorded, so the effective historical value cannot be proven from the trace alone.
Compare Run #26 and Run #27 trace prompt hashes, model settings, input hashes, API finish reasons/usage, and candidate-stage outcomes. Identical app.py blobs alone do not establish identical runtime requests.


## Semantic adjudication implementation
The audit script now performs a separate, blinded structured adjudication using
`nvidia/nemotron-3.5-lightning-30b-a3b` at temperature 0.0. Generation prompts
do not receive the gold set. Each generated finding is adjudicated independently
against G1-G4 and N1-N2. Only explicit source-evidence fields are considered;
candidate quotations must also occur in the full normalized extracted document.
Title/description/rationale echoes cannot satisfy the evidence requirement.

The judge returns item-level hit/miss/false-positive/ambiguous decisions,
confidence, matched gold evidence, matched candidate quotations and rationale.
A claimed hit is downgraded to ambiguous unless at least two distinct gold
quotes and two distinct source-grounded candidate quotes are identified.
Arm B is scored only against G1 under strict contradiction semantics; G2-G4
are marked not eligible, not misses. Arm A is eligible for all four classes.
Negative-control matches are counted as false positives. Precision is reported
with lower/upper bounds so ambiguous findings are not silently discarded.
Raw judge prompts' hashes, responses, parsed decisions, model and timing are
retained in the artifact.

This is automated semantic adjudication, not ground truth. The judge can be
wrong; ambiguous cases and raw evidence remain reviewable. The experiment
tests detector prompts on a frozen full document and does not establish
whole-pipeline stability, because Pass 1 and other production stages are not
repeated in this harness.
