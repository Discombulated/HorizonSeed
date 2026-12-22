# Independent review guide

Status remains pending. No independent reviewer has signed a decision.
The packet contains annotation pointers, image hashes and candidate orders.
The source images are available at the pinned URLs in each case. Original
document identities for these candidates have not been established.

For each case, inspect the image and the full annotation at the pinned
revision. Use the decision template in `independent-review-packet-v1.json`.
Record the reviewer identifier, date, evidence and rationale. Record a second
review and resolve disagreements explicitly. Annotated order is a proposed
reference. Table cell positions are HTML positions and may require visual
alignment for row or column spans.

- Tables: verify headers, row and column associations, units and merged cells.
- Reading order: record the block sequence and any caption or column boundaries.
- Qualifiers: identify the proposition and the scope of each condition.
- Cross-page candidates: verify both pages belong to one document and that
  the sentence continues. A filename sequence alone is insufficient.
- Numeric review: inspect every record in `c0134-post-fix-v1.json` against
  the source. Record resource, unit, role and any uncertainty.

## Provisional numeric observations

These are analyst notes for review, without independent approval.

| Claim and tokens | Interpretation to verify |
| --- | --- |
| C0003, 1000 | Address component, not a measured resource. |
| C0041, 8 and C0042, 9 | Contents-page locators. |
| C0048–C0051, 1–4 | Line-of-effort identifiers. |
| C0118, 3.5%, 1.5%, 5% | Reported spending standard and components; check target versus observation. |
| C0134, 9 and 11 | Caption title components; slash expression remains unresolved. |
| C0134, final 11 | Calendar day in the caption, with no resource unit. |
| C0212, $26 Trillion and $2 Trillion | Chart values. Verify category association and currency interpretation. |
| C0215, 5% and 3.5% | Reported spending commitments; verify the scope of each percentage. |
| C0225, 12 | Historical event name, not a resource quantity. |

The original extracted C0134 quote splices the caption and body. Visual
inspection of PDF page 13 confirms the date belongs to the caption. The
classification repair does not repair that reading order. No genuine
resource quantity occurs in C0134; a separate regression test exercises a
date and a genuine resource quantity in one sentence.

## Reproduction

Run from the repository root with new output paths. Supply the pinned
`OmniDocBench.json` whose SHA-256 is in the packet and the image files from
the URLs in the packet.

```text
python tools/prepare_independent_review.py <annotation.json> <new-packet.json> --images <image-directory>
python tools/analyse_pdf_provenance.py data/2026-national-defense-strategyHorizon.pdf --document-id nds-poppler --output-dir <new-run-directory>
python tools/diagnose_c0134.py <new-run-directory> data/2026-national-defense-strategyHorizon.pdf docs/recovery-gate0-1 <new-diagnostic.json>
```

The diagnostic records the checkout revision. The published source commit
`00a5999d09486d0ece3135f5092b50b960574f2d` has the same source tree as
the local revision recorded in the diagnostic. Outputs can vary with tool
versions. The original frozen results and historical diagnoses remain intact.
