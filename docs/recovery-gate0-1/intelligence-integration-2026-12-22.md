# Integrated discovery recovery, 22 December 2026

The legacy `analyse` command remains a heuristic demo. Use
`analyse-integrated` for the experimental offline path. It ingests text and
PDFs, structures claims and selected layout tables, connects candidate
comparisons to the policy graph, runs the existing reasoning kernel and
adversarial checks, and emits evidence-linked finding records. It never assigns
PROVEN or SUPPORTED to these findings.

```text
horizonseed analyse-integrated report.pdf --json result.json --run-record run.json --protocol protocol.md
```

The record binds exact output bytes, source and extracted-text hashes, protocol
hash, and fingerprints of selected implementation components. It does not
certify the source interpretation or the completeness of the component list.
`verify_output` checks the record identity and output hash.

## Supported discovery and limitations

Table extraction recognizes explicit fiscal-year headers with actual, estimate,
target or forecast columns. Matching row, year and explicit unit are required.
Footnote-marked rows and unstated units abstain. Values, rows and headers retain
source spans. Wrapped labels are reconstructed from adjacent lines. This does
not establish that every footnote or merged table cell was correctly interpreted.
An actual-versus-plan variance is a candidate for review, with compatibility
indeterminate. It is not evidence of a contradiction by itself.

The existing prose resource parser checks explicit resource and year, scope and
recognized qualifiers before constructing set-level constraints. Additivity
and simultaneity remain assumptions. Kernel results apply to the recorded
constraints. Findings with unestablished common scope remain indeterminate.
Unpaired table observations stay in the table ledger to avoid
creating graph gaps for every cell.

## Development evaluation

The [Fairfax County FY 2023 library performance report](https://www.fairfaxcounty.gov/budget/sites/budget/files/assets/documents/fy2023/adopted/pm/52_pm.pdf)
was inspected visually and run through Poppler 26.09.0. The pinned source hash
and four selected references are in `validation/layout-development-fairfax-fy2023.json`.
The selected checks matched 4/4, including one equal actual/plan pair. The run
produced 233 table observations and eight variance candidates. Five candidates
fall outside the selected references and remain unreviewed. These checks were
selected during development and are not independent validation. No overall
precision or recall is established.

The corresponding output-bound record is
`validation/layout-development-fairfax-fy2023-run.json`. The full output and
source PDF are not bundled. Reproduce with the pinned PDF and

```text
python -m horizonseed_engine.layout_evaluation --pdf report.pdf --reference validation/layout-development-fairfax-fy2023.json
```

## Gate 1

Gate 1 remains open. The separate blind protocol is prepared for preregistration.
No reviewing model or founder adjudication has been performed for a fresh sample.
No protected holdouts were examined. Source identity, table fidelity, independent
review and a fresh evaluation remain outstanding. The full engine suite was
already failing in the preceding CI run. Security-sensitive deployment work
remains outside this repair.
