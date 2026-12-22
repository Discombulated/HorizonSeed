# Extraction fidelity evaluation protocol v1

Frozen before the next extraction repair. Changes to this protocol require a
new version and a new held-out sample. Existing results remain preserved.

## Scope and separation

The repository PDF and its eight failed/ambiguous bindings and 18 numeric
records are development diagnostics. The eight OmniDocBench pages in
`omnidocbench-selection.json` are exposed diagnostics. Never tune against
them and call them held out. Keep the solver and discovery logic unchanged.

Evaluate text-layer extraction and OCR separately. Record PDF and extracted
text hashes, tool versions, page method, page boundaries, and failures.
Image-derived PDFs exercise OCR only. Original PDFs with a text layer are
needed for text-layer evaluation. Do not combine the two rates.

## Units and measurements

For each claim, record the exact source span, matching status, cause and
evidence. Ambiguity counts as failure until disambiguated from source context.
For every numeric record, record its source token, role, unit, value and
whether it is a quantity, date, label, address or other observation. Count
eligible demand/capacity records separately from non-eligible observations.
Report missing units and unparsed records explicitly. Never infer a unit.

For each external page compare NFC and whitespace-collapsed text to the
ordered, nonignored text annotations. Report character and word edit counts
and reference denominators. Categorize omissions, insertions, substitutions,
reading-order errors, table/figure material, and annotation limitations.
Categories may overlap. Preserve per-page results and extraction method.

## Reference review

For tables, reading order, qualifiers and cross-page sentences, retain source
identity, exact page coordinates, original text, expected reconstruction,
reviewer role and independent decisions. Record disagreements and resolution.
External annotations may supply candidates. Their existence alone does not
establish independent adjudication of these specific examples. Mark cases
pending until the review record is available. Do not invent reviewers.

## Repair and validation

Make one defect-class change at a time using development examples and
synthetic regression cases. Rerun the same diagnostics after each change.
Freeze the repair before evaluating the separate held-out sample. Exclude
all pages from documents used in the exposed sample. Do not tune on held-out
results. If further work is needed, reserve a new sample.

Gate 1 requires replayable source spans, no unresolved source or numeric
binding for proof-eligible premises, independently reviewed representative
examples, and documented performance for both extraction methods. Existing
gate thresholds remain unchanged. A passing arithmetic solver cannot establish
source fidelity. Keep Gate 1 open if evidence is insufficient.
