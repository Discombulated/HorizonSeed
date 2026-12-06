# NDS gold-set changelog

## v1.1 — 2026-12-06

- **Item:** G1, evidence quote 4
- **Location:** printed page 2, PDF page 10
- **Previous quote:** `readiness and delaying modernization`
- **Replacement quote:** `eroding our military’s readiness`
- **Reason:** The PDF page uses a text column wrapped around a photograph. The extracted text interleaves the photograph caption, “the warrior ethos at the heart of the U.S. military,” between “eroding our military’s readiness and” and “delaying modernization.” The original gold phrase is visually contiguous in the PDF but is not a contiguous span in the extracted text. Whitespace normalization cannot repair this without deleting intervening source content.
- **Scope:** This is a source-layout compatibility correction only. The G1 claim, class, remaining four evidence quotes, two-distinct-quote match threshold, and all other gold items and negative controls are unchanged.
- **Independence note:** The replacement was selected from the source extraction and PDF layout, without consulting any Run 27 candidate, title, quote, or adjudication result.

The v1.1 scorer must continue to require exact normalized contiguous source spans. No fuzzy, paraphrase, or cross-caption matching is introduced.


## v1.2 — 2026-12-06

- **Item:** G1, evidence quote 4
- **Location:** printed page 2, PDF page 10
- **Restored quote:** `readiness and delaying modernization`
- **Reason:** The new PyMuPDF block-aware extractor preserves the body paragraph and removes the image-adjacent caption as a separate block. The original evidence phrase is now a contiguous normalized span in the cleaned text. The v1.1 shortening was an accommodation to the old extraction stream and is no longer needed.
- **Scope:** No matcher relaxation. Exact contiguous matching remains mandatory. The source phrase, G1 claim, class, and two-distinct-quote threshold are restored to the original evidence definition.
- **Historical isolation:** Run #27's frozen adjudication continues to use the separately frozen `nds_gold_set_run27_v1.1.json` against its original source-extracted artifact. The v1.2 gold set is prospective for runs using the corrected extractor.
- **Independence note:** The restored quote was verified against the PDF and the cleaned block extraction, not selected from model candidate outputs.


## Extraction coverage correction — 2026-12-06

The initial image-overlap caption heuristic was too broad: it also classified the GDP chart title and its World Bank source credit as caption text. The extractor now removes a small-font text block only when it overlaps a shallow caption strip immediately below a substantial photo (including photos stored as adjacent image tiles). Chart titles, chart labels, figure source credits and callout boxes are preserved.

The regression suite checks the printed-page-11 GDP chart labels (`$26 Trillion`, `$2 Trillion`), chart title and source credit, and the printed-page-17 Trump Corollary to the Monroe Doctrine callout. All 17 gold evidence quotes must match exactly after case/typography/whitespace normalization and terminal-punctuation stripping. No fuzzy matcher is used.
