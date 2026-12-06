# Run 27 independent review and adjudication reconciliation

Date: 2026-12-06

## User second-opinion assessment (post-output; not blind)
The gold-set author reviewed the pasted 15 Arm A candidates after seeing the outputs. Treat this as an informed but post-hoc human assessment, not independent ground truth.

- G1: 0/3 Arm A; no Arm B title-level hit. A6 reuses Joint Force rebuilding language for a different tension.
- G2: 0/3 strict. A13 is partial/disputed. Arm B burden-sharing/unilateral-action titles are adjacent but require quote-level review.
- G3: A7 is a strict hit under the two-gold-quote rule; A2/A11/A14 are semantic-only overlaps and miss strict scoring.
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
1. A7 strict G3 hit: confirm both distinct gold quotes are present in the canonical source extraction, especially the passage around the printed page 13–14 boundary.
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
