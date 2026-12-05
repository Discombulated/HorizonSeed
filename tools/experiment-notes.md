# Run 27 six-call prompt comparison

## Frozen protocol
- Input: Run #27 artifact, source run 47562524391.
- Extracted-text SHA-256: 42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb
- Trace SHA-256: 1e32c8cd163d31dba5f8c4bcc0f94a8cf1cfec18883eb703fc779b809f5f95bf
- Model recovered from Run #27 red-team trace: NVIDIA Nemotron 3.5 Super VL 120B.
- Six sequential calls, temperature 0.0, max output 16,384 tokens, no retries: three per arm.
- Every call records temperature, top_p (omitted/provider default), seed (not set), prompt hash, finish reason, token usage and elapsed time. These are request settings, not proof of deterministic hosted inference.
- The production red-team detector defaults to temperature 0.0 (unless HORIZONSEED_RED_TEAM_TEMPERATURE overrides it). The two other Pass 2 agents use 0.3 and 0.4; the critical analyst fast/thorough temperature is 0.2/0.3. This comparison is specifically for the red-team agent.
- Arm A: generic class definitions only; no NDS-specific claims, actors, phrases, or gold IDs.
- Arm B: existing ADVERSARIAL_PROMPT_TEMPLATE_REDTEAM loaded from app.py and formatted with Run #27 Pass 1 context; template itself unchanged.
- No pipeline stages, gates, model assignments, or production state are invoked.

## Pre-registered predictions
- Arm B: at most G1 is eligible under strict contradiction semantics; expected 0-1/4. Judge it on G1 and false positives, not generic four-item recall.
- Arm A: at least 2/4 if chunk-local evidence pairing is a major limit.
- Arm A false positives: predict roughly 1-2 unsupported or overcalled findings per repeat; report actual count per run and adjudicate, do not treat raw candidate count as FP count.
- Run #26 overlap: predict at least one of its two finding themes will recur in at least one Arm A repeat. More specifically, expect 0-1/3 repeats to reproduce the 5%-versus-3.5% part-whole false alarm and 1-2/3 to reproduce the burden-sharing/capability-feasibility theme. Count semantic overlap only after blinded adjudication.
- Report all three repeats separately. Do not select the best repeat.
- N1 and N2 remain negative controls; either match is a false positive.

## Gold class mapping supplied by the user
| Gold | Class | Expected detector fit |
|---|---|---|
| G1 | A: internal contradiction (arguable; could be B) | Arm B eligible; Arm A eligible |
| G2 | B: structural tension | Arm A eligible; Arm B not eligible |
| G3 | C: unsupported assumption | Arm A eligible; Arm B not eligible |
| G4 | D: feasibility gap | Arm A eligible; Arm B not eligible |

Class scoring is separate from quote-overlap scoring. The private nds_gold_set.json is not present in the Run #27 artifact or repository, so this harness preserves exact prompts and raw outputs but does not invent gold quotes or claim automated two-quote overlap scores. Assess each output against the gold item's own class and evidence definition. If the exact gold file is restored, add normalized quote-overlap and candidate-ID/stage scoring as a separate evaluator.

## Run-to-run comparison still required
Run #26 and Run #27 used identical extracted-text hashes and identical app.py blob SHA. Their traces diverged from Pass 1 onward (226 vs 181 extraction events; 47 vs 41 created cards; 37 vs 34 API calls; 2 vs 0 final findings). The traces do not record per-call temperature, top_p, seed, finish reason or usage. The code default for the red-team detector is temperature 0.0, but the historical run-specific environment override is not recorded, so the effective historical value cannot be proven from the trace alone.
Compare Run #26 and Run #27 trace prompt hashes, model settings, input hashes, API finish reasons/usage, and candidate-stage outcomes. Identical app.py blobs alone do not establish identical runtime requests.
