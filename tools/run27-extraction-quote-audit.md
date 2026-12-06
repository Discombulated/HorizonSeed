# Run 27 extraction and quote-cause audit

Date: 2026-12-06
Status: source-level audit and GitHub regression complete.

## Matching rule

The historical strict tally remains frozen. For prospective extraction and quote verification:
- Unicode typography and whitespace are normalized.
- Matching is case-insensitive.
- Terminal punctuation is stripped from both the submitted quote and source span.
- The remaining text must be an exact contiguous source span. No fuzzy or paraphrase matching is used to award a grounding pass.

For diagnosing failed quote fields only:
- `EXTRACTION_INTERLEAVE`: exact contiguous span exists in the cleaned extraction but not in the original canonical extraction.
- `MODEL_STITCH`: two or more distinct source spans were joined into one submitted quote.
- `MODEL_ALTERED`: a single source passage was shortened/altered; at least 95% of candidate content tokens are retained in order within that one passage. This is a diagnostic label only, never a strict grounding pass.
- `MODEL_FABRICATED`: no qualifying source span, stitched source components, or 95% single-span token coverage.

## PDF coverage audit

The revised extractor was run against the 34-page source PDF using the same block-order, photo-caption, header/footer and OCR rules now committed in `tools/pdf_text_extraction.py`.

| Measure | Result |
|---|---:|
| PDF pages | 34 |
| Raw text characters, including raw OCR on sparse pages | 54,579 |
| Cleaned text characters | 51,917 |
| Removed PDF text blocks | 103 |
| Running header/footer blocks | 97 |
| Photo caption blocks | 6 |
| OCR fallback pages | 1, 2, 3, 4, 5, 6, 8, 9, 15, 23, 31, 33, 34 |
| Standalone OCR `UNCLASSIFIED` lines removed | 16 |

The six photo captions are on PDF pages 10, 13, 20, 21, 28 and 32. OCR fallback also runs on sparse/graphic-only pages; the signed memo's evidence-bearing pages 5 and 6 are included. The other OCR pages contain blank-page markers, cover/section-title text or sparse graphic text. The chart title and World Bank source credit on PDF page 19 are preserved; the `$26 Trillion` and `$2 Trillion` labels are preserved. The “Trump Corollary to the Monroe Doctrine” callout on PDF page 25 is preserved.

The sidecar `source-extracted.removed-blocks.json` records every removed block with page, block index, bounding box, font size, exact text and removal reason. It also stores per-page raw block text, cleaned text, OCR raw text where used, hashes and character counts. The raw/cleaned difference is therefore auditable rather than inferred from aggregate counts.

## Gold-set acceptance test

All **17 of 17** evidence quotations in prospective gold v1.2 were found as exact contiguous normalized spans on their registered PDF pages. This includes:
- G1's original `readiness and delaying modernization` quotation.
- The two G2 memo/hemisphere quotations spanning the OCR-only signed memo pages.
- All four G3 passages.
- All four G4 passages.

This is the acceptance threshold. Any future extractor change that returns fewer than 17/17 must fail the regression suite.

## Re-audit of the 25 previously failed Run 27 quote fields

Using the revised extraction and normalization, **16 of 25** now match as exact contiguous spans. The remaining nine are not all fabrication.

| Status / cause | Count | Candidate fields |
|---|---:|---|
| `EXTRACTION_INTERLEAVE` | 10 | A2-b, A7-b, A11-b, A14-b, B4-b, B8-b, B10-b, B12-a, B14-a, B15-b |
| `NORMALIZATION_RECOVERED` (not a remaining failure) | 6 | A1-a, A9-b, A12-a, A13-a, B3-b, B16-a |
| `MODEL_STITCH` | 6 | A3-a, A4-a, A4-b, A6-a, A6-b, B3-a |
| `MODEL_ALTERED` | 1 | A8-a |
| `MODEL_FABRICATED` | 2 | B1-a, B1-b |
| **Total** | **25** | |

The six `NORMALIZATION_RECOVERED` fields were already present in the original source text but were missed by the earlier audit's narrower normalization. They are now exact matches under case/terminal-punctuation/Unicode-typography normalization. The ten `EXTRACTION_INTERLEAVE` fields become exact only after the photo-caption/header cleanup.

### A9 inspected first

- A9 `source_quote_a` matches the source after casefolding; the difference is capitalization.
- A9 `source_quote_b` is a contiguous source prefix on printed page 18. The submitted quote ends with `Homeland.`; the source continues `Homeland, thereby providing…`. Stripping terminal punctuation leaves the same exact contiguous span.
- A9 is therefore **not fabricated**. Its second quote is `NORMALIZATION_RECOVERED`, not a model alteration.

### Remaining failure causes

- A3, A4-a/b and A6-a/b contain ellipsis-joined source passages; B3-a combines the separate `5% of GDP` and allied-meeting-the-standard passages. These are `MODEL_STITCH`.
- A8-a shortens one source sentence: all candidate content tokens appear in order in the same source passage, while the source includes the omitted modifier `must—and`. Candidate-token coverage is 100%; it is a single-span alteration, not fabrication. It remains ungrounded under the strict matcher.
- B1-a and B1-b are not source quotations or 95%-covered single-span shortenings. They remain `MODEL_FABRICATED`.

The previous claim of eight fabricated fields is withdrawn. The revised count is **two**.

## G1 probe interpretation

The three-call G1 probe is a **ceiling test**: it hands the model the two selected passages directly. A positive establishes only that the model can recognize a G1-type tension when the pair is supplied; it does not establish that the production pipeline would retrieve or pair those passages.

The pre-registration decision rule is:
- 0/3 grounded positives: relabel G1 as arguable, not a detector failure or missed gold item.
- At least 1/3 grounded positives: evidence of model recognition under forced pairing only, not proof of a pipeline pairing failure.

No production architecture conclusion follows from a positive ceiling-test result.

## Historical isolation

Run #27's original strict Arm A tally remains frozen at 0/4 strict gold hits in each repeat, with G3 semantic theme appearing in all three repeats. The corrected extraction does not retroactively upgrade A7 or any other historical candidate. It is prospective for future runs and for the separately reported quote-cause audit only.

## GitHub regression result

The full offline regression suite passed on PR #14, run [47682452132](https://github.com/Discombulated/HorizonSeed/actions/runs/47682452132): **394 passed in 41.65 seconds**. This includes the hard 17/17 gold evidence test, sidecar completeness, the A7 page-boundary quote, the G1 readiness quote, Iran evidence, the Monroe Doctrine callout, and all GDP chart labels/source text.
