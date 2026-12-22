# Fidelity recovery progress

The evaluation protocol and disjoint holdout selection were committed before
repairs. Gate 1 remains open. No downstream proof reliability is claimed.

## Binding diagnosis

`binding-numeric-diagnosis.json` records all eight original binding failures
and all 18 numeric records. Six failed quotes have possible line-end hyphen
joins. Two short fragments occur twice on their page. The new binder retains
exact source spans for unique possible hyphen joins as `reconstructed`.
These remain ineligible for proof because a line-end hyphen can be lexical.
Repeated fragments remain ambiguous.

The numeric gate's 0/18 was a count of records satisfying its demand/capacity
and unit criteria. The records included addresses, contents references,
section ordinals, percentages, dates and chart values. Each is classified
provisionally in the diagnosis. One date component was assigned a demand role.
The numeric change preserves line-of-effort ordinals as identifiers and marks
unitless slash expressions unresolved. Other errors remain open.

The same real PDF was processed after each change. After both changes the
counts were 389 bound, 6 reconstructed and 2 ambiguous out of 397. Numeric
roles were 9 observations, 4 identifiers, 2 unresolved, 2 targets and 1 demand.
The fidelity gate still failed. Selected regression tests passed 59/59.

## Separate extraction measurements

`text-layer-reader-agreement.json` compares Poppler to PyMuPDF sorted text on
30 text-layer pages, excluding the four OCR pages. The relative character
distance was 312/50,242 (0.62%). PyMuPDF is a second reader, not adjudicated
ground truth. Agreement does not establish correct reading order.

`omnidocbench-error-inventory.json` categorizes the eight exposed OCR pages by
edit operation and annotated block type. Exact block-order inversions are
indicators only. Unmatched blocks may reflect OCR errors, formatting or
annotation differences. These pages were not used to tune the repairs.

## Reference review

`reference-review-candidates.json` points to external annotated candidates for
tables, reading order, qualifiers and possible cross-page continuations.
They exclude the exposed and reserved holdout documents. Independent review
decisions and disagreement records remain pending. Cross-page continuity is
unverified. No reviewers or adjudications have been invented.

## Remaining work

Obtain independent review of the reference candidates and resolve disagreements.
Review reconstructed hyphens, fragment boundaries and the remaining numeric
role errors using development data. Text-layer accuracy still needs an
independent reference. The frozen holdout may assess OCR only, and its results
must be retained even if poor. Reserve a fresh holdout before further tuning.

## Frozen holdout result

The protocol was committed at `87af8e7`, the disjoint page selection at
`7987144`, and the repair at `3ccaca8` before the holdout was run. The eight
reserved image-derived PDFs all used OCR. Character error was 10,675/23,047
(46.32%) and word error was 2,438/3,657 (66.67%). The selection excluded
known document names in the exposed sample. Five pages have opaque UUID
names, so document-level separation for those pages is unverified. The selection and results
are in `heldout-selection.json` and `heldout-results.json`.

No extraction changes followed this result. The comparison uses external
text-bearing annotations and inherits the limitations of the earlier OCR
evaluation. It does not validate the text layer or policy interpretation.
The repairs changed provenance and numeric classification, so these OCR
scores do not measure an improvement from those repairs.

The expanded selected regression suite passed 107/107. Gate 1 remains open.
Independent adjudication and trustworthy numeric interpretation remain missing.
The protocol's document-disjoint requirement is therefore unconfirmed.
Further tuning requires a new holdout and a new recorded protocol.

## Follow-up

The explicit calendar date in C0134 is now classified as a date instead of
demand. Regression tests cover dates near demand cues and a separate resource
quantity in the same sentence. This is a narrow classification repair and does
not establish correctness of the remaining numeric roles.

The source provenance, numeric binding, PDF extraction and document identity
tests now run in engine CI. The document identity checker requires original
file hashes and detects identical bytes across splits. It cannot establish
identity for the earlier opaque pages or verify page mappings on its own.
Independent review remains pending. See `independent-review-request.md`.

The replay record binds the frozen page selection, results and extracted text
hashes to the code revision and tool versions. A replay cannot attest to the
bytes produced by the earlier run. Gate 1 remains open.

The replay at `76920f1` reproduced all eight case metrics and totals from the
prior report. Its CER was 46.32% and WER was 66.67%. The replay selection,
results and run record are saved as `holdout-replay-*.json`. The run record
includes each extracted text hash, input and reference hashes, tool versions,
and the code revision. `tools/verify_fidelity_run.py` checks the recorded
file hashes and case alignment. It cannot authenticate the original extraction
or establish independent review. The replay is not a new holdout.

The first GitHub engine-ci run on this follow-up failed in the existing engine
suite, before reaching the provenance step. Both Python jobs failed and the
Docker job passed. Three demo failures also reproduce on the earlier branch
revision. The provenance step has been moved before the engine suite so its
result remains visible. Overall CI remains unresolved until the engine suite
passes. Gate 1 remains open.
