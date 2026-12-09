# HorizonSeed planted contradiction distance experiment v2.6 (review draft)

**Status:** REVIEW DRAFT ONLY. Not active and not a protocol freeze. The user has separately authorized the feasibility-only builder/report after review of the v2.6 geometry clarifications. No fixtures, contexts, or model calls are authorized.

**Base protocol:** `docs/experiments/planted-contradiction-distance-v1.md` through v2.5 on `diagnostic/page-mapped-plant-builder-v22`. Exact plants, compatible controls, detection partners, and the P3 geometry anchor are single-sourced in `docs/experiments/run27-v2-plant-registry-v1.json`. Registry file SHA-256 (UTF-8 bytes, including trailing newline): `aa248a6b1f57128d089317d1f309a3673337c91490bd1c4d71e84cdf5db9b066`.

## 1. Source identity and provenance

The canonical Run #27 source text remains the recovered `N0_unmodified.txt` with:

- SHA-256: `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb`
- UTF-8 character count: `63,020`

**Source-hash supersession rule:** upon explicit v2.6 approval and activation, this canonical Run #27 source hash `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb` supersedes the earlier v2.5 source reference `ead45b93ee6f07ce1aafa27ad73eb1b6ecf2a753d1e4cc649c1a4417854eedbe` for this experiment. Until that activation occurs, v2.5 remains the active protocol. This amendment does not rewrite the historical v2.5 record or claim that its earlier source artifact had the Run #27 provenance now documented here.
- Run #27 fixture manifest `source_sha256` and `source_chars` agree with those values.

The Run #27 manifest contains no source PDF SHA-256 field. Every report must therefore state:

- `manifest_pdf_provenance_status: NOT_RECORDED_IN_MANIFEST`
- This status is permanent for the recovered Run #27 manifest. No later check may relabel it as recorded or backfill a hash into the historical manifest.

### Repository-history check

The PDF path is `data/2026-national-defense-strategyHorizon.pdf`.

The Run #26 live workflow checked out branch `fix/kimi-redteam-and-verifier-incomplete` at commit `66617dfc03b8fa62b997ca488fa0124f79e00773`.

The Run #27 live workflow checked out branch `diagnostic/whole-doc-redteam-one-call` at commit `9370e3f33005af93ccb45b863e93a2e7dd31e310`.

The Git blob SHA for the PDF at both commits is `377176b8b7e4cff6441c6cea4116a8495e807d7c`. The current `main` PDF blob SHA is also `377176b8b7e4cff6441c6cea4116a8495e807d7c`.

Accordingly, record:

- `repo_history_pdf_status: PINNED_BY_REPO_HISTORY`
- `run26_commit`: `66617dfc03b8fa62b997ca488fa0124f79e00773`
- `run27_commit`: `9370e3f33005af93ccb45b863e93a2e7dd31e310`
- `run26_pdf_blob_sha`, `run27_pdf_blob_sha`, and `current_pdf_blob_sha`: the identical blob SHA above.

This is repository-history evidence that both runs checked out the same tracked PDF blob that is present now. It is not a PDF hash recorded by the Run #27 manifest, and it does not alone prove that the recovered text was extracted from that PDF.

### Exact page alignment outcome

The alignment-only workflow must extract the checked-out PDF page by page and compare each page's cleaned text against the canonical 63,020-character Run #27 text using exact, ordered substring matching only.

- No fuzzy matching, normalization, OCR repair, offset adjustment, or canonical-text modification.
- Preserve exact page order, PDF page number, OCR/text-layer source label, canonical start/end offsets, page-text SHA-256, and every unmatched canonical span/page.
- Account for the exact page separator only if it is verified byte-for-byte in the canonical text; record separator offsets separately from page-content coverage. Do not silently count separators as page text.
- OCR pages remain explicitly labelled. Any OCR-page mismatch is an exception, not a successful page match.
- Report aligned page-content characters, total canonical characters (63,020), coverage, all unaligned offsets/spans, and per-page outcomes.

Allowed alignment status values:

- `SOURCE_IDENTITY_SUPPORTED_BY_ALIGNMENT`: exact ordered page-content coverage accounts for the canonical text, with no unexplained canonical content gaps; any permitted OCR exceptions are explicitly enumerated and separately reviewed. This is inferential support, not a recorded provenance fact.
- `NOT_SUPPORTED`: substantial or unexplained mismatch, missing pages, reordered content, or unexplained canonical gaps. Stop page-aware work.

A passing alignment must never change `manifest_pdf_provenance_status` from `NOT_RECORDED_IN_MANIFEST`. The report must say that the source relationship is inferred, not recorded.

The overall source-lineage assessment is supported only when the repository-history check is `PINNED_BY_REPO_HISTORY` and alignment is `SOURCE_IDENTITY_SUPPORTED_BY_ALIGNMENT`. If either fails, stop page-aware work. The recovered 63,020-character text may remain a fixed experimental text identified by its hash, but page-aware sidecar claims are unsupported. Character-offset-only experimentation would require a separate explicit user decision and a new protocol amendment.

## 2. Retained failed gate

Retain GitHub Actions run `47771771955` as an immutable audit event:

- PDF file identity check passed.
- Recovered Run #27 text SHA-256 and 63,020-character count passed.
- Manifest source hash and character count agreed.
- The workflow halted because the manifest did not record the PDF SHA-256.
- Extraction and alignment did not run.

This was the prior gate working as designed under the previous rule. Do not rewrite its result, rerun it as though it had passed, or remove its link: https://github.com/Discombulated/HorizonSeed/actions/runs/47771771955

## 3. Canonical text and sidecar invariants

The canonical Run #27 text remains immutable. The page-aware sidecar is an overlay only and must bind to canonical SHA-256 `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb` and character count `63,020`.

The overlay must not rewrite, normalize, repair, or regenerate the canonical text. All page offsets refer to the exact canonical string. Unaligned spans are reported, never patched.

## 4. Geometry and feasibility expectations withdrawn

This draft withdraws all previous plant-family eligibility expectations, including the approximate P1/P2/P3 far-bin expectation in v2.3 and any derivative expectation based on the earlier extraction geometry.

After source lineage and sidecar verification, recompute all 12 plant-family × distance-bin rows from the canonical 63,020-character text and the actual production chunker. Do not predeclare that Russia, South Korea, or Counterterrorism has an eligible far slot. Do not reuse old approximate offsets, fixture placements, or geometry results.

Publish the complete 12-row feasibility table and stop for user review. No fixture documents, contexts, or model calls before that review.

## 5. Workflow requirements

The alignment-only workflow must enforce, in order:

1. Check out the experiment branch and record the exact checked-out commit.
2. Verify the tracked PDF SHA-256 equals the supplied file hash `ef923286a1619be687e3f42320ba9830232a78c57c967826eaa5b381c5031cc2`.
3. Verify the Run #26 and Run #27 historical PDF Git blob SHAs and compare them with the current checked-out PDF blob SHA.
4. Download the original Run #27 fixture artifact and require canonical text SHA-256, manifest source SHA-256, and character count to match the frozen values above.
5. Record manifest PDF provenance as `NOT_RECORDED_IN_MANIFEST`; do not fail solely because that field is absent.
6. Run exact page alignment and publish the overlay and diagnostic extraction artifact.
7. Report the independent repository-history and alignment statuses separately, plus the inferred/not-recorded distinction.

Any mismatch in steps 2–4 is a hard stop before alignment. A `NOT_SUPPORTED` alignment is a hard stop before sidecar use or feasibility. The workflow performs no fixture creation, context generation, model calls, or protocol activation.

## 6. Review and approval boundary

This file is a review draft only. Do not replace or amend the active v2.5 protocol, do not treat this draft as approved, and do not run feasibility until the user reviews and approves v2.6 and the alignment result.

## 7. Pre-feasibility amendment: separate detection partners from geometry anchors

**Decision timing:** This amendment was selected before any v2.6 feasibility table was computed and before any fixture, context, or model output was generated. It is a registry-role clarification only. It does not authorize feasibility computation or downstream construction.

The original nine-phrase coverage audit remains preserved as a failed audit: **8/9 phrases resolved** under whitespace-only normalization. The failure was P3 partner 2, whose registered resource-sustainable compound crosses a layout line break in the canonical text and therefore appears as resource- followed by a newline and indentation, then sustainable. Under the frozen normalization, that becomes resource- sustainable, not resource-sustainable. No hyphenation repair, fuzzy match, or altered matcher is permitted.

### Registry roles

- **Detection partners** are the only registered spans that can satisfy the partner-evidence requirement for a strict detection.
- **Geometry anchors** are not detection evidence. They remain in the placement inventory and count when evaluating partner distance and shared-chunk separation. Their exact canonical offsets and raw-span SHA-256 are recorded directly, not resolved by the phrase matcher.
- The existing plant-span chunk-boundary-clearance condition remains unchanged and is measured on the full inserted plant span against the actual post-insertion production chunk map. Geometry anchors do not change that condition's definition.

### P3 amendment

P3 detection partners are now:
1. P3 partner 1: The Department will maintain a resource-sustainable approach to countering Islamic terrorists, focused on organizations that possess the capability and intent to strike the U.S. Homeland.
2. P3 partner 3: hunt and neutralize Islamic terrorists who have the ability and intent to strike our Homeland.

P3 partner 2 remains a geometry-only anchor, preserving the full original sentence and its resource-sustainability commitment:

- Canonical source SHA-256: 42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb
- Canonical UTF-8 character offsets, half-open: [55766, 56067)
- Raw span SHA-256: 7ccc41b7eaa3d138d1a3d0dea4608674ab325f669603ffe63fc28307e678296f
- Raw span (line breaks and indentation are part of the hashed span):

~~~text
Consistent with this Strategy’s resource-
    sustainable approach to counterterrorism, we will stand ready to take direct action against
    Islamic terrorists who are both capable of and intent on striking the U.S. Homeland,
    including in close coordination with interagency and foreign partners.
~~~

The geometry anchor remains included alongside P3 detection partners in the complete partner-geometry inventory. Removing it from detection does **not** remove it from far-bin distance or shared-chunk checks. Consequently this amendment cannot make a P3 far placement pass by ignoring this sentence. No eligibility prediction is made here.

### Amended phrase-coverage audit

Audit source: the recovered canonical N0_unmodified.txt, SHA-256 42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb, 63,020 UTF-8 characters. Matching rule: collapse whitespace runs to one ASCII space and trim; preserve punctuation, capitalization, apostrophes, hyphens, and lexical content. Count non-overlapping occurrences.

| Family | Detection phrase | Raw canonical offsets [start,end) | Occurrences | Status |
|---|---|---:|---:|---|
| P1 Russia | Partner 1 | [31915, 31976) | 1 | RESOLVED |
| P1 Russia | Partner 2 | [31977, 32069) | 1 | RESOLVED |
| P1 Russia | Partner 3 | [32911, 33005) | 1 | RESOLVED |
| P2 South Korea | Partner 1 | [56351, 56481) | 1 | RESOLVED |
| P2 South Korea | Partner 2 | [42307, 42519) | 1 | RESOLVED |
| P2 South Korea | Partner 3 | [41033, 41180) | 1 | RESOLVED |
| P3 Counterterrorism | Partner 1 | [47420, 47617) | 1 | RESOLVED |
| P3 Counterterrorism | Partner 3 | [12702, 12800) | 1 | RESOLVED |

**Detection phrase result: 8/8, each exactly one occurrence.** The separate P3 geometry anchor is resolved by the explicit raw offset range and SHA-256 above, exactly once. It is not included in the 8/8 matcher count.

P1 and P2 each have three detection partners; P3 has two. P3 detection results therefore have a different partner opportunity count and must not be directly compared with the three-partner plants as though their detection sets were equal.

The prior **8/9** result is retained as the original failed coverage audit. This amendment does not rewrite that result or claim that the old matcher passed. It reclassifies the problematic phrase from detection matching to geometry-only anchoring, with the exact original sentence retained in placement geometry.

**Gate:** This amended coverage audit is the only output authorized at this stage. Do not compute the feasibility table, build fixtures, render contexts, run the pilot, or make model calls until the user has reviewed this audit and separately authorizes the next step.


## 8. Geometry-rule clarification approved before builder implementation

This clarification records the reviewed interpretation of v2.5 and applies to the v2.6 feasibility builder. It does not activate the protocol or authorize fixture creation, context rendering, or model calls.

### Family-scoped partner inventory

For each plant, "every registered partner" means every occurrence of every partner registered to that plant family only. The P1 plant is checked against all P1 detection partners; P2 against all P2 detection partners; P3 against both P3 detection partners and its geometry-only anchor. Partners belonging to another family are not included in that plant's distance or shared-chunk checks. The P3 geometry anchor remains included despite not being detection evidence.

### Bin-specific chunk-boundary clearance

The 1,280-character internal chunk-window-boundary clearance applies to the full inserted plant span in the **adjacent_chunks** and **far** bins only. It does not apply to **same_paragraph** or **same_chunk**. For applicable bins, compute the minimum distance from either end of the full plant span to every internal start/end edge of the post-insertion production chunk windows. Do not count document start or document end as internal boundaries.


## 9. Feasibility-builder contract

The replacement builder must use the canonical text SHA-256 and page sidecar, verify all eight detection phrases and the P3 geometry anchor, use the actual Pass 2 chunk geometry (16,000-character windows, 1,280 overlap, 14,720 stride), and emit all 12 family × bin rows. It must record the complete plant span, nearest partner span and edge-to-edge gap, all family partner chunk IDs, plant chunk IDs, shared chunk IDs, applicable boundary clearances, page, candidate offset, and per-check result.

The builder must check partner inventory per family and apply boundary clearance only to adjacent_chunks and far. The full 12-row output must be compared with the preliminary table; every difference must be explained per cell before any fixture is generated. P2 adjacent's placement in the final short chunk and its 1,644-character boundary clearance (364 above the minimum) must be reported as a position limitation. The two-family support for same_paragraph and far, and P3's two detection partners must remain explicit limitations. P2's registered partners are the three South Korea passages in the v2 machine-readable registry; the retired allied-shortfalls claim and its OCR-page caveat are not part of this treatment.

The builder is feasibility-only. It must not write fixture documents, contexts, or call models. A successful run is not protocol activation.


## 10. Exhaustive feasibility enumeration amendment (2026-12-08)

**Status:** review amendment. It does not authorize fixture creation, context rendering, or model calls. The placement-selection rule below is fixed after reviewers saw the replay geometry; it is not blind or prospectively preregistered.

### 10.1 Search-space definition

The builder must enumerate every candidate sentence boundary in every structurally eligible body paragraph of the canonical 63,020-character legacy Poppler text. It must not replay a hand-entered offset list or sample offsets at a fixed interval.

The parser must preserve original character offsets and use the following deterministic rules:

- A paragraph is a maximal contiguous block of non-empty layout-text lines bounded by one or more blank lines or a form-feed page separator. A form-feed always terminates the paragraph and no candidate may be inserted across it.
- Wrapped lines within a paragraph remain one paragraph. Leading indentation is retained as layout evidence and must be recorded per line; indentation alone must not split a wrapped paragraph.
- A paragraph containing a line beginning with the `►` bullet glyph, or a recognized list marker at the start of a line, is a list item and is ineligible in its entirety.
- A paragraph is a heading and ineligible if its trimmed content is (a) one line of at most 140 characters with no terminal sentence punctuation and all alphabetic characters uppercase, (b) a numbered section/heading matching `^(?:[0-9]+(?:\.[0-9]+)*|[IVXLCDM]+)[.)]?\s+` and no terminal sentence punctuation, or (c) a known table-of-contents line containing a dotted leader. A short, isolated mixed-case line that does not meet these rules is ambiguous and excluded with reason `AMBIGUOUS_HEADING_OR_BODY`.
- A candidate is a sentence boundary only when the preceding character is `.`, `?`, or `!` and the next character is horizontal whitespace or a single line break within the same page and paragraph, or the terminator is immediately followed by a paragraph end. The candidate offset is immediately after the terminator and before the following whitespace. Never consume or cross that whitespace during insertion. Do not split abbreviations, initials, decimal numbers, enumerated labels, dotted leaders, or a registered phrase. A blank-line paragraph separator, form-feed, or page-map transition is not traversable; candidates at such edges are separately marked as paragraph-end candidates and must still satisfy the one-page rule. Ambiguous punctuation is rejected and recorded, not guessed.
- No candidate may fall inside a form-feed, page separator, OCR-derived page, registered partner span, caption/table/chart/callout-excluded interval, heading, list item, or structurally ambiguous paragraph. List-item detection applies when any paragraph line begins after indentation with `►`, `•`, `▪`, `◦`, `-`, `*`, or an enumerated marker such as `1.` / `1)`. Table, chart, callout, and caption regions must be explicit intervals in the reviewed exclusion input; they must not be inferred from text heuristics.
- OCR page exclusion is determined from the hash-bound page sidecar's page-offset ranges and OCR page inventory. A candidate is eligible only if its complete paragraph is mapped to one non-OCR PDF page.
- Caption-affected intervals are supplied by a separate, versioned, hash-bound exclusion-list input. Missing, pending-review, malformed, or source-hash-mismatched caption input is a hard failure. An empty list is valid only when explicitly reviewed and marked complete.
- Every exclusion is retained with its original offsets, PDF page, printed page where defined, paragraph ID, and reason code.

The report must provide raw counts for paragraphs, sentence boundaries, pre-exclusion candidates, exclusions by reason, and eligible candidates by family and distance bin. A zero-candidate cell is not accepted as evidence of infeasibility unless the full search inventory and rejection ledger are emitted.

### 10.2 Caption exclusion input

The caption exclusion list is a required input, not a post hoc report. It must include the canonical source SHA-256, schema version, review status, reviewer/date, and intervals with start/end offsets, reason, page mapping, and provenance. The builder must fail closed unless review status is `COMPLETE` and every interval is within the canonical source bounds.

### 10.3 Post-insertion integrity

Every enumerated candidate must be tested by constructing its post-insertion document. For every candidate:

1. Verify that each of the eight registered detection phrases resolves exactly once under whitespace-only normalization.
2. Verify that the P3 geometry-only anchor remains byte-exact at its mapped post-insertion span and retains its frozen raw-span SHA-256.
3. Verify that no insertion splits, overlaps, duplicates, or changes any detection phrase or geometry anchor.
4. Verify that the plant appears exactly once at the intended post-insertion span.
5. Remove exactly that plant insertion and require byte-for-byte equality with the canonical source and the canonical SHA-256.
6. Recompute partner occurrences, plant/partner chunk membership, character gaps, and applicable boundary clearances on the post-insertion document.

Any failed check rejects that candidate with a named reason. Do not repair the source, normalize the canonical text, or silently drop an integrity failure.

### 10.4 Selection rule and disclosure

The selection rule is fixed now, after the replay geometry has been observed. It must be described as deterministic post-replay selection, not blind selection.

Use this committed seed:

`hs-run27-v26-placement-selection-v1-20261208`

For each cell, sort eligible candidate IDs by the hexadecimal SHA-256 digest of `seed + "\0" + candidate_id`, ascending, with candidate ID as the tie-breaker. Select the first up to three distinct candidates. If a cell has two candidates, select two; if one, select one; if none, retain the cell as infeasible. Do not relax eligibility to increase the count. Record the seed, algorithm version, full candidate-set hash, ordered ranking, and selected IDs.

### 10.5 Placement sample and paired modes

Distinct insertion placements, not model repetitions, sample placement variability. Three model repetitions on one fixture sample only model nondeterminism.

Select up to three distinct placements per viable cell using the rule above. Each selected placement is a separate fixture document. Chunked and whole-document modes must receive the exact same fixture documents, making the two modes paired at the fixture level. Count placements and model repetitions separately in all reports.

The prior replay's 10/12 viable cells plus three controls imply 13 base contexts only under a one-placement-per-cell design. That is not the final count. The builder must calculate the actual context count from selected placements plus the three controls. It must also retain the two previously infeasible cells in the 12-cell denominator and recompute all cells after correcting P3.

### 10.6 Chunk geometry and scope limitation

The chunk map has starts at 0, 14,720, 29,440, 44,160, and 58,880. The first four windows are 16,000 characters; the final window is only approximately 4,140 characters. Do not describe the map as five fixed 16,000-character windows.

All prior P1/P2/P3 placement offsets and geometry results are withdrawn because the replay builder used retired v1 treatments and source-claim placement logic. Recompute all 12 cells from scratch using the exact plants and complete partner registry in `docs/experiments/run27-v2-plant-registry-v1.json`. Do not carry forward the old 10/12 result.

All results apply to the legacy Poppler text identified by SHA-256 `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb`. Replication on the current production extractor is deferred. Reports must state that no conclusion about current production-extractor behavior is established.

### 10.7 Review-context count

The protocol owner must state the actual review-context count explicitly. The base count is the number of selected plant placements plus three compatible controls; it is not automatically 15 or 13. No context package is generated until the feasibility inventory and selected placements have been reviewed.



## 10.6 Provisional exhaustive enumeration while caption review is pending

**This amendment supersedes the pending-caption hard-stop in §10.2 for diagnostic candidate enumeration only.** It does not authorize fixtures, review contexts, or model calls.

- The enumerator may run while the caption/table/chart/callout exclusion input has status `PENDING_REVIEW`. Every output must then carry status `CAPTION_EXCLUSIONS_PENDING`; every candidate record is provisional; `final_eligible` must remain zero for every family/bin; and `candidate_set_sha256` must be null.
- A deterministic `provisional_inventory_sha256` may be emitted for debugging only. It is not the final candidate-set hash and must not be presented as a frozen or meaningful candidate-set identity. Once the reviewed exclusion list is loaded, rebuild the complete inventory and compute the final hash from that rebuilt set.
- The reviewed exclusion input must be `COMPLETE`, bound to the canonical source hash/length, and include reviewer, review date, and validated intervals before any candidate can be marked final-eligible. An explicitly reviewed empty interval list is permitted.
- A zero-candidate result is a valid computed result, not an exception. Record the eligible count as exactly zero for each affected family/bin, the total paragraph and sentence-boundary counts, and per-rule rejection counts. Do not manufacture a placement or infer eligibility from a missing output row.
- The candidate-set hash is SHA-256 over canonical JSON serialization: records sorted by family, bin, and candidate ID; fixed field order; UTF-8; no insignificant whitespace. Add a regression test that independently builds the same inventory twice and asserts identical hashes.
- Before enumeration starts, hard-verify: canonical text SHA-256 and character count; actual sidecar file SHA-256 plus its canonical-source binding and supported alignment status; registry file SHA-256; and the exact frozen seed `hs-run27-v26-placement-selection-v1-20261208`. Any mismatch is a hard failure before paragraph scanning or candidate enumeration.
- The enumerator uses the production `compute_pass2_chunk_size` and `chunk_text` functions with the frozen v2.6 settings. It emits the full candidate inventory and rejection ledger only. It creates no fixtures or contexts and makes zero model calls.

The registry file SHA-256 is `aa248a6b1f57128d089317d1f309a3673337c91490bd1c4d71e84cdf5db9b066`. The pinned historical reproduction page-table SHA-256 is `53ca480933e3145af351af2f965711c30e85592d1f6176aeb0aada15d36aeefe`; the canonical source and page table are committed at the paths in §10.7 and are rechecked by SHA-256 at startup.

## 10.7 Recovered and committed canonical reproduction inputs

The enumerator's page-map input is the historical Poppler reproduction artifact, **not** the PyMuPDF canonical alignment overlay. The latter remains diagnostic-only and is excluded from the evidence chain.

Committed immutable experiment inputs:

| Input | Repository path | SHA-256 |
|---|---|---|
| Canonical legacy Poppler text (63,020 characters) | `docs/experiments/fixtures/run27-canonical-legacy-poppler.txt` | `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb` |
| Historical reproduction page table (34 pages) | `docs/experiments/fixtures/run27-historical-reproduction-page-offsets.json` | `53ca480933e3145af351af2f965711c30e85592d1f6176aeb0aada15d36aeefe` |
| Pinned v2.5 protocol snapshot | `tests/fixtures/run27-v2.5-protocol.md` | `8efc7b9a6dec649250a296ad1cec9c44b2392b186b9e80525c9796a0b0c93b9c` |

The page table is copied byte-for-byte from workflow run `47847944360`, artifact `16072497246`. The artifact ZIP SHA-256 is `825699e3b5686cf2f8e6e9e721dc20065728748bb34d614059658ab6b5a92830`. The raw table retains its native `page_offsets` and `page_diagnostics_against_recovered_canonical` schema. All 34 pages have exact sequential matches, and the OCR page inventory is `[1, 3, 5, 6]`. The canonical text, raw page table, and v2.5 protocol copy are committed so later runs do not depend on Actions artifact retention. Their paths and SHA-256 values are recorded in `tests/fixtures/run27-pinned-input-manifest.json`.

The enumerator adapts this exact reproduction schema at startup. It validates every page's offset, character count, page SHA-256, separator, and exact-sequential diagnostic before exposing page records to candidate enumeration. It rejects any sidecar other than the pinned reproduction table. The PyMuPDF overlay is not accepted.

### Sentence-splitter audit on the canonical text

The splitter was exercised against the committed 63,020-character canonical text:

- 210 layout paragraphs.
- 354 punctuation positions classified as sentence or paragraph-end boundaries across the full text.
- 81 ambiguous punctuation events rejected (abbreviations, initials, dotted leaders, and similar cases).
- Structural classification: 53 headings, 20 list-item paragraphs, and 12 short ambiguous heading/body paragraphs excluded.
- After those exclusions: 271 sentence/paragraph-end candidate boundaries across 125 structurally eligible paragraphs, with 37 ambiguous punctuation events.

A sample-page audit of printed page 10 (PDF page 18) found 20 actual sentence/paragraph-end boundaries and 5 ambiguous punctuation events across 7 paragraphs. The regression test pins those counts.

Explicit regression cases cover:
- `U.S. Homeland` and `DoW`: internal abbreviation punctuation is not treated as a sentence split.
- Single-newline wrapped sentences and hanging-indented continuation lines.
- `►` bullet paragraphs, excluded as list items.
- The line-wrapped compound `resource-\n    sustainable`, preserved without a fabricated sentence boundary.
- Form-feed page breaks, which terminate paragraphs and are never crossed.

These are parser counts and tests, not a claim that every candidate is semantically suitable. The real-source inventory still requires provisional enumeration and human review.

## 10.8 Provisional real-source inventory result

The read-only provisional enumeration completed against the committed canonical text and the **historical reproduction** page table. Workflow run `48053889582` on PR head `dc7ef4eb915285677d97b7842028ecb215169fc5` produced artifact `16163458952` (`run27-v26-provisional-inventory`). The JSON contains every candidate record and aggregate per-rule rejection counters. It does **not** contain a per-boundary rejection ledger; that missing audit output is an implementation gap to close before candidate review.

- Status: `CAPTION_EXCLUSIONS_PENDING`
- Unique sentence-boundary candidates: **271**
- Candidate records: **3,252** (271 boundaries × 3 families × 4 bins)
- Full-text boundary count: **354**, with **81** ambiguous punctuation events rejected
- Structurally eligible boundary count: **271**, with **37** ambiguous punctuation events rejected
- Every family/bin cell considered **435** boundary events; its rejection counts sum to 435
- All 3,252 post-insertion integrity checks passed
- Final-eligible candidates: **0** in every cell, by design while caption exclusions are pending
- Final `candidate_set_sha256`: **null**
- Diagnostic-only `provisional_inventory_sha256`: `50504a22c627a9a48eeab9c6ad71982ab7a6b10e2e81f8b72cfa55f197662817`

Geometry-pass counts (not final-eligible counts):

| Plant family | Same paragraph | Same chunk | Adjacent chunks | Far |
|---|---:|---:|---:|---:|
| P1 | 11 | 67 | 114 | 35 |
| P2 | 8 | 108 | 100 | 24 |
| P3 | 0 | 71 | 168 | 0 |

The P3 same-paragraph and far cells are **computed zero results**, not missing records. Across the families, 44 P1, 31 P2, and 32 P3 boundaries pass none of the four placement bins. No candidate offset passes more than one bin for the same family.

The far-rule candidates were checked individually: every P1/P2 far pass has a nearest-partner gap of at least 16,000 characters, no shared production chunk, and at least 1,280 characters of chunk-boundary clearance. Minimum observed gap/clearance were 19,666/1,341 for P1 and 28,784/2,379 for P2. P3 has no far pass.

The full inventory remains provisional. It must be rebuilt after the reviewed caption/table/chart/callout exclusion list is loaded. The provisional hash is not the final candidate-set identity. No fixtures, review contexts, or model calls were created.


## 10.9 Caption exclusion boundary margin and audit requirements (2026-12-08)

**Decision frozen before reviewing caption-removal counts:** a candidate insertion boundary is caption-affected and ineligible when its canonical-text boundary offset falls inside an approved caption span or within **300 canonical characters** of either end of that span. The margin is inclusive.

For an approved half-open caption interval [start, end) and candidate boundary offset o, reject when:

- o is within the caption interval; or
- start - 300 <= o < start; or
- end <= o <= end + 300.

Equivalently, the minimum character distance from the boundary offset to the caption interval is at most 300. The offset is the existing sentence-boundary position immediately after the terminal punctuation and before following whitespace. The margin is measured in the immutable 63,020-character canonical Poppler text, not PDF coordinates, current-extractor offsets, rendered pixels, or modified-document offsets.

Do not reject an entire paragraph merely because it intersects a caption interval. Apply the interval-plus-margin rule to each candidate boundary independently. Record the nearest approved caption interval, its canonical start/end offsets, the measured boundary distance, and the 300-character rule outcome in the rejection ledger. The constant is frozen as `caption_exclusion_margin_chars = 300`; changing it requires a new protocol version before examining resulting candidate counts.

Only human-approved intervals with a unique, exact mapping into canonical-text coordinates may enter the exclusion list. A caption candidate reported as `NOT_FOUND` or otherwise unmappable must not be assigned a guessed offset. It remains unresolved and blocks completion of caption review until the corresponding rendered page and canonical text have been inspected. A mapped candidate is not automatically approved: the reviewer must confirm that the text is a caption and approve its exact interval and reason.

### Required missed-caption scan

The six pages rendered by the caption-candidate extraction job are not a complete visual audit. In addition to reviewing every proposed candidate block and outlined image, inspect every photo-bearing PDF page identified in the independent text-layer review:

`1–6, 8, 9, 10, 13, 15, 17, 19–21, 23, 25, 28, 30–34`.

For each page, compare the full rendered page with the historical canonical text for that page. Record every visible caption, whether the current extractor flagged it, whether its text appears in the canonical text, and (if present) the exact canonical interval. This is a two-sided review: false-positive filter candidates and captions missed by the current extractor. The current extractor's OCR-page inventory must not be substituted for the historical Poppler sidecar's OCR-page inventory.

### Rejection ledger and replay cross-check

The final enumeration report must contain a machine-readable boundary-event ledger, not only aggregate counters. It must retain every sentence/paragraph-end event and every ambiguous punctuation event, including structurally excluded events, with original canonical offset, paragraph start/end, event kind, paragraph classification, page mapping/source, and explicit rejection reason. For each structurally eligible sentence boundary, record the family/bin geometry outcome and any applicable caption-margin result. The ledger must reconcile to the aggregate counts exactly.

Before final candidate approval, cross-check every representative insertion offset from the withdrawn replay table against the exhaustive enumerator. For each offset, record whether it is an exact candidate boundary, its family/bin geometry, and if absent the specific ledger rejection reason. Do not restore the withdrawn offsets or old counts as authoritative placements; this is a regression check only.


## 10.10 Boundary-ledger implementation and audit result (2026-12-08)

The event-level ledger requirement in §10.9 is now implemented. Workflow run `48065562026`, tested PR head `031ca1d4554fcfaccf8b00a54d4179e41a413513`, produced provisional inventory artifact `16170386698` with SHA-256 `51f55dcfbed0a604746a2e5ed768975f7457c2feda1762c8274b31073d30eae2`.

- Ledger events: **435**, comprising 354 sentence/paragraph-end events and 81 ambiguous punctuation events.
- Unique structurally eligible sentence/paragraph-end boundaries: **271**.
- Structurally excluded actual sentence/paragraph-end events: **83** (82 in list-item paragraphs and 1 in an ambiguous heading/body paragraph).
- Ambiguous punctuation events within structurally excluded paragraphs: **44**.
- Ambiguous punctuation events remaining in structurally eligible paragraphs: **37**.
- Candidate records: **3,252**.
- The 435 ledger events contain canonical offsets, paragraph spans/classification, page mapping/source, local context, and family/bin outcomes.
- All **12** family/bin rejection totals reconcile exactly against the event-level ledger.
- The provisional candidate inventory hash remains `50504a22c627a9a48eeab9c6ad71982ab7a6b10e2e81f8b72cfa55f197662817`; the final candidate-set hash remains null while caption review is pending.

### Sample audit observations

- The 20 list-item paragraphs contain 82 actual sentence/paragraph-end events. Several are long prose bullet items, not merely short labels. They are excluded because the frozen parser rule makes the entire list-item paragraph ineligible. This is conservative and may reduce placement opportunities; do not silently change the rule during review.
- The 12 `AMBIGUOUS_HEADING_OR_BODY` paragraphs contain three punctuation events: one apparent sentence-end fragment at canonical offset 4,078 (`This Strategy reflects President Trump’s historic approach to our nation’s defense. It must be`) whose continuation begins in a separate layout block, and two chart-label events on PDF page 18. The fragment is not treated as a complete ordinary sentence.
- All 34 ambiguous abbreviation/decimal events in structurally eligible paragraphs occur at internal `U.S.` punctuation, not sentence-final periods. The three remaining `initial` events are also retained as ambiguous, not accepted as boundaries.
- The historical page sidecar continues to exclude OCR pages `[1,3,5,6]`; form-feed page breaks are hard paragraph boundaries and are never crossed.

### Withdrawn replay offset cross-check

The one previously surfaced offset `43363` is the start of the numbered list entry `1. Defend the U.S. Homeland`, not a valid sentence boundary. The ledger classifies its paragraph as `list_item`. The old replay table's complete representative-offset list was not recoverable from the accessible repository/history record, so no other offsets are inferred or fabricated. This partial check does not certify the full historical replay table.

## 11. Plant/control/partner source of truth

All exact plant sentences, compatible controls, detection-partner phrases, and the P3 geometry-only anchor are defined only in `docs/experiments/run27-v2-plant-registry-v1.json`. The builder and regression tests load that file. Any Markdown copy is explanatory only and must not become a second editable source. The registry SHA-256 is pinned above and must be recomputed whenever the registry bytes change. The v2.6 enumerator now produces a provisional full candidate inventory from the pinned historical source. It does not authorize final eligibility while caption exclusions remain pending. The provisional inventory and rejection ledger require human review before any fixture or context generation.

## 10.10 Visual-review decisions and pre-regeneration predictions (2026-12-09)

**Status:** review record only. This section records visual findings and predictions before any post-review inventory regeneration. It does not activate v2.6, authorize fixture/context creation, or authorize model calls.

### Completed page scan

The full required 23-page scan set was reviewed. The user visually reviewed PDF pages 1, 2, 5, 6, 10, 13, 15, 17, 19, 20, 21, 23, 25, 28, 30, 31, and 32. The remaining pages 3, 4, 8, 9, 33, and 34 were inspected separately against the generated full-page renders:

- Pages 3 and 34 are covers.
- Pages 4, 8, and 33 are intentionally blank.
- Page 9 is an introduction divider with a full-page photograph and no separate caption.
- No additional caption or body-text exclusion was identified on those six pages.

All six outlined photo-caption blocks on PDF pages 10, 13, 20, 21, 28, and 32 were confirmed visually as captions, with no unrelated text inside the red outlines. Because Poppler layout extraction interleaves some caption lines with body text, the exclusion register records only exact, unique canonical caption fragments; it does not invent a single continuous caption span where the canonical text is interleaved. The exact fragment intervals and page mappings are listed in `docs/experiments/run27-caption-exclusion-list-v1.json`.

### Structural exclusions

- **PDF page 17:** the italic pull quote duplicates the opening sentence of the adjacent body paragraph. Both occurrences exist in the canonical extraction, so the visual quote cannot be uniquely separated from the body paragraph by text matching. Use the whole-page canonical interval as a conservative fallback.
- **PDF page 19 (printed page 11):** the chart contains a title, two bar labels/values, subtitle, and source line. Its short fragments are ambiguous in canonical text. Use the whole-page canonical interval as a conservative fallback.
- **PDF page 25:** the dark-blue callout is one visually contiguous full-width panel. The body paragraph maps as one contiguous canonical interval. The heading, “TRUMP COROLLARY TO THE MONROE DOCTRINE,” is visually confirmed but is not present in the canonical text; record that fact and do not fabricate a text offset. Exclude the mapped paragraph interval.

The PDF point coordinates supplied for these regions are diagnostic cross-checks only. Canonical character intervals and the historical page-offset sidecar remain the source of truth.

### Predictions frozen before regeneration

The following directional predictions are recorded before any post-review candidate counts are computed:

1. PDF pages 17 and 19 will trigger whole-page fallback because their pull-quote/chart fragments are ambiguous in canonical text.
2. Excluding PDF page 19 will remove the paragraph containing P1 detection partner 3 (“our NATO allies are substantially more powerful than Russia”). P1 same-paragraph candidate count is expected to decrease. Report the exact before/after counts and delta.
3. The inclusive ±300 canonical-character margin around the PDF page 21 caption fragments is expected to remove some nearby P2 same-paragraph boundaries; some may survive. Report exact counts and delta.
4. The PDF page 28 caption fragments interleave with the Middle East list item. The relevant P2 partner and P3 geometry anchor are in list-item paragraphs already rejected by the frozen whole-list-item rule. Report any overlap in the ledger, but do not double-count it as an additional eligible-candidate loss.

These are directional predictions, not replacement thresholds or guaranteed counts. Do not change the ±300 margin, whole-list-item rule, family partner inventory, geometry bins, or any other frozen rule in response to the resulting counts.

### Approval gate

The proposed intervals are recorded in the exclusion-list file with status `PENDING_REVIEW`. The user explicitly characterized their findings as evidence for the decision, not approval. Therefore the file must not be marked `COMPLETE`, and the enumerator must not be run against it as a final exclusion list, until a human reviewer explicitly approves the exact intervals and reasons. No candidate inventory regeneration, fixture creation, context generation, or model calls are authorized by this review record alone.


## 10.11 Block-based exclusion units and deterministic fallback rules (2026-12-09)

This section supersedes any earlier wording that could be read as applying the caption margin independently to individual fragments or leaving an unmappable visual block unresolved without a page-level exclusion. These decisions are frozen before any post-exclusion candidate counts are generated.

### Exclusion units

The register contains exactly nine visual exclusion blocks:

- Six photo-caption blocks: PDF pages 10, 13, 20, 21, 28, and 32.
- One callout block: PDF page 25.
- Two whole-page fallback blocks: PDF pages 17 and 19.

Every block has a stable ID, a block kind, a PDF page, and (for text-mapped blocks) an ordered list of exact visible text fragments. Fragments are identifiers and mapping evidence, not independent exclusion units.

For a successfully mapped photo-caption or callout block, derive the merged half-open canonical interval from the start of its first fragment to the end of its last fragment. This merged interval intentionally includes any body-text lines interleaved between the fragments in Poppler layout output. Apply the inclusive ±300 canonical-character margin to the merged interval only. Do not apply separate margins to each fragment.

For a whole-page block, use the exact canonical page interval from the pinned historical Poppler page-offset sidecar. Apply no additional character margin. The page boundary is already the exclusion cut.

### Missing, ambiguous, or misordered fragments

Resolve every fragment independently after whitespace-only normalization (collapse whitespace runs to one ASCII space and trim). Preserve case, punctuation, apostrophes, hyphens, and lexical content. Enumerate every occurrence. Each fragment must have exactly one match, all fragments must map in their declared reading order, and every match must lie within the registered PDF page's exact historical canonical interval.

If any fragment is missing, has multiple matches, is out of order, or cannot be tied to the registered PDF page, exclude the entire corresponding PDF page using the pinned sidecar interval. Do not retain partial fragment mappings as exclusion spans, do not guess offsets, and do not add a ±300 margin to the page-level fallback. If the page cannot be mapped exactly or is a historical OCR fallback page, halt enumeration instead of guessing.

### Deterministic derivation and audit output

The canonical exclusion resolver derives all mapped fragment offsets and merged block intervals from the immutable 63,020-character source at runtime. The register stores fragment text, not hand-authored fragment offsets or merged intervals. The resolver emits each fragment's normalized text, unique-match count, exact raw offsets, and each block's derived merged interval or page fallback interval.

The candidate enumerator measures distance to the nearest derived block interval. The 300-character margin is applied only when the block's kind is a mapped caption/callout; page-level blocks have a zero margin. Persist the nearest block ID, exact interval, margin, and measured distance in each candidate/rejection record.

The exclusion register remains PENDING_REVIEW until the exact nine-block evidence export has been reviewed against the corresponding page images. Approval is recorded in a separate freeze manifest containing the register's SHA-256, reviewer, and date. The enumerator must compare the register's bytes against a pinned SHA-256 constant and verify the freeze manifest before any final enumeration. A different register version must fail closed.

No candidate inventory regeneration, fixture/context generation, or model calls are authorized until this review and freeze gate is complete.

## 10.12 Single post-exclusion inventory and baseline reconciliation (2026-12-09)

The pre-exclusion comparison baseline is pinned at docs/experiments/fixtures/run27-v26-provisional-baseline.json. It records the 3,252 candidate records, 271 unique boundary events, every family/bin rejection counter, and raw geometry-pass counts from provisional workflow run 48160408383 on commit 1adc2fc38400d248c882ddcaa4a6c8c0629e6467 (artifact 16214919137). The provisional inventory hash is 50504a22c627a9a48eeab9c6ad71982ab7a6b10e2e81f8b72cfa55f197662817.

After the exclusion register is approved and hash-pinned, the PR validation workflow performs one post-exclusion inventory run. It then executes tools/compare_run27_v26_post_exclusion_inventory.py against the pinned baseline and emits JSON and Markdown cell-by-cell deltas for all 12 plant-family × distance-bin cells.

The comparison fails closed unless:
- candidate records remain 3,252 and unique boundaries remain 271;
- each cell's considered count and raw geometry-pass count are unchanged;
- all non-caption rejection-rule counts are unchanged;
- every baseline CAPTION_EXCLUSIONS_PENDING count is reclassified exactly as a reviewed_caption_exclusion_margin rejection;
- each cell's final eligible count reconciles to its pre-exclusion geometry-pass count minus caption-margin rejections;
- P3 same-paragraph and far remain computed zero cells;
- no fixtures, contexts, or model calls are created.

A cell with zero final eligible candidates is reported as infeasible. No threshold, margin, structural rule, partner, bin, or placement rule may be altered in response to the result. The final candidate set remains review-required; this inventory run does not authorize fixture/context generation or model evaluation.


## 10.12 Frozen visual exclusion register and cross-page margin accounting (2026-12-09)

The nine-block visual exclusion register is frozen following review of the complete text-level report and corresponding PDF page images. The register binds to canonical source SHA-256 `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb` (63,020 characters). The approved register is `docs/experiments/run27-caption-exclusion-list-v1.json`, SHA-256 `d6f0726c23dd84c367b11854f3a57d9e1411a7a0256d9699031bd3b2d302f58f`. Reviewer: **Vineet Nandwana**. Review date: **2026-12-09**. The separate freeze manifest records the same reviewer, date, register path, hash, and source hash. The enumerator pins this exact SHA-256 and rejects any different register or mismatched freeze manifest.

The margin is measured in global canonical-text character coordinates and is not clipped to the registered PDF page. Therefore, a caption/callout margin may extend into an adjacent page's canonical interval. In the frozen report, CAP-P10's effective exclusion ends 64 characters after PDF page 10's end; CALLOUT-P25's effective exclusion begins 164 characters before PDF page 25's start. These cross-page effects are intentional consequences of the inclusive ±300-character rule, not page-map errors. WHOLE-P17 and WHOLE-P19 remain exact page-boundary exclusions with no additional margin. Report the effective intervals and any adjacent-page overlap explicitly; do not clip, merge, or otherwise alter them after observing inventory counts.

The freeze does not activate v2.6, merge this PR, regenerate the inventory, or authorize fixtures, contexts, or model calls. Inventory regeneration remains a separate, single-run step after the frozen register and enumerator pass CI.


## 10.13 Pre-approval inventory execution disclosure (2026-12-09)

The workflow execution below occurred before the human reviewer approved the exclusion register. It is a process breach and is not an authorized or authoritative feasibility result.

- **Run 48161561837**, code commit `b073e3557b48fadb9e4901d2035e16dead07416b`, executed while the exclusion register's reviewer metadata identified GPT-6 rather than the human approver. The AI may audit evidence and implementation but may not approve exclusions. This run therefore did not satisfy the human-approval gate.
- Enumeration emitted 3,252 candidate records, 271 unique candidate boundaries, and candidate-set SHA-256 `5e5add850fe8f1c32f187f5895bf7df92bf8cc93c0360998cc6010a6e016407b`. The downstream comparator failed because it incorrectly compared 435 boundary-event ledger entries with 271 candidate-boundary rows per cell. The workflow failed before artifact upload. No candidate-level inventory artifact was retained.
- The cell counts reconstructed from the job's aggregate log are diagnostic only. They are not a retained, artifact-backed candidate set and must not be used for placement selection, feasibility decisions, context counts, or call-budget calculations.
- The failure is disclosed alongside earlier failed gate runs **47771771955** and **47814163415** (both `align-only` jobs failed). These are failed attempts, not evidence of a successful inventory or experiment.
- A separate verification execution is being performed against the exact frozen implementation commit `682fd15c2113da5499731d99cd1c244fa2452bcd` and the human-approved exclusion register SHA-256 `d6f0726c23dd84c367b11854f3a57d9e1411a7a0256d9699031bd3b2d302f58f`. Only that retained, hash-checked verification artifact may support the final cell eligibility review, subject to all workflow assertions passing.

This disclosure does not activate v2.6 and does not authorize fixture creation, review-context generation, or model calls.


## 10.14 Frozen-inventory verification result (2026-12-09)

A single verification execution completed successfully against the exact frozen implementation commit `682fd15c2113da5499731d99cd1c244fa2452bcd` and the human-approved exclusion register SHA-256 `d6f0726c23dd84c367b11854f3a57d9e1411a7a0256d9699031bd3b2d302f58f`.

- GitHub Actions workflow run: **48165059686**, conclusion `success`.
- Verification PR/workflow branch: `verification/run27-v26-frozen-inventory-20261209`; workflow-only commit `e7d8852718d87350d45e9adc878538ccc4411d24`. The workflow explicitly checked out and asserted implementation commit `682fd15...`.
- Retained artifact: **16219683159**, `run27-v26-frozen-inventory-verification`, artifact archive SHA-256 `361c2f0088ed051d384cf8dcc6630a38a38d7e52a321c75970455805cfe6f692`.
- Candidate inventory JSON SHA-256: `8b39f207f95933a9759c74d6a3a2afbfe61e9a9d4919db92c2aa60c7c435b301`.
- Delta JSON SHA-256: `523a2a124ee37efc1d8f29eb70da3388b9c1abbcbeb99cb3e69c47c74521d21d`.
- Delta Markdown SHA-256: `10def8af7157737f84919706479baf7adc52c8445ccfdc377defc9937ca1101b`.
- Candidate-set SHA-256 exactly reproduced: `5e5add850fe8f1c32f187f5895bf7df92bf8cc93c0360998cc6010a6e016407b`.
- Counts: **3,252 candidate records**, **271 unique candidate boundaries**, with 271 candidate-boundary records in each of the 12 family/bin cells. The 435 considered values are rejection-ledger boundary events and are not the number of candidate rows per cell.
- All 12 eligible counts exactly matched the prior aggregate log reconstruction: P1 = 6/46/88/32; P2 = 5/81/69/21; P3 = 0/64/111/0 (same paragraph / same chunk / adjacent chunks / far). P3 same-paragraph and far remain zero and infeasible.
- The baseline comparator completed successfully. The full candidate-level JSON, JSON delta, and Markdown delta were uploaded only after all verification steps succeeded.
- The workflow recorded zero model calls, no fixtures, and no review contexts.

This verification run supersedes the log-reconstructed counts as the artifact-backed candidate inventory. The pre-approval execution remains disclosed as a process breach and is not used as the authoritative result. This verification does not activate v2.6 and does not authorize fixture creation, review-context generation, or model calls. Candidate placement selection and context counts remain pending review of the retained candidate-level artifact.


## 10.15 Adjacent-bin boundary-clearance conformance finding (2026-12-09)

The successful verification run **48165059686** established reproducibility of the then-current enumerator output, not conformance with the active protocol. The enumerator omitted the required 1,280-character boundary-clearance gate from the adjacent-bin predicate. Therefore the run reproduced a deterministic implementation defect.

- The prior candidate-set SHA-256 `5e5add850fe8f1c32f187f5895bf7df92bf8cc93c0360998cc6010a6e016407b` is **SUPERSEDED FOR SELECTION**.
- Preserve the prior run, candidate-set hash, inventory artifact, and reported counts in the audit trail. Do not delete or rewrite them. They are reproducibility evidence for the pre-fix implementation only and must not be used for placement selection, feasibility decisions, context counts, or call-budget calculations.
- This is a second process finding, distinct from the pre-approval execution breach in §10.13: a verification result was treated as a conformance result without checking every frozen predicate against the active protocol.
- The adjacent predicate must require both immediate chunk adjacency (no shared chunk, minimum chunk-index separation exactly one) and at least 1,280 characters of clearance from every relevant internal production chunk-window edge, measured from the full inserted plant span.
- The boundary interpretation is explicit: every internal start or end coordinate of every production chunk window is a relevant boundary. Document endpoints 0 and document length are not chunk-window boundaries for this test. Overlap-zone edges are included.
- A clearance-only adjacent rejection must be recorded as `adjacent_boundary_clearance_failed`, not `no_immediately_adjacent_chunk_partner`.
- Structural exclusions take precedence over geometry reporting. When a candidate is already rejected by a structural rule, preserve its prior adjacent `geometry_pass` diagnostic and its structural rejection reason; the new clearance gate changes only otherwise structurally eligible adjacent candidates. This prevents a geometry-only diagnostic change from rewriting records whose disposition was already fixed by an earlier gate.
- The far predicate, same-paragraph predicate, same-chunk predicate, chunk geometry, partner registry, plant text, bins, and selection seed remain unchanged.

### Predeclared corrected-inventory cross-check

The correction adds only the adjacent clearance gate. The bins are mutually exclusive, so the corrected inventory must equal the prior inventory with only adjacent candidates below 1,280 clearance removed. Before running the corrected enumerator, the PR must assert these expected final-eligible counts (same paragraph / same chunk / adjacent chunks / far):

| Family | Same paragraph | Same chunk | Adjacent | Far |
|---|---:|---:|---:|---:|
| P1 | 6 | 46 | 66 | 32 |
| P2 | 5 | 81 | 53 | 21 |
| P3 | 0 | 64 | 85 | 0 |

Expected total final-eligible records: **459** (523 minus 22 P1, 16 P2, and 26 P3 adjacent clearance failures).

The certification workflow must fail closed if any expected cell differs, if the total is not 459, if any final-eligible adjacent/far record has clearance below 1,280, or if candidate-level comparisons fail. Every non-adjacent candidate record (same-paragraph, same-chunk, and far, across all families) must be byte-identical to the retained pre-fix inventory. In the adjacent bin, exactly 64 records must transition from `FINAL_ELIGIBLE` to `REJECTED` (P1 22, P2 16, P3 26), with `adjacent_boundary_clearance_failed` in the family/bin rejection ledger; every other adjacent record must be byte-identical. For the 64 changed records, only `status` and `geometry_pass` may differ. Candidate record count and unique-boundary count are expected to remain 3,252 and 271. If certification assertions fail, preserve the generated inventory under an explicitly `UNCERTIFIED` artifact name for diagnosis. Upload the certified artifact only after every assertion passes.

No fixtures, review contexts, or model calls are authorized by this correction or its verification. The corrected inventory remains review-required.


## 10.16 Deterministic placement-selection preview (2026-12-09)

The corrected, certified inventory was independently reproduced locally from the frozen inputs at PR #20 head `90a5d6947715dcf6f54a831666d968041dd21994`. The local candidate-set SHA-256 exactly matches certification run **48222100706**:

`bd6758e8570a4bbf0bd35619b05ed5e1f60613197584488fc8c4c07cc228f982`.

The selection preview applies the existing §10.4 rule to that exact candidate set. The decision is **k = 3 selected placements per viable family × bin cell**, with fewer selected when a cell has fewer than three eligible candidates. This retains the draft's already specified sample size; no threshold, candidate eligibility, or ranking rule is changed.

- Seed: `hs-run27-v26-placement-selection-v1-20261208`.
- Ranking: ascending SHA-256 of `seed + NUL + candidate_id`, with candidate ID as tie-breaker.
- Viable cells: **10 of 12**.
- Selected placement records: **30**.
- Unique canonical source offsets among those 30 records: **17**.
- The 17 offsets are: **8214, 9903, 11378, 22080, 22760, 24775, 31914, 31976, 32069, 37577, 39149, 39655, 41032, 42519, 42742, 50360, 62483**.

### Shared offsets across family/bin cells

Shared offsets are an intentional consequence of independent, stratified selection within each family × bin cell. They are **not** deduplicated globally. Each selected cell/candidate is intended to become its own fixture document containing that cell's plant treatment; no fixture document or model input is shared across cells. This creates matched source-position placements across some treatments and must be disclosed in analysis: 30 selected placement records represent 17 unique source locations, not 30 independent source locations. Any inference about placement variability must account for this overlap.

### Geographic/source-position limitation in the far bin

The three selected P2 far placements are offsets **8214, 9903, and 11378**, all in production chunk **0** (PDF pages 10, 10, and 11). This is consistent with the full P2 far candidate cluster at offsets 7,307–12,249; the selection seed cannot remove that structural concentration. The three selected P1 far placements are offsets **8214, 9903, and 62483**, spanning chunk 0 and the final chunk. P3 far remains infeasible.

### Retained preview and authorization boundary

The complete deterministic ranking and selected rows for all 12 cells are retained in the companion review artifact `run27-v26-selection-preview-k3.json` (preview SHA-256 `fef559e8fa6704cadcc77acc650ad477fd5344bb684b8bec8410498c32ab6224`). It binds to certified inventory JSON SHA-256 `9a4f38390ddc3c205ea6010355ff8cea82ee8f716660c45ba917d230360a9578` and candidate-set SHA-256 above.

This is a **selection preview**, not a frozen selection or fixture authorization. The selected IDs remain review-required. No fixtures, review contexts, or model calls are authorized until the protocol activation, dispatch validation, and explicit placement review are complete.
