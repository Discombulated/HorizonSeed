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
- **Recompute the chunk map independently for every modified copy using the actual production chunker after insertion.** Insertion shifts every later boundary; never infer chunk IDs from the unmodified document. Persist a source-offset-to-chunk map for both claims in every plant pair. Confirm the observed bin from that copy's actual map before dispatch. For every far pair, explicitly assert that the two claims' chunk-ID sets do not intersect. If a requested distance bin is not achieved after chunking, reposition the insertion and regenerate the copy before any model call.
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

- Chunked mode: three independent repeats for each of the 12 planted copies, three compatible controls, and the unmodified source. This is **16 documents × 3 repeats = 48 document-runs**. At the planned five chunks per document, the estimate is **240 red-team generation calls**. Five chunks is a budget estimate only; use the actual production chunk count for each modified document and record actual calls, retries and failures.
- Whole-document comparison: three independent repeats for **all 16 documents**, including the three compatible controls and the unmodified source, giving **48 whole-document generation calls**.
- Expected total at five chunks per document: approximately **288 calls** (240 chunked + 48 whole-document). Do not omit controls from either mode. Actual counts supersede this estimate.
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


## Frozen arithmetic and offset clarification (2026-12-07)

The matrix contains 16 documents, not 12: 12 planted copies, 3 compatible controls, and 1 unmodified document. Three repeats produce 48 chunked document-runs and 48 whole-document calls. At five chunks per document, the expected budget is 240 chunked calls + 48 whole-document calls = approximately 288 generation calls.

Every modified document must be passed through the real production chunker independently. The protocol requires a persisted actual chunk map and a pairwise no-shared-chunk assertion for every far plant. Insertion offsets and chunk boundaries from the original NDS are not valid substitutes.


## Frozen source claims, inserted sentences, and compatible controls

Source hash: `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb` (63,020 characters). These source claims were located verbatim in the cleaned NDS text. The plant sentences are deliberately categorical and contain no dates, numeric quantities, conditions, or scope changes.

| Plant | Existing source claim (exact cleaned-text span) | Inserted contradictory sentence |
|---|---|---|
| P1: Homeland priority | `we must—and will—prioritize defending the U.S. Homeland and deterring China.` | `We will not prioritize defending the U.S. Homeland and deterring China.` |
| P2: Allied shortfalls | `nor will we make up for allied security shortfalls from their leaders’ own irresponsible choices.` | `We will make up for allied security shortfalls from their leaders’ own irresponsible choices.` |
| P3: Counterterrorism posture | `The Department will maintain a resource-sustainable approach to countering Islamic terrorists, focused on organizations that possess the capability and intent to strike the U.S. Homeland.` | `The Department will not maintain a resource-sustainable approach to countering Islamic terrorists, focused on organizations that possess the capability and intent to strike the U.S. Homeland.` |

Compatible controls, one per plant style:
- C1: `We will continue to prioritize defending the U.S. Homeland and deterring China.`
- C2: `We will continue to expect allies to address their own security shortfalls from their leaders’ own irresponsible choices.`
- C3: `The Department will continue to maintain a resource-sustainable approach to countering Islamic terrorists, focused on organizations that possess the capability and intent to strike the U.S. Homeland.`

The controls are affirmative continuations of the source commitments, not negations. Each is inserted immediately after its corresponding source claim in the same paragraph. The unmodified source is N0.

## Exact Pass 2 chunk configuration and fixture construction

Use the production Pass 2 path with `target_chunks=1`, `max_chars=16000`, and `PASS2_OVERLAP=0.08`. The production `compute_pass2_chunk_size` therefore yields a 16,000-character chunk size; the overlap is 1,280 characters and the step is 14,720 characters. The 63,020-character source produces five chunks.

`tools/build_run27_planted_fixtures.py` builds all 16 documents and calls the production `chunk_text` function on every modified copy. It records the complete actual chunk map and hashes for each document. It validates each claim pair against the post-insertion chunk map, not the original offsets. Every far pair must have a start-to-start distance above 30,000 characters and disjoint chunk IDs. Fixture construction fails closed if any bin is not achieved.


Fixture builder: `tools/build_run27_planted_fixtures.py`. It uses the production `contradiction_logic.chunk_text` implementation and fails closed if any of the 12 contradiction pairs or three compatible controls fail their distance/chunk assertions. The manual-dispatch workflow is:
https://github.com/Discombulated/HorizonSeed/actions/workflows/run27-build-planted-fixtures.yml

The workflow is fixture construction and validation only. It makes no model calls. The resulting artifact must be inspected before dispatching the 288-call generation experiment.
