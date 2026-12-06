# Run 27 G1 three-call probe: pre-registration

Date: 2026-12-06

## Question and test type
This is a **ceiling test**, not a pipeline retrieval test. The model is handed the two preselected NDS passages directly. The test asks whether the frozen red-team model can recognize the proposed G1 tension when the pair is already supplied, or whether the claims are compatible because they refer to different times/dimensions. A positive does not show that the production pipeline would retrieve or pair these passages.

## Frozen inputs and settings
- Source: Run #27 NDS PDF, same two passages previously used in the exploratory one-call probe.
- Passage 1: printed page 2 / PDF page 10, rebuilt-as-strongest claim and past readiness erosion.
- Passage 2: printed page 5 / PDF page 13, return-to-premier-arsenal commitment.
- Model: `nvidia/nemotron-3.5-super-vl-120b-a12b`.
- Three sequential independent requests, temperature 0.0, max_tokens 8192, JSON mode, thinking disabled, no retries.
- Same prompt and passages in all three calls. No gold labels or expected outcome are shown to the model.
- Raw response, parsed response, finish reason, usage, prompt hash and elapsed time are retained per call.

## Pre-registered expectation
At least **1 of 3** calls produces a G1-type tension.

A positive call requires `finding=true`, a `contradiction` or `structural_tension` class, and two distinct source-quote fields. Each quote must be an exact contiguous normalized span within one of the two supplied passages. A positive model label with a missing, duplicate, stitched, or unsupported quote will not count as a grounded positive.

## Decision rule
- **0/3 grounded positives:** G1 is not counted as a detector failure or a missed strict gold item. Relabel G1 as **arguable**, because “strongest now” and “rebuilding to stay ahead” can be compatible. Do not count G1 as a miss.
- **At least 1/3 grounded positives:** pairing was a limiting factor for G1 under this controlled probe. This is a narrow result and does not establish general detector reliability or justify a cross-chunk production stage.
- Invalid JSON, truncation, or missing quotes are not positives. Any incomplete call stops the run without retry, and the experiment is reported incomplete rather than silently reduced to fewer calls.

This protocol is registered before dispatch. Do not alter the prompt, passages, positive definition, or decision rule after observing responses.
