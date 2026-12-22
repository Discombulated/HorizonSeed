# Fairfax table reasoning development run

The [source PDF](https://www.fairfaxcounty.gov/budget/sites/budget/files/assets/documents/fy2023/adopted/pm/52_pm.pdf)
was processed from a clean checkout of `2eb5523f67a04f9efee2c5d2c078001018bcc8c2`.
This is development evidence. It has no independent adjudication.

The exact output and its record are available in
`validation/artifacts/fairfax-table-reasoning-output.json` and
`validation/artifacts/fairfax-table-reasoning-run.json`.
The output SHA-256 is `eea59cde7c61b51396d14d62e63ac339ffce999f4116d25963c9e7bf40d0169a`.
The record binds that output to the source, protocol, runtime, parameters and
loaded project modules. The run used CPython 3.11.16 and Poppler 26.09.0.

The parser extracted 233 observations and matched word geometry for 209.
It produced eight variance observations and nine kernel comparisons including
one equal pair. All nine received adversarial review and remained undecidable
without independent source review. Four selected visual reference checks matched.
Five other variance candidates remain unreviewed. No discrepancy or precision
claim follows from these counts.

To inspect the results, open the output JSON and follow `comparison_id` from
`intelligence_findings` to `table_adversarial` and the kernel finding. Cell,
header and row references identify the corresponding source spans and PDF word
bounds. `verify_output` checks the exact output bytes against the run record.

Gate 1 remains open. The fresh blind sample has not been selected, reviewed or
run. The repository freeze record fixes the protocol content for future use.
