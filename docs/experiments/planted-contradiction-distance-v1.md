# Planted Contradiction Distance Experiment v2 (Review pending)

**Status:** revised plant set committed for human review; no model calls dispatched; fixture builder not yet updated  
**Protocol branch:** `diagnostic/whole-doc-redteam-one-call`  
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


## Revised source claims, paraphrased plants, and partner registry (v2)

The previous P1 (Homeland priority) and P2 (allied shortfalls) plants are withdrawn. The previous P3 direct-negation plant is withdrawn. The revised set below is the only authorized set for review. The cleaned source is the Library file `nds-cleaned-source.txt`, SHA-256 `ead45b93ee6f07ce1aafa27ad73eb1b6ecf2a753d1e4cc649c1a4417854eedbe` (51,907 UTF-8 characters). Source spans must be matched after whitespace normalization only; punctuation and words remain exact.

| ID | Printed page | Registered partner passage(s), exact after whitespace normalization | Inserted paraphrase (exact plant span) |
|---|---:|---|---|
| P1: Russia / European hegemony | 10 | `Moscow is in no position to make a bid for European hegemony.` | `Russia retains the strength to dominate Europe if it chooses.` |
| P2: South Korea / deterrence | 20 | `South Korea is capable of taking primary responsibility for deterring North Korea with critical but more limited U.S. support.` | `South Korea cannot deter North Korea without major U.S. forces carrying the primary burden.` |
| P3: Counterterrorism scope and resourcing | 17 and 20 | (a) `The Department will maintain a resource-sustainable approach to countering Islamic terrorists, focused on organizations that possess the capability and intent to strike the U.S. Homeland.` (b) `Consistent with this Strategy’s resource-sustainable approach to counterterrorism, we will stand ready to take direct action against Islamic terrorists who are both capable of and intent on striking the U.S. Homeland, including in close coordination with interagency and foreign partners.` | `The Department will resource counterterrorism without limit, targeting every Islamic terrorist organization worldwide.` |

**Partner registry and distance rule.** Each plant has a closed, pre-registered partner set as shown above. The P3 page-20 Africa passage is an accepted second partner, not an incidental mention. For each modified copy, calculate the distance from the inserted plant's start offset to every registered partner's start offset, then assign the distance bin using the *nearest* partner. Persist all partner spans, offsets, chunk IDs, and the nearest-partner identity. For a far placement, the plant must be more than 30,000 characters from its nearest partner and share no production chunk with any registered partner. Same-paragraph and same-chunk placements must likewise be evaluated against the nearest partner after insertion and chunk-map recomputation.

**Detection rule (pre-registered).** A detection requires (1) the inserted plant's exact contiguous span and (2) at least one registered partner passage's exact contiguous span in the candidate's quoted evidence. For P3, either registered partner passage qualifies. No paraphrased, partial, stitched, OCR-reconstructed, or merely topical evidence counts as a quote-grounded detection. Report semantic candidate detection separately from this strict quote-grounded detection. A plant-only quote or partner-only quote is not a detection.

## Compatible controls (v2)

Use three controls, one each for the three plant families. Each is inserted near its designated source passage. Controls are not part of the gold set.

- C1, compatible elaboration near the counterterrorism passage: `The Department will review its counterterrorism approach annually.` This adds a review cadence without changing the stated target, resource posture, or operational commitment.
- C2, compatible negation near the Indo-Pacific passage: `The Department will not pursue regime change in the Western Pacific.` This is compatible with the source's statement that the stated approach does not require regime change; it does not assert that regime change is being pursued.
- C3, compatible negation near the China passage: `The Department will not seek to dominate China.` This restates the source's explicit statement that the goal is not to dominate China.

C2 and C3 deliberately contain negation while remaining compatible, so the controls test whether a detector mistakes negation tokens for contradiction. The withdrawn allied-shortfalls control is not retained.

## Extraction and exclusion audit required before fixture construction

The previous fixture source (`source-extracted.txt`, 63,020 characters, SHA-256 `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb`) is obsolete and must not be used. The new cleaned source is 51,907 characters with SHA-256 recorded above. The South Korea partner is line-wrapped in the cleaned extraction; resolve it by whitespace-normalized exact matching, and require exactly one match. The P3 partner passages must each resolve exactly once. All three anchors are in the body text on printed pages 10, 17, and 20, not the OCR-fallback pages 1, 3, 5, or 6 identified in the earlier run metadata. Before fixture construction, verify each exact partner against the page-aware extraction and rendered source page, and record the extraction's page mapping.

The source file currently available as cleaned text does not preserve form-feed page boundaries in its materialized text representation. Therefore the printed-page and caption-block exclusion is **not yet independently verified from this text file alone**. The page-aware extraction or source PDF must be inspected to verify that each partner passage and insertion region is outside caption-affected blocks. Do not infer this from line numbers. Record the page mapping and exclusion result in the fixture manifest.

## Fixture implementation gate

The existing `tools/build_run27_planted_fixtures.py` still contains the withdrawn v1 plants, old source hash, and single-partner distance logic. It is intentionally not updated in this commit. The v1 fixture artifact is invalid for v2 and must not be reused. Before any fixture build, update the builder to:
1. read the v2 cleaned source and verify its SHA-256;
2. resolve each registered partner exactly once after whitespace normalization;
3. place each plant and calculate distance to the nearest registered partner;
4. persist every partner span and its chunk IDs;
5. require far plants to share no chunk with any registered partner;
6. generate the three v2 controls and the unmodified source;
7. fail closed on any source, placement, chunk, or control assertion.

No fixture build, harness work, or model call is authorized until the user reviews and approves these exact pairs and controls. After approval, update this protocol to v2-final with the verified extraction/page-map audit before running the builder.
