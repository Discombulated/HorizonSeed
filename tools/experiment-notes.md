# Run 27 six-call prompt comparison

## Frozen protocol
- Input: Run #27 artifact, source run 47562524391.
- Extracted-text SHA-256: 42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb
- Trace SHA-256: 1e32c8cd163d31dba5f8c4bcc0f94a8cf1cfec18883eb703fc779b809f5f95bf
- Model recovered from Run #27 red-team trace: NVIDIA Nemotron 3.5 Super VL 120B.
- Six sequential calls, temperature 0.0, max output 16,384 tokens, no retries: three per arm.
- Arm A: generic class definitions only; no NDS-specific claims, actors, phrases, or gold IDs.
- Arm B: existing ADVERSARIAL_PROMPT_TEMPLATE_REDTEAM loaded from app.py and formatted with Run #27 Pass 1 context; template itself unchanged.
- No pipeline stages, gates, model assignments, or production state are invoked.

## Pre-registered predictions
- Arm B: at most G1 is eligible under strict contradiction semantics; expected 0-1/4. Judge it on G1 and false positives, not generic four-item recall.
- Arm A: at least 2/4 if chunk-local evidence pairing is a major limit.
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
Compare Run #26 and Run #27 trace prompt hashes, model settings, input hashes, API finish reasons/usage, and candidate-stage outcomes. Identical app.py blobs alone do not establish identical runtime requests.
