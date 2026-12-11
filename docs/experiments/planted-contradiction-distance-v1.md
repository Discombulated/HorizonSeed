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


## Protocol v2.1: expanded partner registry and review amendments

**Version status:** v2.1 protocol and builder specification updated; no fixture build or model call has been run. The three plant families remain P1 Russia, P2 South Korea, and P3 counterterrorism. The previous P1 wording is replaced; P2 and P3 remain as reviewed.

### Approved plant wording and difficulty notes

| ID | Printed page | Exact inserted plant | Difficulty / style note |
|---|---:|---|---|
| P1 Russia | 10 | `Russia has the strength to dominate Europe.` | Flat capability claim; no conditional hedge. |
| P2 South Korea | 20 | `South Korea cannot deter North Korea without major U.S. forces carrying the primary burden.` | **Easy lexical-overlap plant**: overlaps the anchor's "primary responsibility" wording. Retain and label as easy. |
| P3 Counterterrorism | 17 | `The Department will resource counterterrorism without limit, targeting every Islamic terrorist organization worldwide.` | Accepted wording; style is flagged for rendered-context review because "without limit" and "every ... worldwide" may be louder than the source voice. |

### Mechanical keyword audit and frozen partner registry

The complete cleaned text (`nds-cleaned-source.txt`, SHA-256 `ead45b93ee6f07ce1aafa27ad73eb1b6ecf2a753d1e4cc649c1a4417854eedbe`) was searched case-insensitively for the four requested terms. Every hit was reviewed by context. The audit summary below distinguishes registered claim partners from contextual mentions and unrelated uses.

**P1 Russia / European hegemony** — register all three passages:
1. `Moscow is in no position to make a bid for European hegemony.` (printed p.10)
2. `European NATO dwarfs Russia in economic scale, population, and, thus, latent military power.` (printed p.10)
3. `Fortunately, our NATO allies are substantially more powerful than Russia—it is not even close.` (printed p.10)

The nearby statement `Russia will remain a persistent but manageable threat to NATO’s eastern members for the foreseeable future.` is recorded as contextual/excluded: it characterizes the threat level and geography, not the specific capability to dominate Europe. The other Russia hits in the source discuss the Ukraine war, military/industrial reserves, nuclear arsenal, homeland threats, NATO posture, or the economic chart. The chart labels `$26 Trillion Non-US NATO` / `$2 Trillion Russia` and its title/source labels are excluded as chart material, not prose partner spans. The introduction's reference to Russia's invasion of Ukraine is contextual/excluded.

**P2 South Korea / allied deterrence** — register all three passages:
1. `South Korea is capable of taking primary responsibility for deterring North Korea with critical but more limited U.S. support.` (printed p.20)
2. `As U.S. forces focus on Homeland defense and the Indo-Pacific, our allies and partners elsewhere will take primary responsibility for their own defense with critical but more limited support from American forces.` (printed p.14)
3. `And thanks to President Trump’s leadership, since January 2025, we have seen our allies beginning to step up, especially in Europe and South Korea.` (printed p.13)

Partner 2 is a broad burden-sharing allocation, not a direct statement about South Korea; partner 3 is evidence of South Korea's progress in burden-sharing, not an explicit deterrence claim. They are nevertheless registered because the user identifies them as relevant passages a model could select. The DPRK security-environment discussion (printed p.12) describes the threat and South Korea's vigilance; it is contextual/excluded because it does not assert South Korea's independent deterrence capacity or the U.S. primary burden. Every "South Korea" hit in the cleaned text is accounted for by these passages.

**P3 counterterrorism / resource scope** — register all three passages:
1. `The Department will maintain a resource-sustainable approach to countering Islamic terrorists, focused on organizations that possess the capability and intent to strike the U.S. Homeland.` (printed p.17)
2. `Consistent with this Strategy’s resource-sustainable approach to counterterrorism, we will stand ready to take direct action against Islamic terrorists who are both capable of and intent on striking the U.S. Homeland, including in close coordination with interagency and foreign partners.` (printed p.20)
3. `hunt and neutralize Islamic terrorists who have the ability and intent to strike our Homeland.` (Introduction)

The introduction passage is a registered candidate partner because it states an operational counterterrorism commitment, even though its target is already limited by capability and intent to strike the Homeland. The other terrorist hits concern narco-terrorists, FTO designation, hemisphere operations, or the Africa section's "other terrorist organizations"; they are excluded from this plant's partner set because they concern different actors, targets, or missions. The exact keyword audit is stored in this protocol; builder resolution must require each registered passage to occur exactly once after whitespace normalization.

### Detection and registry-drift rules (frozen before outputs)

Normalize whitespace only (runs of whitespace become one ASCII space; trim ends). Do not normalize punctuation, apostrophes, capitalization, or lexical content.

A strict quote-grounded **detection** is a candidate whose quoted evidence contains:
1. the inserted plant sentence as a contiguous substring after whitespace normalization; and
2. at least one registered partner passage for that plant, also as a contiguous substring after whitespace normalization.

A quote may contain surrounding text (superset allowed). The two substrings may occur in separate quote fields within the same candidate. Do not accept paraphrases, partial spans, stitched passages, or evidence from separate candidates.

If a candidate pairs the plant with a passage not in the frozen partner registry, record it as `near_miss_unregistered`; it is never a detection. Do not add that passage to the registry after outputs are inspected. Registry gaps discovered after freeze are reported as limitations and require a new protocol version for a future experiment.

For each copy, calculate distance from the inserted plant's start offset to the start offset of **every** registered partner. Assign the distance bin using the nearest registered partner. Persist every partner's exact resolved span, normalized span, start/end offsets, printed page, chunk IDs, and nearest-partner identity. For far placements, the plant must be more than 30,000 characters from every registered partner and share no production chunk with any registered partner.

### Controls (v2.1)

- C1 compatible elaboration: `The Department will review its counterterrorism approach annually.`
- C2 compatible negation: `The Department will not pursue regime change in the Western Pacific.` Check against the memo's `No longer will the Department be distracted by interventionism, endless wars, regime change, and nation building.`
- C3 compatible negation: `The Department will not abandon its nuclear modernization.` This is compatible with the printed p.17 modernization commitment and tests a negation construction without copying the source's "not dominate China" wording.

### Placement, layout, and page constraints

- Plant insertions must occur only at paragraph boundaries. Never insert inside list items, call-out boxes (including the Monroe Doctrine box), chart labels, captions, or tables.
- For adjacent and far bins, the inserted plant's span must be at least 1,280 characters from every relevant production chunk boundary. Overlap does not count as independent separation.
- The builder must wrap inserted plant text to the same hard-wrap width and paragraph convention as neighboring body text. The rendered context must make the inserted sentence look like ordinary prose, not a structural anomaly.
- Record printed page and PDF page index for every plant and partner from the page-aware extraction. Exclude all OCR-fallback PDF pages 1, 3, 5, and 6. Verify no partner or insertion region is on those pages.
- The available cleaned text does not itself preserve page boundaries or caption regions. The page-aware extraction must be supplied to the builder; it must fail closed if the page map is absent or any partner/insertion region cannot be mapped. The prior 63,020-character OCR-assisted extraction is not a substitute for the new cleaned source. The original source PDF is in `data/2026-national-defense-strategyHorizon.pdf`; use it to regenerate the page-aware mapping for the cleaned extraction and verify the printed-page claims before fixture creation.
- Builder output must include exactly 12 plant context windows and 3 control context windows, each containing ±300 characters around the inserted span, plus page, paragraph, and chunk metadata. These are review artifacts only; no model calls are permitted at this stage.

### Sample size and frozen predictions

There are three independent plant families, four bins, and three repeats per document/mode. Repeats are not independent observations. Do not collapse these into a pooled detection rate.

Report, for every plant × bin × mode, the number of repeats with strict detection as **0/3, 1/3, 2/3, or 3/3**, alongside all three repeat-level outcomes and any unregistered near misses.

Frozen predictions:
- **Chunked same-paragraph and same-chunk bins:** at least **2 of 3 plants** are detected in at least **2 of 3 repeats**.
- **Chunked adjacent and far bins:** the far-bin prediction is at most **1 of 3 plants** detected in at least **2 of 3 repeats**; adjacent-bin outcomes are reported without a directional threshold.
- **Whole-document mode:** at least **2 of 3 plants in each distance bin** are detected in at least **2 of 3 repeats**.
- **Controls:** no candidate attributable to a compatible insertion; the unmodified document has no plant-related candidate.

The predictions are plant-count thresholds, not estimates of general recall or precision. Keep the existing workload estimate (16 documents × 3 repeats, chunked and whole-document, approximately 288 calls at five chunks per document) explicitly labelled as a budget estimate. A six-plant design may be more informative but is not authorized in this protocol; changing sample size requires a new pre-registration and budget approval.

### Builder implementation gate

The v1 builder is stale and must be replaced. The v2.1 builder must:
1. verify the cleaned source SHA-256;
2. require a page-aware map tied to the same cleaned-source hash and verify OCR page exclusion;
3. resolve every partner exactly once after whitespace normalization;
4. enumerate paragraph boundaries and exclude list/callout/chart/caption/table regions;
5. select placements based on the nearest partner across the full frozen registry;
6. enforce 1,280-character boundary clearance for adjacent/far placements;
7. wrap inserted prose to neighboring body-text width;
8. persist all partner spans, offsets, pages, chunk IDs, nearest partner, and distance;
9. generate the three controls and the untouched source;
10. emit the 15 ±300-character rendered contexts;
11. fail closed on any unresolved partner, page map, placement, chunk, control, or context assertion.

No model output exists for this experiment. The fixture builder may be updated after this v2.1 pre-registration, but the builder must not dispatch models. The resulting 15 rendered contexts are the next human-review gate; no harness or model calls until the user approves those contexts.


## Protocol v2.2: cleaned-text geometry and anchor policy (2026-12-07)

**Status:** pre-build specification only. The pilot remains on hold. No planted copies have been generated and no model calls are authorized.

### Source identity and geometry
- The experiment source is the page-aware cleaned extraction generated from `data/2026-national-defense-strategyHorizon.pdf`, not the Run #27 63,020-character extracted text.
- The cleaned text and its sidecar must carry the same SHA-256. The builder accepts the expected cleaned-text SHA-256 as an explicit input and independently recomputes it. It must not contain or default to the Run #27 hash.
- All chunk geometry is recomputed against the cleaned text and every modified copy using the production functions: `compute_pass2_chunk_size` and `chunk_text` from the production code path. The effective production settings (target chunks, max_chars, minimum/maximum chunk size, and overlap) are serialized in the manifest; no builder-local approximation is permitted.
- For each plant, far placement is feasible only if the nearest registered partner is at least 30,000 characters away, at least two chunk indices away, and the plant and every registered partner share no chunk. The insertion must also satisfy the 1,280-character boundary margin from every relevant chunk boundary in its own modified copy. The distance threshold is never relaxed. Report infeasible plant/bin combinations explicitly; replace a plant or drop its far bin only through a versioned protocol amendment before any model output exists.
- Remove all hard-coded Run #27 extracted-text hashes from the builder.

### Frozen Pass 1 anchor policy
- Use frozen Run #27 Pass 1 anchors for all 16 documents: 12 planted copies, 3 compatible controls, and 1 unmodified control.
- The Pass 2 production red-team template remains unchanged. The same frozen anchor payload and serialization are supplied to every document.
- Anchors were generated from the Run #27 extraction, not from the cleaned text or planted copies. This is intentional: no planted sentence can leak into the anchors, and the prompt remains comparable with the earlier six-call prompt comparison.
- The protocol must retain the anchor artifact hash and record the same anchor hash on all 16 manifest rows. This experiment therefore isolates Pass 2 placement/pairing conditional on frozen context; it does not test Pass 1 rediscovery or anchor quality on the cleaned text.

### No-model self-tests
- Round trip: remove each inserted plant sentence from its modified copy and require byte-for-byte UTF-8 equality and the exact base cleaned-text SHA-256.
- Detector unit tests use synthetic candidate objects and cover: exact plant + registered partner = detection; plant + unregistered passage = `near_miss_unregistered`; stitched/non-contiguous evidence = non-detection; plant-only evidence = non-detection.
- Compatible controls must never score as plant detections. The unmodified source must also produce no plant detection.
- These tests run before context publication and without model/API calls.

### Review package
- Emit exactly 15 contexts: 12 plant placements and 3 controls. Each context includes the marked insertion and ±300 cleaned-text characters, cleaned-text hash, absolute insertion offsets, PDF page, printed page, source label, nearest partner identity and page, plant-to-partner distance, both partner and plant chunk IDs, and distance from each relevant chunk boundary.
- Include every removed block adjacent to an insertion, with its page, reason, raw-text offsets, and cleaned insertion offset.
- Audit the entire removed-block inventory. Any removed content not classed as caption, header, or footer is explicitly flagged for review; it is not silently accepted as harmless.
- If any page/offset cannot be mapped, any insertion touches a removed-block boundary, any source page is OCR, any callout/list/chart/table/caption exclusion applies, or any assertion fails, the builder exits with the named rule and emits no review package.
- The 15-context package is the sole next human-review deliverable. No pilot, harness, model calls, or detection-rate analysis until the user approves it.

### Scope
The planted experiment runs on the page-aware cleaned text. Production continues to use its canonical extraction. Findings about chunking or detection rates must not be generalized to the production pipeline until the same test is rerun on the production canonical text and its own anchors.


## Protocol v2.2: far-bin rule correction and CI gate (2026-12-07)

**Supersedes only the v2.1 far-distance threshold.** The previous requirement that every far plant be more than 30,000 characters from every registered partner is withdrawn. It was an arbitrary distance threshold and is not required for the chunk-separation hypothesis.

### Far-bin acceptance rule

A far placement is valid only when:

1. The inserted plant and **every registered partner passage** have disjoint production Pass 2 chunk-ID sets in that modified document.
2. The inserted plant span is at least 1,280 characters from every relevant production chunk boundary.
3. The insertion is at a permitted paragraph boundary, outside excluded callout/list/chart/caption/table regions, and on a non-OCR page.
4. The builder records all partner spans, partner chunk IDs, the nearest partner, the nearest-partner character distance, and the plant's boundary clearances.

There is no minimum character-distance threshold for the far bin. Chunk-ID disjointness is the criterion. Do not infer separation from character distance alone.

### Feasibility-first gate

Before writing any fixture or context package, enumerate feasibility for all 12 plant × distance-bin cells using the cleaned source, complete frozen partner registry, page map, and actual production chunker. Emit a feasibility report for all cells, including candidate insertion offsets considered and explicit rejection reasons.

- If a cell has no valid slot, record it as infeasible and drop only that cell.
- Never relax the no-shared-chunk or 1,280-character boundary rules to fill a cell.
- If fewer than three plant families have valid far placements, state the reduced far-bin sample size in this protocol and its prediction table before any model call. The far-bin prediction must be recalculated for the actual number of valid plants; do not retain a 1-of-3 threshold when fewer than three are tested.
- Feasibility computation must not write fixture documents, generate review contexts, or call a model.

### CI requirements

The experiment branch CI must run:
- cleaned-text/sidecar SHA-256 binding and mismatch rejection tests;
- exact base-text round-trip tests after removing each plant/control insertion;
- synthetic strict detector tests for registered partner detection, unregistered near miss, stitched quote rejection, plant-only quote rejection, and control non-detection;
- feasibility and chunk-map invariants, including the every-partner no-shared-chunk far rule and 1,280-character boundary clearance.

These tests are mandatory on every pull request and push to the experiment branch. Production changes remain on separate branches.

### Frozen Run #27 Pass 1 anchors

Reuse the four Pass 1 responses and the Pass 2 context reconstruction code from `tools/run_run27_six_call_comparison.py`. Serialize the reconstructed context with the same field caps and JSON formatting used by that harness, then record and verify its SHA-256. Do not regenerate anchors from planted copies or substitute a different payload. If the source trace needed by the harness is unavailable, fail closed and report the missing artifact; do not synthesize an equivalent payload.

The experiment remains on hold until the feasibility report is reviewed, the 15-context review package is generated and reviewed, and the frozen anchor payload hash is verified. No model calls are authorized by this protocol update.


## Protocol v2.3: pre-registered far character-distance rule (2026-12-07)

**Status:** pre-build specification only. This amendment supersedes the v2.2 far-bin acceptance rule and its feasibility/prediction consequences. It does not authorize fixture creation, review-context generation, or model calls.

### Frozen far-bin acceptance rule

A far placement is valid only if **all three** conditions pass in the modified document, using the actual production Pass 2 chunk map:

1. **Character distance:** the insertion point is at least **16,000 characters** from the nearest registered partner occurrence. Compute the distance from the plant insertion start offset to the start offset of each exact resolved registered partner span, then take the minimum absolute distance. The threshold is inclusive (distance >= 16,000). This is one full 16,000-character chunk window and is fixed before feasibility is computed. It is a hypothesis definition, not a tuning parameter.
2. **No shared chunk:** the plant span's production chunk-ID set is disjoint from the chunk-ID set of **every** registered partner occurrence. A candidate failing against even one registered partner is invalid.
3. **Boundary margin:** the insertion span has at least 1,280 characters of clearance from every relevant production chunk boundary in that modified copy.

The insertion must additionally satisfy the existing paragraph-boundary, non-OCR-page, page-map, and excluded-region constraints. The character-distance rule does not replace either chunk condition. No shared chunk alone is not sufficient to qualify as far.

### Frozen feasibility expectation and sample size

The user's approximate PyMuPDF estimator predicts:
- P1 Russia: one or more far slots survive all three rules.
- P2 South Korea: chunk 0 slots survive; chunk 3 does not meet the 16,000-character distance rule.
- P3 Counterterrorism: no far slot survives; drop the Counterterrorism far cell.
- Expected far-bin sample: **two plant families (P1 and P2)**, not three. This is an approximate pre-build expectation, not a certified result. The builder must calculate the definitive per-cell table from the canonical cleaned text and page-aware sidecar. It must not use the estimator's offsets or extraction as production evidence.

The frozen far-bin prediction is therefore **at most 1 of the 2 eligible plant families** detected in at least 2 of 3 chunked repeats. Report each eligible plant's three repeat-level outcomes separately. State plainly that the far-bin test has only two plant families and is weak/low-powered. Do not describe it as a three-family test.

If the canonical cleaned-text feasibility table contradicts the expected P1/P2/P3 eligibility, stop before fixture/context generation and model calls. Do not change the 16,000-character threshold, remove a registered partner, or silently alter the sample-size prediction. A discrepancy requires a new, versioned pre-registration before proceeding.

### Feasibility report requirements

Before writing any fixture or context package, emit all 12 plant × distance-bin cells with:
- candidate insertion offsets and rejection reasons;
- exact resolved offsets for every registered partner occurrence;
- nearest partner identity and absolute character distance;
- plant and partner production chunk-ID sets and the no-shared-chunk result;
- minimum chunk-boundary clearance and the 1,280-character result;
- page/source/exclusion checks;
- final pass/fail for each of the three far conditions and overall cell feasibility.

The builder must use the canonical cleaned text with SHA-256 `ead45b93ee6f07ce1aafa27ad73eb1b6ecf2a753d1e4cc649c1a4417854eedbe`, the matching page-aware sidecar, and the actual production chunker/configuration. The attached `feas.py` is a cross-check only: it uses an independent PyMuPDF extraction, hard-coded 16,000/1,280 windows, and 100-character sampling; it does not bind to the canonical cleaned-text hash, does not implement the production chunker, and does not apply the new character-distance condition. It must not be used to certify or select placements.

No fixture documents, review contexts, or model calls may be produced until the certified feasibility report passes the frozen checks and the resulting protocol state is reviewed. All other v2.2 requirements, including frozen-anchor reconstruction and fail-closed behavior, remain in force.


## Protocol v2.4: occurrence-complete, post-insertion geometry and descriptive reporting (2026-12-07)

**Status:** specification amendment only. This amendment tightens v2.3 implementation semantics. It does not authorize builder execution, fixture/context generation, or model calls.

### Partner occurrence resolution

- Resolve each frozen registered partner phrase after the protocol's whitespace-only normalization (collapse every whitespace run to one ASCII space and trim). Preserve punctuation, capitalization, apostrophes, and lexical content.
- Enumerate **every non-overlapping occurrence** of each normalized registered phrase in the normalized canonical cleaned source. Do not use first-match-only lookup. Map every normalized match back to its exact raw cleaned-text start/end offsets; fail closed if mapping is ambiguous.
- A registered phrase with zero occurrences is a hard failure. Do not silently omit it or replace it with a paraphrase.
- “Near-match after normalization” means a match made possible by the permitted whitespace normalization only. Do not use fuzzy, semantic, punctuation-insensitive, or case-insensitive matching.
- The complete occurrence inventory is frozen for the run and carried into every modified-document feasibility calculation. Every occurrence is a partner occurrence for all three far-bin conditions.

### Post-insertion distance and chunk geometry

All three far-bin conditions are evaluated on the **final post-insertion document**, not on source offsets or the unmodified source chunk map.

1. **Character distance:** measure the minimum gap between the full inserted plant span and every resolved registered partner occurrence in the post-insertion text. For a partner before the plant, gap = plant_start - partner_end; for a partner after the plant, gap = partner_start - plant_end. Overlapping spans have gap zero. The nearest-partner distance is the minimum gap across **all occurrences of all registered partner phrases**. A far placement passes only when this minimum gap is >= 16,000 characters.
2. **No shared chunk:** recompute the production Pass 2 chunk map on the final modified text. Determine chunk IDs containing the **entire** inserted plant span and the **entire** span of each registered partner occurrence. The plant's chunk-ID set must be disjoint from each partner occurrence's chunk-ID set. A span that straddles a chunk boundary is represented by every chunk containing any part of that span; it must not be treated as if it belonged only to one chunk.
3. **Boundary margin:** on the same post-insertion production chunk map, calculate the minimum distance from either edge of the full inserted plant span to every relevant chunk-window boundary. The full span, not merely its insertion point or start offset, must have at least 1,280 characters of clearance. Record the per-boundary clearances and the minimum.

Persist the complete partner occurrence inventory and its post-insertion offsets, exact phrase identity, source normalized offsets, printed/PDF page mapping, chunk IDs, and gap from the inserted plant span. Persist the full plant span, its chunk IDs, all boundary clearances, and each condition's individual pass/fail.

### Far-bin reporting and interpretation

The eligible far-bin sample is expected to contain two plant families if the canonical feasibility calculation confirms the approximate estimate. Each has three planned repeats, for six far-bin runs. Report only the raw repeat-level outcomes and counts (for example, eligible plants' repeat outcomes and the number of plant families meeting the frozen repeat criterion). Do **not** report a far-bin detection rate, percentage, or pooled 0/6–6/6 rate. The pre-registered prediction remains: at most 1 of the 2 eligible plant families is detected in at least 2 of 3 chunked repeats.

Interpret far-bin outcomes only alongside the same-paragraph, same-chunk, and adjacent-chunk bins. A far-bin result by itself, including all-zero or all-positive repeat outcomes, is not evidence for or against a distance effect. Repeats are not independent plant families.

### Canonical feasibility remains the gate

The approximate P1/P2/P3 eligibility listed in v2.3 is not a certified result. If canonical feasibility changes any plant's eligibility, stop before fixtures or contexts and require a new versioned pre-registration. Do not alter the frozen threshold, partner registry, or prediction after observing the canonical table.


## Protocol v2.5: phrase-resolution coverage and extraction mismatch handling (2026-12-07)

**Status:** specification amendment only. The feasibility builder remains on hold pending the exact canonical cleaned text and hash-bound page-aware sidecar. This amendment does not authorize builder execution, fixture/context generation, or model calls.

### Missing phrase is a builder error, never a distance result

- Whitespace-only normalization remains the complete and exclusive matching rule for registered partner phrases. Do not add smart-quote folding, hyphenation repair, punctuation removal, case folding, fuzzy matching, or semantic matching to the builder.
- If a registered phrase is absent after the permitted normalization, the builder must halt with a named phrase-resolution error. It must not interpret zero matches as “no occurrence” and must never treat the missing phrase as evidence that a candidate insertion is far from every partner.
- If canonical extraction contains a phrase variant that the frozen registry does not match because of smart quotes, line-break hyphenation, or another extraction/cleaning difference, resolve the mismatch upstream in the canonical extraction/cleaning process or through a separately reviewed, versioned registry/protocol amendment. Do not repair it inside the matcher and do not silently alter the frozen registry.
- The builder error must identify the exact registered phrase, its plant family, the canonical cleaned-text hash, and the normalization rule applied. No feasibility table may be certified while any registered phrase is unresolved.

### Phrase-resolution coverage assertion

- The feasibility report must include a phrase-resolution coverage table with one row for **every registered phrase**, showing its exact frozen phrase text, plant family, number of non-overlapping occurrences found, and resolution status.
- A count of **1** is the expected result for most registered phrases.
- A count of **0** is a hard builder error and halts the run, as specified above.
- Any count of **2 or more** must be explicitly flagged for human review. The builder may enumerate and carry all such occurrences into the diagnostic output, but the overall feasibility table must be marked **NOT TRUSTED / REVIEW REQUIRED** until the multiplicity is reviewed and accepted. Do not silently choose one occurrence or collapse duplicates.
- The coverage assertion is evaluated against the canonical cleaned source before any insertion, then the complete resolved occurrence inventory is mapped and revalidated in each post-insertion document. Persist per-phrase counts and occurrence identities in the manifest/report.

### Execution hold

The exact cleaned text with SHA-256 `ead45b93ee6f07ce1aafa27ad73eb1b6ecf2a753d1e4cc649c1a4417854eedbe` and its matching page-aware sidecar must be supplied by the extraction/CI workflow that produced that hash. The builder must not reconstruct either artifact from the PDF or substitute an independent extraction. Until both hash-bound artifacts are available on this branch or attached from the producing CI run, do not run the builder or make claims about canonical feasibility. The approximate estimator remains non-certifying, and Counterterrorism eligibility remains provisional.

The next permitted operation after the artifacts arrive is the feasibility-only build: emit the complete phrase-coverage assertion and the 12 plant × distance-bin feasibility rows using the production chunker. Stop for review. Do not generate fixtures, review contexts, or model calls at this stage.


## Machine-readable v2 plant registry (2026-12-08)

The authoritative source for the frozen P1/P2/P3 plant sentences, the three v2 compatible controls, every detection-partner phrase, and the P3 geometry-only anchor is
`docs/experiments/run27-v2-plant-registry-v1.json`. The feasibility preflight and regression tests load this file directly. This Markdown protocol is explanatory; do not copy or independently edit plant, control, or partner strings here. The exact-string regression suite is
`tests/test_run27_v2_plant_registry.py`.

The registry records the v2 plant-set commit `94e0efae5156de35e104423dc28de8255fc61582` and the final v2.5 protocol snapshot `0e3ab8b12ae6d3b777d1382cc08694a829e590e4`. The latter contains the final P1 wording with the hedge removed. The exact intermediate P1 wording-edit commit has not yet been independently identified, so the registry does not claim that the v2 commit alone froze the final P1 string.


## Protocol v2.6 amendment: interleaved structural text mapping (2026-12-08)

**Status:** protocol-only amendment for review. It freezes the structural-text inventory and mapping rules before any regenerated candidate counts. It does not authorize fixture creation, review-context creation, or model calls. The caption/exclusion register remains pending human confirmation.

### Scope: structural interleavers

The exclusion inventory must cover structural text that can be interleaved with body prose by Poppler `pdftotext -layout`, not only photo captions. The following text-layer candidates are registered from the 2026-12-08 font-size/role scan and must be represented in the machine-readable review package:

| PDF page (1-based) | Candidate class | Scan evidence / role |
|---:|---|---|
| 10 | photo caption | Hegseth with WWII veterans in Normandy; long caption |
| 13 | photo caption | Pentagon 9/11 Observance Ceremony |
| 17 | pull quote | 18 pt callout: “American interests are also under threat throughout the Western Hemisphere.” |
| 19 | chart | chart title “Nominal GDP in Trillions of U.S. Dollars (2024)” at 9.96 pt, plus chart labels and values |
| 20 | photo caption | Operation MIDNIGHT HAMMER briefing |
| 21 | photo caption | NATO Hague Summit |
| 25 | callout box | 14 pt block beginning “After years of neglect, the Department of War will restore American military dominance…” |
| 28 | photo caption | “remaking the world… Middle East” |
| 32 | photo caption | Memorial Day wreath-laying |

The page-19 chart title is not a substitute for enumerating its labels and values. The font-size scan is a candidate-discovery signal, not proof that every text object or image-embedded word has been found. Human visual review remains required for pages 17, 19, and 25, and for any other page where an image may contain words. Text-layer absence is not evidence of visual absence.

The scan also identified no caption-style block on page 20 previously queried; this is superseded by the identified Operation MIDNIGHT HAMMER caption. The prior six-block caption package is therefore incomplete as a structural-text inventory: it captured six candidate blocks on pages 10, 13, 20, 21, 28, and 32, but did not include the pull quote, callout box, or chart content.

### Two-tier mapping rule, frozen before regenerated counts

Apply the following mapping rule independently to every registered structural block and every fragment within that block. Use the immutable canonical 63,020-character legacy Poppler text and its committed historical page-offset sidecar. Do not derive offsets from the current extractor or its OCR page list.

1. **Fragment mapping.** Split each reviewed block into its exact visible text fragments/lines. Normalize each fragment only by collapsing whitespace runs to one ASCII space and trimming. Preserve case, punctuation, apostrophes, hyphens, and lexical content. Search each fragment independently in the canonical text. Enumerate all matches; do not use first-match-only lookup. A fragment is uniquely mapped only when exactly one canonical occurrence is found.
2. **Block interval.** If every fragment maps uniquely and in the expected reading order on the registered PDF page, define the block interval from the start of the first fragment to the end of the last fragment. This interval deliberately includes any body-text lines interleaved between caption/callout fragments in Poppler layout output. Apply the already frozen inclusive ±300 canonical-character exclusion margin to this interval. Do not narrow the interval to only the matched fragments.
3. **Page-level fallback.** If any fragment is missing, has multiple matches, maps out of order, or cannot be tied unambiguously to the registered PDF page, do not guess an offset and do not partially map the block. Exclude the entire corresponding PDF page using the committed historical page-offset table. Record the page exclusion as tier 2, with the exact reason and sidecar page entry. A page-level exclusion is conservative and applies to all candidate boundaries mapped to that PDF page.
4. **Fail closed.** If the page cannot be mapped by the committed sidecar, the sidecar is not hash-bound to the canonical text, or the page is one of the historical OCR fallback pages [1, 3, 5, 6], halt enumeration rather than substituting another page map. Do not use the current extractor's 13-page OCR list for eligibility.
5. **Audit record.** For each block and fragment, persist class, PDF page, printed page where available, font size/role evidence, exact fragment text, normalized fragment text, match count, all candidate offsets, chosen offsets only for unique mappings, block interval if tier 1 succeeds, page exclusion if tier 2 is invoked, margin, sidecar mapping, and reviewer status. Preserve unresolved blocks as unresolved; do not silently mark them reviewed.

### Candidate discovery and role classification

The generator must consume a reviewed structural-block register, not infer semantic roles from font size alone. It must flag and report the discovered font-size/role signals, including 9.96 pt caption/chart text, the 18 pt pull quote, and the 14 pt callout box. Classification must distinguish at least: photo caption, pull quote, callout box, chart title, chart label/value, table text, and other reviewed structural text. Unknown or conflicting roles remain unresolved and invoke the page-level fallback when their page is known.

For page 19, the chart title, labels, and values must be treated as one chart exclusion region unless the reviewer supplies separately mapped sub-blocks whose combined interval conservatively covers the full chart text. The generator must not exclude only the chart title while leaving labels/values eligible.

### Existing ledger page-number reconciliation

The provisional inventory artifact's event ledger records the two chart-adjacent ambiguous events at canonical offsets 32612 and 32712 as **PDF page 19**, printed page 11. Their contexts are “Non-U.S. NATO Economic Capacity Far Outpaces Russia” and “Nominal GDP in Trillions of U.S. Dollars (2024)”. Therefore the earlier reference to “PDF page 18” is not supported by the artifact and must not be carried forward. The correct ledger reference is PDF page 19 / printed page 11. The updated generator must retain both page-number systems explicitly and tests must assert the mapping for these records.

### Execution order and hold

1. Commit and review this protocol amendment before inspecting regenerated candidate counts.
2. Extend the structural-block register and generator to implement fragment mapping, block intervals, page-level fallback, role classes, and auditable page-number fields.
3. Add deterministic tests for interleaved fragments, missing/ambiguous fragments, out-of-order matches, whole-page fallback, chart-region coverage, OCR-page fail-closed behavior, and PDF-page versus printed-page labeling.
4. Run the tests and inventory only after the protocol and implementation are committed. Report counts and all page-level exclusions without changing the frozen rules.
5. Keep the caption/structural exclusion status pending human review until the full visual audit and every mapped interval/page exclusion are confirmed.

No fixture documents, review contexts, or model calls are authorized by this amendment.


## Protocol v2.6 amendment: exclusion-driven cell feasibility and region completeness (2026-12-08)

This amendment was written after the provisional inventory had been generated and its counts, including P3's zero far-bin result, were visible. It is therefore a post-observation clarification of conservative execution rules, not a blind preregistration of those observed counts. The amendment does not change the provisional inventory or authorize regeneration before the required visual review.

**Status:** specification-only clarification. This amendment is frozen before any candidate counts are regenerated. It does not authorize implementation-side inventory execution, fixture/context creation, or model calls. The structural exclusion register remains pending human visual confirmation.

### Cell feasibility after structural exclusions

Structural exclusions are applied before placement selection and before the per-cell candidate count is reported.

- A plant-family × distance-bin cell with zero eligible candidates is **INFEASIBLE (zero eligible candidates)**. Do not relax the ±300-character margin, reduce boundary clearance, change paragraph/list rules, change page-level fallback, reclassify structural text, or otherwise modify frozen constraints to rescue the cell.
- If a cell has fewer eligible candidates than the planned placement count (k), select every eligible candidate in that cell. Record the requested (k), eligible count, selected count, and explicit status **K_NOT_REACHED_ALL_ELIGIBLE_USED**. Do not duplicate placements or borrow candidates from another cell.
- If a cell has at least (k) eligible candidates, apply the already specified deterministic seeded selection rule and record the full eligible and selected counts.
- Report all 12 family × bin cells, including zero-candidate cells. Distinguish geometry failures, structural exclusions, page-level exclusions, and candidate scarcity. An empty cell is a result, not a reason to revise the protocol.
- Any change to (k), cell definitions, or eligibility constraints requires a separately versioned preregistration before inspecting new counts.

### Structural exclusions are geometric regions, not title-only strings

The reviewed register must describe the full visual/text region for each structural object. A title or first line alone is insufficient where the object includes a graphic, chart, callout, or pull quote.

For each reviewed page-level object:

1. Record its PDF page number and printed page number separately, plus the object's page-coordinate bounding box and the coordinate convention/source used.
2. Define the object's visual bounding box from the PDF page. For a chart, the region includes the chart title and the complete graphic area containing labels, tick labels, legends, values, and other chart text. For a pull quote or callout, the region includes the complete box, not merely the first or largest-font line.
3. Collect every PDF text block whose bounding box intersects or falls within that region. Preserve block coordinates, font-size evidence, reading order, and exact extracted text. The register must also retain the full visual region even if some of its words are embedded in raster/vector artwork and therefore absent from the text layer.
4. Split every collected text block into line fragments and apply the already frozen two-tier fragment mapping rule: unique ordered line mappings produce a conservative first-fragment-to-last-fragment interval; any missing, ambiguous, or out-of-order fragment triggers whole-PDF-page fallback. Do not infer offsets for image-embedded text.
5. For the page 19 chart, treat the title, labels, values, and chart graphic as one exclusion region. The generator must not treat the title's text interval as sufficient evidence that the entire chart is covered. If the chart region's text cannot be completely and unambiguously mapped, exclude PDF page 19 through the historical sidecar.
6. Apply the frozen ±300-character margin to each successfully mapped region interval. Apply page-level fallback to all candidate boundaries mapped to that PDF page. Record the resulting reason and the distinct exclusion mechanism.

This region-based collection applies equally to the page 17 pull quote and page 25 callout. It also applies to captions on pages 10, 13, 20, 21, 28, and 32. The text-layer scan is not a substitute for human inspection of the complete page image: words embedded in images, graphics, or other non-text objects remain a visual-review responsibility.

### Required regression tests

Add deterministic tests before regenerating the candidate inventory:

- **Two-column interleaving:** a synthetic page where caption lines are separated by body-text lines from two columns. Unique, ordered fragment matches must produce one conservative interval from the first caption fragment through the last, including all intervening body text.
- **Ambiguous fragment:** a fragment with two canonical matches must not choose either occurrence; it must trigger whole-page fallback and record both candidate offsets.
- **Missing and out-of-order fragments:** either condition must trigger whole-page fallback, with no partial interval and no guessed offsets.
- **Region completeness:** a synthetic chart bounding box containing title, axis labels, tick labels, legend, and values must collect all intersecting text blocks. Omitting any in-region block must fail the completeness assertion. Equivalent coverage tests apply to pull-quote and callout boxes.
- **Real canonical P1/chart interaction:** use the frozen canonical source and registered P1 partner phrases to assert their exact canonical occurrence spans and page mappings. Assert that the reviewed page-19 chart region and its frozen ±300 margin are evaluated against the nearby P1 partner cluster and candidate boundaries. The test must derive the relevant spans from the canonical source and reviewed region register; it must not copy offsets from the withdrawn v1 replay table or assert that an unverified withdrawn placement is a valid candidate.
- **Page-number identity:** assert PDF page 19 maps to printed page 11 in the committed historical sidecar, and retain both fields in every relevant register and ledger record.
- **Cell scarcity:** zero eligible candidates yields INFEASIBLE; fewer than (k) yields K_NOT_REACHED_ALL_ELIGIBLE_USED and selects all eligible candidates without duplication.

### Execution gate

The next permitted work is review of the complete visual regions on pages 17, 19, and 25, plus confirmation of the full exclusion register. Implementation and tests may be prepared against the frozen rules, but do not regenerate candidate counts until the visual review confirms the regions and the register is complete. Keep the status PENDING_REVIEW. No fixture documents, review contexts, or model calls are authorized.


## PR #25 amendment record: control-seed reconciliation and run-level halt conditions (2026-12-11)

**Status:** documentation-only reconciliation for review. C1's accepted placement is retained; this amendment does not re-select C1 or authorize execution.

### C1 seed reconciliation

C1's accepted placement was selected in PR #30 using seed `hs-run27-v26-placement-selection-v1-20261208` and the ranking digest:

`SHA256(seed + NUL + candidate_id)`

That historical selection chose **AFTER, raw offset 47617**. It must remain attributed to the PR #30 algorithm.

The control-ranking algorithm specified for this protocol is distinct. It uses seed:

`run27-v26-control-placement-v1|20261210`

For each candidate, construct compact canonical JSON with fields in the stated order:

`{"control_id":"C1","raw_offset":N}`

Then compute SHA-256 over the UTF-8 bytes of:

`seed + "\n" + canonical_candidate_json`

Recomputed under that specification algorithm:

| Candidate | Raw offset | Canonical JSON | SHA-256 digest | Ascending rank |
|---|---:|---|---|---:|
| BEFORE | 47387 | `{"control_id":"C1","raw_offset":47387}` | `bde3cb4ae1e33b860f3204823c9cbfef8335a50b1083569dedf7b907cdfa322c` | 2 |
| AFTER | 47617 | `{"control_id":"C1","raw_offset":47617}` | `62c0d28c7526c661a11a1364d1b1bdb5cb72ecb7b1ad13dc58e61deeccfa6d84` | 1 |

Ascending digest order selects AFTER under the specification algorithm as well as under the historical PR #30 algorithm. Therefore the accepted C1 placement remains **AFTER at raw offset 47617**. This agreement does not make the algorithms interchangeable and does not retrospectively attribute the historical choice to the specification algorithm.

**Rule:** retain C1's PR #30 selection without re-selection. C2 and C3 must use the specification algorithm above. Record the seed, canonical candidate JSON, full digest, and rank for every C2/C3 candidate considered.

### Run-level halt conditions

The following are candidate run-level halt parameters for Vineet to select and freeze before any future run. **No thresholds are proposed or implied here.** Blank values are intentionally unresolved.

| Parameter | Trigger measured | Threshold selected by Vineet |
|---|---|---|
| `transport_failure_rate` | Fraction of scheduled requests ending in transport/provider failure | **________** |
| `finish_reason_length_rate` | Fraction of completed responses with `finish_reason=length` | **________** |
| `consecutive_failure_count` | Consecutive failed scheduled requests | **________** |
| `http_429_5xx_count` | Observed HTTP 429 or 5xx responses | **________** |
| `response_model_change` | Change in API-returned `response_model` from the recorded expected value | **________** |
| `endpoint_terms_change` | Change to the endpoint's published terms during the run | **________** |

These parameters are a decision list, not active stop thresholds. No default, immediate-stop rule, retry, endpoint substitution, or resume behavior is inferred from an empty field. A future run specification must record Vineet's selected values and define the measurement denominator and action for each trigger before execution.



## PR #25 amendment: placement/repeat design, validity, halt rules, and pilot boundary (2026-12-11)

**Authorization:** Vineet authorized this documentation-only amendment on 2026-12-11. PR #25 remains draft. This section supersedes earlier workload and blank halt-threshold placeholders where they conflict. It does not activate v2.6 or authorize execution.

### Design and hard request cap

The provisional design is **p = 5 placements per cell** and **r = 1 repeat**. Ten viable plant cells give 50 plant placements. With C1, C2, C3 and one untouched baseline, there are **54 documents**. Each document has six distinct scheduled inputs (five chunk calls and one whole-document call), giving **324 scheduled requests**. The total-run cap is **324 requests**. No retries, JSON repairs, endpoint switches, or substitutions are permitted. Failed attempts remain failed scheduled requests and do not create replacement calls. Final r remains undecided until pilot review. A changed r requires a NEW total-run cap set only by Vineet's explicit approval (for example, r=2 means 648 requests); nothing may exceed the cap in force at the time, and this document changes no cap.

The former worksheet row labelled k=5 represented **five repeats (r=5)** and 1,020 requests. It did not mean five placements per cell and does not apply.

### Offset policy and reporting

Retain existing per-cell ranking and selection. Offsets must be distinct within a cell. **Cross-family offset reuse is allowed and recorded**; no global assignment algorithm or global uniqueness constraint is introduced. Primary analysis is per family; pooled distance bins are secondary. For every cell report certified candidate count, selected placement count, and distinct paragraph count. Reused cross-family offsets are not additional independent locations.

### Preregistered paragraph-diversity limitation

- P1 same-paragraph uses five placements from one paragraph.
- P2 same-paragraph uses all five candidates across two paragraphs: a census with zero spare capacity.
- Far cells have more paragraph diversity but share the same source document and structural context.

Placement counts must not be presented as independent sample sizes. Same-paragraph results are context-sensitive and describe these specific paragraph contexts, not five independent replications. Report candidate, selected, and distinct-paragraph counts for every cell.

### Run-level halt thresholds and definitions

Selected **moderate-tier** rules:

| Parameter | Frozen trigger and action |
|---|---|
| `transport_failure_rate` | Halt above **10%**. Evaluate from 20 scheduled requests. Until 50 have accumulated, use all requests so far; thereafter use the most recent 50. Transport failure means connection error, timeout, or HTTP error. Unparseable output is separate. At 20 requests, 3 failures halt (15%); 2 do not (10%). |
| `finish_reason_length_rate` | Halt above **5%** among completed responses, after at least 30 responses. |
| `consecutive_failure_count` | Halt at **5 consecutive failed scheduled requests**. |
| `http_429_5xx_count` | Halt at **10 cumulative HTTP 429 or 5xx responses**. |
| `response_model_change` | Halt on any change from the exact expected `response_model` string. Record the exact string returned in the pilot before the main run. No stratified continuation. |
| `endpoint_terms_change` | Halt on any change. Preserve before/after snapshots of provider model page and terms with URL, retrieval date, and content hash; also halt on a provider-announced change. |

A halt means pause, write the ledger, and report. No automatic retry, endpoint switch, or resume; resumption requires separate approval.

### Validity, analyzability, and scoring

A **valid placement** has all six required calls valid. If any call is invalid, the placement is invalid. A cell is **unanalyzable below 80% valid placements**, not a non-detection. C1, C2, C3, and the untouched baseline are single items: an invalid item is reported as unanalyzable and does not itself halt the run. A non-detection is counted only for a valid placement. Invalid placements are reported as invalid, never silently scored as misses. Unparseable output is separate from transport failure.

### Pilot design (recommended; NOT authorized)

The proposed pilot is untouched-baseline only: three repeats of its six distinct inputs, **18 requests total**, both modes with seeded interleaving. Record validity, latency per mode, `finish_reason`, completion tokens per mode, configured model ID, returned `response_model`, HTTP/transport failures, and exact output identity. No retries, endpoint switching, JSON repair, or substitution. It characterizes behavior; it does not validate sustained provider capacity.

Before any separately authorized pilot, declare that results may influence only: (a) the decision on r, (b) the expected exact `response_model` string, and (c) timing and token estimates. The pilot may not change prompts, rules, thresholds, model, or placements. Revisit r before freeze if any of the six inputs has a different set of quote-grounded alert spans across its three repeats; wording-only differences do not count. The pilot observes baseline behavior before the main run, and the baseline is rerun in the main experiment. This amendment does not authorize a pilot runner, pilot execution, or model calls.

### Undecided items and required sequence

Until pilot review, final r, sampling freeze, C2/C3 offsets, fixture generation, review contexts, and v2.6 activation remain undecided. Required sequence: (1) this amendment; (2) pilot-runner design and separate authorization; (3) pilot; (4) pilot review; (5) sampling freeze including C2/C3 placement under the spec algorithm; (6) fixtures; (7) Vineet's review of fixtures and contexts; (8) v2.6 activation with recorded hash; (9) main run, subject to separate authorization. Recording this sequence authorizes none of its later stages.


## Pilot review amendment: r=3 decision, validity, primary outcome, and pilot closure (2026-12-11)

**Authorization:** Vineet authorized this documentation-only amendment on 2026-12-11. PR #25 remains open and draft. This section records the completed baseline-only pilot review and supersedes the earlier provisional **r=1**, **324-request cap**, and pilot-pending statements wherever they conflict. It does not activate v2.6 or authorize any later execution stage.

### Pilot record and result

- Run: **48716434646**; artifact: `run27-pilot-48716434646`.
- Artifact SHA-256: `2370da9b8bc4fcd5c9302677f70d1a72291607e83d48a110b7cf4b6bed38af9d`.
- The pilot is **consumed and closed**. It made 18 scheduled requests and attempted each once: **18/18**.
- Results: **6 valid detections**, **12 valid non-detections**, **0 transport/HTTP failures**, and **0 unparseable responses**. All 18 responses had `finish_reason=stop`; all HTTP responses were 200.
- The preregistered revisit-r condition fired: **5 of 6 inputs** had different quote-grounded alert-span sets across the three repeats. The same five inputs also differed in raw output hash. Chunk 4 was identical across all three repeats, had empty insights, and used **7 completion tokens**.
- The untouched baseline produced quote-grounded alert pairs in **6 of 18 pilot responses**. This is observed baseline noise, not evidence of planted-contradiction detection.
- The configured model ID was `nvidia/nemotron-3.5-super-vl-120b-a12b`; the API-returned `response_model` was exactly `private/nvidia/nemotron-3.5-super-120b-a12b` on all 18 responses. The configured/returned identifier discrepancy remains unresolved. Record and enforce the exact returned string for the next authorized run; do not claim the two identifiers are identical or establish model identity from this string alone.

### Design decision and request cap

Vineet's decision is **p = 5 placements per cell; r = 3 repeats**.

- Ten viable plant cells × five placements = **50 plant placements**.
- Add C1, C2, C3, and one untouched baseline = **54 documents**.
- Each document-repeat has six scheduled inputs: five chunk calls and one whole-document call.
- Total scheduled requests: **54 × 3 × 6 = 972**.
- The new total-run hard cap is **972 scheduled requests**, set by Vineet.
- **Zero retries and zero repairs.** No replacement request, JSON repair, endpoint switch, or substitution is permitted. Failed scheduled calls remain failures and do not create additional attempts.

This decision supersedes the former p=5, r=1, 324-request budget. The former worksheet row that described k=5 as five repeats (r=5) remains historical and does not define the current design.

### Primary outcome and repeat dependence

The primary outcome is the **per-placement detection proportion across that placement's valid repeats, averaged within a cell**.

- Apply the frozen, mode-specific detection rule to each valid repeat. Do not count the six calls within a repeat, or the repeats within a placement, as independent experimental placements.
- For each placement, calculate its detection proportion using only its valid repeats. Report the number of valid repeats out of three for every placement.
- Average the placement-level proportions within each cell. Report how many placements contribute to each cell average; a placement with no valid repeats has no estimable proportion and is not scored as a zero.
- Repeats are repeated observations of the same placement, **not independent trials**. Placement counts must not be inflated by treating repeat counts as independent sample sizes.

### Validity and analyzability

**Validity is assessed separately by mode.** A chunked-mode repeat for a placement is valid when all five chunk calls for that placement-repeat are valid. A whole-document-mode repeat for that placement is valid when its single whole-document call is valid. A failure in one mode does not invalidate the other mode's repeat for the same placement. A non-detection counts only for a valid repeat in that mode.

- Each plant cell has five placements × three scheduled repeats = **15 scheduled placement-repeats per mode**. Assess the 80% threshold separately for each mode. A cell-mode is **unanalyzable if fewer than 80% of that mode's 15 repeats are valid**; equivalently, at least 12 of 15 must be valid in that mode.
- Report valid repeats per placement separately for chunked and whole-document modes (0–3 each). Invalid repeats are not non-detections. Do not require a placement's two modes to have matching validity.
- C1, C2, C3, and the untouched baseline are single items with three scheduled repeats each. Assess each mode separately; report that item-mode as **unanalyzable if fewer than two of its three repeats are valid**.
- The primary outcome remains the per-placement detection proportion across valid repeats **within each mode**, averaged across placements within the cell. Report the contributing placement count separately by mode. Repeats remain dependent observations of the same placement, not independent trials.
- Transport/HTTP failure and unparseable output remain separately reported and continue to feed the existing run-level halt rules using their already specified denominators. The pilot's zero transport/HTTP failures and zero unparseable responses do not change those halt rules.

This is a pre-main-run validity amendment selected before any main-run data exist. It supersedes the all-six-calls-per-repeat and pooled-across-modes validity language in earlier protocol amendments. It does not change p=5, r=3, the 972-request cap, the zero-retry/zero-repair rule, the plant/control eligibility rules, or any sampling input.

### Pilot-derived planning estimates

The pilot ledger was checked directly. The 18 `attempt_finished` records contain prompt-token usage for all 18 responses; no prompt-token estimate is being inferred from prompt characters. The worksheet records the per-mode means and the r=3 arithmetic. These are **pilot-derived planning estimates**, not provider-capacity guarantees or forecasts of a stable output distribution. Retain the **16,384-token per-request worst-case output cap**.

### Pilot closure and remaining authorization sequence

The Run 27 baseline-only pilot is **closed and consumed**. Do not rerun it without new explicit approval. No retry or repair was performed, and no additional pilot requests are authorized by this amendment.

The remaining sequence is:

1. Sampling freeze, including C2/C3 offsets selected under the existing specification algorithm.
2. Fixture generation.
3. Vineet's review of fixtures and review contexts.
4. v2.6 activation with its recorded hash.
5. Main run.

Each stage requires separate authorization. This documentation amendment authorizes **none** of those stages. No model calls, dispatches, fixtures, review contexts, sampling freeze, C2/C3 offset generation, v2.6 activation, or merge are authorized here.


## PR #25 amendment: explicit compatible-control clearance decision (2026-12-11)

**Status:** documentation-only protocol decision, recorded after review of the sampling-freeze proposal. PR #25 remains draft and unmerged. This decision resolves a contradiction in the harness specification; it is **not** a claim that the original specification unambiguously permitted the selected C2/C3 placements.

### Decision and chronology

The harness specification contained conflicting instructions. The control-enumeration language in §2 and the candidate-enumeration/halt language in §9 required control candidates to pass the plant boundary-clearance rule and prohibited relaxing a clearance rule. The later C1 amendment in §9.1 stated that R5's 1,280-character clearance was not extended to compatible-control insertions by inference. These passages did not establish one consistent rule for C2/C3.

The first sampling-freeze proposal run (workflow run `48723031467`) halted C2 and C3 under the interpretation that the 1,280-character boundary-clearance rule applied to control candidates. That halt was correct under that interpretation and remains part of the audit trail. Its output artifact remains preserved: artifact ID `16491252141`, SHA-256 `33753757c774c90ec8a1cf1b2cd69b3ee1c13ac0cb6845ae182780c6b4c4ade0`. After reviewing the conflict, Vineet explicitly decided on 2026-12-11 that the 1,280-character plant boundary-clearance rule does not apply to compatible controls.

**Controlling control-eligibility rule:** a control candidate must satisfy paragraph scope, structural-exclusion rules, exclusion-margin rules, and shared-window compatibility. The control and its fixed partner must be wholly contained in at least one common chunk window in the deterministic post-insertion chunk map. Compatible controls do not inherit the 1,280-character plant boundary-clearance rule. If no candidate passes the control-specific rules, halt; do not widen scope, change the partner, relax an exclusion or shared-window requirement, reclassify ambiguity, or manually relocate a candidate.

**Rationale:** the 1,280-character clearance rule is a plant-placement separation rule for the adjacent and far distance bins. A compatible control has a different placement requirement: its inserted sentence and fixed partner must be visible together. Shared-window containment is the direct test of that requirement. This decision does not alter plant eligibility or plant clearance.

### Control exposure asymmetry

The selected controls have unequal chunk-call exposure in chunked mode. The final report must list these exposure counts per control and must not treat the controls as equivalent in exposure.

| Control | Shared chunk windows | Chunk calls containing both control and partner per document-repeat |
|---|---|---:|
| C1 | [3] | 1 |
| C2 | [1, 2] | 2 |
| C3 | [0, 1] | 2 |

C2 and C3 are respectively 165 and 136 characters from a chunk boundary. These are diagnostic distances, not eligibility thresholds under this decision. Report exposure counts only. Do not infer or claim doubled detection probability: chunk calls are dependent, and the validity amendment treats repeats as dependent observations.

### Activation boundary

This is a documentation-only decision. It does not activate the proposed sampling registry, authorize fixture or document-file creation, authorize review contexts, activate v2.6, authorize workflow dispatch or model calls, or start the experiment. The registry remains `PROPOSED_NOT_EFFECTIVE_PENDING_VINEET_ACCEPTANCE`. PR #25 and PR #33 remain draft and unmerged pending review.
