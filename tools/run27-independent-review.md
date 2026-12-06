# Run 27 independent review and adjudication reconciliation

Date: 2026-12-06

## User second-opinion assessment (post-output; not blind)
The gold-set author reviewed the pasted 15 Arm A candidates after seeing the outputs. Treat this as an informed but post-hoc human assessment, not independent ground truth.

- G1: 0/3 Arm A; no Arm B title-level hit. A6 reuses Joint Force rebuilding language for a different tension.
- G2: 0/3 strict. A13 is partial/disputed. Arm B burden-sharing/unilateral-action titles are adjacent but require quote-level review.
- G3: A7 is disputed after the exact candidate-quote audit; A2/A11/A14 are semantic-only overlaps and miss strict scoring.
- G4: 0/3 strict. A15 is partial because it omits the allied-rewards linkage.
- N1/N2: no false positives identified by the reviewer.
- Overcalls identified: A3, A4, A6, A8, A9. A1/A12 remain plausible novel tensions requiring review.

## Experimental interpretation
- Arm A pre-registered target (at least 2/4 strict hits) was not met.
- The earlier assertion that Arm B returned zero candidates was an extraction/counting bug: the harness counted `findings` but exact Pass 2 outputs use `insights`. Raw Arm B responses contain 17 candidates across three repeats.
- The six-call experiment therefore does not support the claim that the exact production contract suppresses candidate generation.
- G1 absence from both arms weakens the hypothesis that chunking is the principal NDS failure cause. Do not build a cross-chunk stage for this NDS based on current evidence.

## Disagreements and status
No completed independent adjudication-only workflow result was found as of this review. The workflow was created but not dispatched. Therefore there is no machine adjudication to reconcile yet.

The following remain DISPUTED pending quote verification and independent review:
1. A7 G3 candidate: its second quote is interrupted by an image caption in the extraction stream. The source passage is correct in reading order, but the submitted quote is not contiguous in the uncleaned text. Cause code: `EXTRACTION_INTERLEAVE`.
2. A13 partial G2: assess whether its evidence supports the same refusal/backfill tension or merely a generic division-of-labour statement.
3. A15 partial G4: assess whether absence of an explicit allied-rewards linkage makes it a different industrial-capacity concern.
4. A1/A12 and A9: review as potentially novel Homeland-priority/global-strike tensions, not gold hits.
5. A3, A4, A6, A8, A9: retain reviewer overcall flags. In particular, destruction of a nuclear programme does not contradict the adversary's possible future intent to rebuild it.

## Extraction findings from the uploaded source PDF
The PDF's own PyMuPDF text layer on printed page 2 (PDF page 10) preserves the sentence in order:
`... eroding our military’s readiness and delaying modernization. They ...`
The photo caption follows the sentence in the PDF text layer. The canonical extracted text previously inspected interleaves the caption into this sentence. This is a canonical-extraction defect, not a PDF text-layer defect.

For G3, the sentence begins on printed page 13 and continues on printed page 14. The PDF text layer preserves the continuation:
`... if our allies and partners invest properly in their defenses,`
followed on the next page by
`consistent with the new global standard set at the Hague Summit, together we can generate more than enough forces to deter potential opponents, including if they act concurrently.`
The exact candidate quote must be checked against the canonical extraction before it is counted. A page-aware faithful extraction should retain page boundaries as metadata while allowing exact normalized matching across adjacent pages where the sentence is continuous.

## Follow-up experiment
A separate one-call G1 two-passage probe is prepared. It uses only the printed-page-2 and printed-page-5 source passages, the frozen Run #27 red-team model, temperature 0, and a single request. It is not a cross-chunk architecture proposal and does not alter production.


## Follow-up source-quote audit: A7
The uploaded PDF's PyMuPDF text layer confirms both gold G3 evidence phrases exist in the document:
- The simultaneous-major-wars passage is a contiguous source span on printed page 3 (PDF page 11).
- The gold phrase `together we can generate more than enough forces to deter potential opponents, including if they act concurrently` is a contiguous source span on printed page 14 (PDF page 22).

However, A7's actual `source_quote_b` is a longer stitched quotation beginning `Taken together, our alliance network is far wealthier...` and extending through `As a result...`. That full candidate quote does **not** occur as one contiguous normalized span in the canonical `source-extracted.txt` or in the PDF's page-aware text extraction: the photograph caption interrupts the sentence on printed page 13 before its continuation on page 14.

Therefore:
- The underlying gold G3 phrase is present in the source.
- A7's first quote is verbatim.
- A7's second submitted quote is not verbatim as submitted.
- Under the existing strict candidate-grounding rule, A7 is **DISPUTED, not yet a confirmed strict G3 hit**. Do not repair the candidate quote post hoc by trimming it to the matching substring. The gold quote and the candidate's submitted evidence are separate objects.

This is a concrete example of why the source-quote audit must precede strict gold scoring.


## User-confirmed corrected adjudication (2026-12-06)

The gold-set author accepted the A7 downgrade. Corrected Arm A strict tally:
- G1: 0/3 strict hits.
- G2: 0/3 strict hits.
- G3: 0/3 strict hits after A7 is disputed.
- G4: 0/3 strict hits.
- G3 semantic theme: present in all three repeats (A2/A7 in repeat 1, A11 in repeat 2, A14 in repeat 3). This is semantic signal only, not strict evidence recall.
- Conclusion: the detector appears to identify the G3 tension, but its submitted quoted evidence does not survive strict source matching.

## Quote-dispute cause taxonomy

Use exactly one primary cause code per disputed quote:
- `EXTRACTION_INTERLEAVE`: the passage is correct in reading order, but a caption/figure block interrupts the canonical text stream. A7's second quote is this case. The model omitted the caption when quoting; classify as extraction repair, not fabrication.
- `MODEL_STITCH`: the model joins distinct source passages, including with ellipses or transitions, into one quote that is not a contiguous source span.
- `MODEL_FABRICATED`: quoted wording is absent from the source, including after image-aware block extraction and conservative normalization.

Do not collapse these into one generic “ungrounded quote” label. Preserve the raw submitted quote and the exact matching/absence evidence. No post-hoc candidate quote repair.

## Extraction repair specification

Fix extraction, not the matcher:
- Use PyMuPDF page blocks (`page.get_text("blocks")`) and span font sizes from `page.get_text("dict")`.
- Identify embedded image rectangles with `page.get_image_info(xrefs=True)`.
- Remove a text block as a caption only when small font size and spatial overlap/proximity to an image both support that classification.
- Preserve original PDF block order when reflowing, rather than globally sorting columns by x/y.
- Keep page boundaries and OCR fallback. Keep strict contiguous quote matching on the cleaned text unchanged.
- Test A7 (printed page 2 / PDF page 10), G1, and the Iran quotation case. Confirm the cleaned source retains all body text and removes only caption/figure text.

## G1 three-call probe preregistration

The one-call probe is superseded. The three-call test has a frozen pre-registration at `tools/run27-g1-three-call-preregistration.md`:
- Expectation: at least 1 of 3 calls produces a grounded G1-type tension.
- 0/3: do not count G1 as a detector failure or miss; relabel it arguable because “strongest now” and “rebuilding to stay ahead” may be compatible.
- At least 1/3: pairing was a limiting factor for G1 under this narrow two-passage test; this does not establish general detector reliability.
- All three calls use the same two passages, same model, temperature 0, JSON output, and no retries. Invalid/incomplete responses are not positives and make the experiment incomplete.

## Run sequencing and current status

Requested sequence: dispatch the three-call G1 probe first, then dispatch adjudication-only and inspect its verdict table. Neither workflow has been dispatched from this session yet. GitHub connector has no workflow-dispatch action and there is no authenticated GitHub browser profile currently available. Do not report either run as started or completed until a corresponding Actions run ID is observed.


## Complete quote-dispute cause ledger (all six calls)

The original canonical-source audit had 62 nonempty quote fields: 37 matched and 25 failed. The 25 failures were classified by testing against the block-aware cleaned source, then separating explicit ellipsis stitching from absent wording.

| Candidate | Field | Cause |
|---|---|---|
| A1 | source_quote_a | `MODEL_STITCH` |
| A2 | source_quote_b | `EXTRACTION_INTERLEAVE` |
| A3 | source_quote_a | `MODEL_STITCH` |
| A4 | source_quote_a | `MODEL_STITCH` |
| A4 | source_quote_b | `MODEL_STITCH` |
| A6 | source_quote_a | `MODEL_STITCH` |
| A6 | source_quote_b | `MODEL_STITCH` |
| A7 | source_quote_b | `EXTRACTION_INTERLEAVE` |
| A8 | source_quote_a | `MODEL_FABRICATED` |
| A9 | source_quote_b | `MODEL_FABRICATED` |
| A11 | source_quote_b | `EXTRACTION_INTERLEAVE` |
| A12 | source_quote_a | `MODEL_STITCH` |
| A13 | source_quote_a | `MODEL_STITCH` |
| A14 | source_quote_b | `EXTRACTION_INTERLEAVE` |
| B1 | source_quote_a | `MODEL_FABRICATED` |
| B1 | source_quote_b | `MODEL_FABRICATED` |
| B3 | source_quote_a | `MODEL_FABRICATED` |
| B3 | source_quote_b | `MODEL_FABRICATED` |
| B4 | source_quote_b | `EXTRACTION_INTERLEAVE` |
| B8 | source_quote_b | `EXTRACTION_INTERLEAVE` |
| B10 | source_quote_b | `EXTRACTION_INTERLEAVE` |
| B12 | source_quote_a | `MODEL_FABRICATED` |
| B14 | source_quote_a | `EXTRACTION_INTERLEAVE` |
| B15 | source_quote_b | `EXTRACTION_INTERLEAVE` |
| B16 | source_quote_a | `MODEL_FABRICATED` |

Counts: **9 `EXTRACTION_INTERLEAVE`, 8 `MODEL_STITCH`, 8 `MODEL_FABRICATED`**. Two quote fields were empty and are not included in the 62 nonempty fields.

Classification procedure:
1. A quote absent from the canonical extraction but present as a contiguous normalized span in the block-aware cleaned extraction is `EXTRACTION_INTERLEAVE`.
2. Otherwise, a quote containing ellipsis stitching separate source spans is `MODEL_STITCH`.
3. Otherwise, wording absent from the cleaned source is `MODEL_FABRICATED`.

This is a retrospective cause audit, not a retroactive change to the frozen strict tally. A7 remains disputed in the Run #27 historical adjudication; the new extractor is a prospective repair, and future strict matching must run against its cleaned text. No candidate quote is manually edited.

## Block-aware extraction implementation and verification

Implemented on the diagnostic branch:
- PyMuPDF `page.get_text("blocks")` supplies paragraph blocks; font sizes are read from `page.get_text("dict")` by matching block bounding boxes.
- `page.get_image_info(xrefs=True)` supplies image rectangles. Caption/figure text is removed only when it is small-font and spatially overlaps/touches an embedded image.
- Running header/footer blocks are removed by their page-position bands so page furniture cannot interrupt a quote crossing a page boundary.
- Original PDF block order is preserved; there is no global x/y sort that could interleave columns.
- OCR fallback remains for pages whose cleaned text is sparse. Strict contiguous quote matching is unchanged.
- Run metadata now records caption blocks and page-furniture blocks removed per page.

Regression cases cover:
- G1: “eroding our military’s readiness and delaying modernization” on printed page 2.
- A7: the allied-network passage across printed pages 13–14, with the intervening Hague Summit photo caption removed.
- Iran: “it appears intent on reconstituting its conventional military forces” on printed page 12.
- Synthetic embedded-image caption removal and sparse-page OCR fallback.

GitHub Actions offline regression run **47678152771** completed successfully: **386 passed in 5.57s**. This verifies the extraction regressions and existing offline suite, not a new live pipeline run.

## Current run-dispatch status

The three-call probe and adjudication-only workflows are prepared but have **not** been dispatched. The GitHub connector available in this session can inspect and edit repository content but exposes no workflow-dispatch action. There is no authenticated GitHub browser profile connected. Do not treat the automatic offline-tests workflow as either requested experiment. Dispatch order remains G1 three-call probe first, adjudication-only second.


## Gold-set versioning after extraction repair

- `tools/nds_gold_set_run27_v1.1.json` freezes the exact gold set used for the historical Run #27 adjudication against its original canonical extraction. The adjudication-only workflow is pinned to this file so the historical result cannot silently change.
- `tools/nds_gold_set.json` is now prospective v1.2. It restores G1 evidence quote 4 to the original `readiness and delaying modernization` phrase because the cleaned block extraction makes it contiguous again.
- This is not a matcher change: normalization remains whitespace/typography normalization only, with exact contiguous source-span matching. The two-distinct-evidence threshold is unchanged.
- The frozen historical strict tally remains 0/4 in each Arm A repeat. The new extraction is not used to retroactively upgrade A7 or any Run #27 candidate.


## Corrected extraction coverage and quote-cause audit (supersedes earlier ledger)

The earlier 9/8/8 cause counts are withdrawn. They treated capitalization, terminal punctuation and some caption-interleaved quotes as model fabrication. The revised mechanical audit is recorded in `tools/run27-extraction-quote-audit.md`, and the reproducible classifier is `tools/audit_run27_quote_causes.py`.

The matching rule is case-insensitive exact contiguous matching after Unicode typography/whitespace normalization and terminal-punctuation stripping only. No fuzzy matching can award a strict grounding pass. Failed-field diagnostics use:
- `EXTRACTION_INTERLEAVE`: exact in cleaned source, absent from raw source.
- `MODEL_STITCH`: two or more separate source spans joined.
- `MODEL_ALTERED`: at least 95% candidate-token coverage, in order, within one local source span.
- `MODEL_FABRICATED`: none of those conditions.

Re-audit of the 25 previously failed fields:
- 16/25 now match exactly after cleaning/normalization.
- 10 are `EXTRACTION_INTERLEAVE`.
- 6 are `NORMALIZATION_RECOVERED` (already in raw source; trivial normalization had been too narrow).
- The remaining nine are 6 `MODEL_STITCH`, 1 `MODEL_ALTERED`, and 2 `MODEL_FABRICATED`.
- The fabricated count is **2**, not 8.

A9 was inspected directly. Its first quote matches after casefolding. Its second quote is a contiguous source prefix ending at “Homeland”; stripping the submitted terminal period makes it an exact match before the source continues “, thereby providing…”. It is not fabricated.

The revised PDF extraction audit found 34 pages, 103 removed text blocks (97 running headers/footers and 6 photo captions), and OCR fallback on PDF pages 5 and 6. The sidecar records raw and cleaned page text, every removed block with its exact text/bounding box/reason, OCR raw text and removed OCR lines, and source hashes. The GDP chart title/source credit and `$26 Trillion`/`$2 Trillion` labels are preserved; the Trump Corollary callout on PDF page 25 is preserved.

The source-level audit found all 17 prospective v1.2 gold quotes as exact contiguous spans on their registered pages. The new test makes 17/17 a hard acceptance threshold. The historical Run #27 strict tally remains frozen; A7 is not retroactively upgraded.

## G1 probe interpretation correction

The three-call probe is explicitly a **forced-pairing ceiling test**. A positive means only that the model can recognize G1 when handed the two passages. It does not show that the production pipeline would retrieve or pair them. At 0/3, G1 is relabelled arguable, not a detector failure. The pre-registration now states both interpretations.


The corrected extractor and the complete coverage regression now pass on PR #14: GitHub Actions run 47682452132, **394 passed in 41.65 seconds**. The test asserts 17/17 v1.2 evidence quotes and verifies the Monroe Doctrine callout and all named GDP chart text survive extraction. It also checks that every removed PDF text block is explicitly classified as either running header/footer or photo caption and is retained in the sidecar.
