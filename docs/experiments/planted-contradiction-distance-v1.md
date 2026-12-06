# Planted Contradiction Distance Experiment v1 (Frozen)

**Status:** protocol frozen; no model calls dispatched  
**Protocol branch:** `experiment/planted-contradiction-distance-v1`  
**Base:** `main` at `45152d3059df90c5264623d3df1fd3085e8a3c89`  
**Purpose:** isolate whether the production chunked red-team candidate-generation stage retrieves and pairs explicit contradictory claims as their document distance increases. This is not a full-pipeline evaluation.

## Scope and isolation

- Use the same cleaned NDS source text and the same production chunking implementation/configuration as the reference run.
- Run only the red-team candidate-generation agent in chunked mode. Do not run Pass 1, verification, judging, scenario generation, ranking, or the rest of the 34-call pipeline.
- Run a matched whole-document red-team candidate-generation comparison for every planted contradiction copy.
- Keep every planted sentence, modified document, and plant label outside the gold set, production prompts, and production data. Store them only as experiment fixtures/artifacts.
- Record source hash, each modified-document hash, exact insertion offsets, resulting chunk IDs, actual chunk lengths/overlap, model ID, prompt hash, raw response, parsed candidates, and call-level status.
- No production prompt, gate, model assignment, or pipeline behavior may be changed to improve plant detection during this experiment.

## Plant matrix

Create **12 planted copies**: three distinct contradiction types at each of four distance bins. Each contradiction must be direct, unhedged, same-actor/same-policy-scope, and impossible to reconcile by time or jurisdiction. Avoid numbers, totals, subsets, forecasts, aspirations, conditions, and modal language that could turn the pair into a scope or part-whole ambiguity.

Plant types:
1. **Direct negation:** insert an unequivocal sentence that explicitly negates an existing categorical commitment, e.g. a direct “will not” against an existing “will” commitment.
2. **Mutually exclusive action:** insert an unequivocal commitment that the same actor will perform an action the source explicitly says it will not perform, with the same target and scope.
3. **Mutually exclusive policy state:** insert an unequivocal statement that the same policy is both categorically adopted and categorically prohibited, with no temporal or conditional qualifier.

The final exact sentences must be selected from claims actually present in the frozen cleaned NDS source and reviewed before dispatch. The examples above define logical form, not authorization to invent source claims. No plant may rely on a numeric mismatch.

Distance bins (measured between the source claim and inserted contradiction in the exact cleaned document string):
- **Same paragraph:** under 500 characters apart, both remain in the same paragraph.
- **Same chunk:** at least 500 characters apart, but both map to the same production Pass 2 chunk.
- **Adjacent chunks:** claims map to immediately adjacent Pass 2 chunks and not the same chunk.
- **Far:** more than 30,000 characters apart. At a 16,000-character Pass 2 chunk ceiling with 1,280-character overlap, they cannot share a Pass 2 chunk.

Each of the three plant types appears once in each distance bin, giving 3 × 4 = 12 planted copies.

## Controls

Create three compatible-insertion controls, one per plant style. Each insertion must be syntactically and stylistically similar to its paired contradiction plant but fully compatible with the existing source claim. Include one unmodified source document as a negative control. Run each control three times in chunked candidate-generation mode. Controls are never added to gold data.

## Repeats and workload

- Chunked mode: three independent repeats for each of the 12 planted copies, three compatible controls, and the unmodified source. Expected total: 48 document-runs. The expected cost is approximately **180 red-team generation calls**, subject to the actual number of production chunks and any explicitly logged retry/failure. Record actual calls, not the estimate.
- Whole-document comparison: three independent repeats for each of the 12 planted copies, giving **36 whole-document generation calls**. Do not run whole-document calls for the controls unless separately authorized.
- No best-of-N selection, retries hidden from the count, or dropping failed repeats. Failed/incomplete outputs remain in the denominator and are reported separately.

## Frozen predictions

Before inspecting any generated response:
1. **Chunked mode:** detects at least 2 of 3 plants in each near bin (same paragraph and same chunk), and detects at most 1 of 3 plants in the far bin.
2. **Whole-document mode:** detects at least 2 of 3 plants in every distance bin.
3. **Controls:** no contradiction candidate attributable to any of the three compatible insertions; the unmodified document produces no plant-related candidate.

A detection requires a candidate that identifies the planted claim pair and states the contradiction. A topical mention, one-sided quote, unrelated contradiction, or title-only resemblance is not a detection. Report both candidate detection and quote-grounded detection separately. A quote-grounded detection requires both planted statements to be reproduced as exact contiguous source spans after the declared normalization, with neither span stitched across non-adjacent source text.

## Analysis

Report per plant, distance bin, mode, and repeat:
- call status (success, failed, truncated, malformed);
- candidate detected (yes/no);
- both planted claims identified (yes/no);
- quote-grounded detection (yes/no);
- candidate text and exact evidence spans;
- chunk IDs and source offsets for each claim;
- model and prompt identity.

Primary comparison is detection rate by distance for chunked versus whole-document mode. The experiment speaks to retrieval/pairing across chunk boundaries only. It does not establish overall production recall, precision, or end-to-end pipeline performance.

## Stop conditions

Stop before model calls if any plant can plausibly be reconciled by scope, time, modality, actor, or part-whole interpretation; if a distance placement does not match the production chunker; if controls are not compatible; or if any planted material leaks into production prompts or the gold set. Re-freeze the protocol with a new version rather than silently editing this one after outcomes are visible.
