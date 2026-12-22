# Blind intelligence evaluation protocol v1

This protocol is prepared for preregistration. Freeze its exact bytes and record
the hash and repository revision before selecting or examining the fresh sample.
Changes require a new version and fresh documents. Existing fidelity protocol v1
and its results remain unchanged.

## Selection and separation

Use at least two new, unrelated, permitted documents with layout-preserving text
and at least 30 adjudicable numeric comparisons in total. Exclude development
documents, their revisions, exposed benchmark pages and the protected holdouts.
Record the eligibility list, exclusions, selection method and source hashes
before running the engine. If the sample cannot meet these requirements, report
inconclusive. Never substitute a document after seeing its results.

## Blind interpretation

Give the reviewing model the original pages and source identity only. Do not
provide engine claims, candidates, calculations or prior outputs. Ask it to
transcribe page and table coordinates, reading order, values, units, periods,
definitions, qualifiers, footnotes and cross-page continuations. Request an
explicit uncertain label where the source is ambiguous. Preserve the model name,
version, prompt, raw response, source hashes and interpretation hash. Use only
an approved model and permitted source material.

The founder reviews the source and model interpretation, resolves disagreements
or marks them indeterminate, and records rationale and timestamps. Lock the
adjudicated reference and its hash before exposing engine outputs. Describe this
as model-assisted review with founder adjudication. It does not establish
independent human ground truth. Record any independent human review separately.

## Scoring

Match claims by document, page, table row and column or exact source span. A
numeric match also requires the same value, unit, period, definition, scope and
qualifiers. Compare candidates by their matched source claims and relationship
kind. An unmatched candidate is false; a missed genuine discrepancy is a false
negative. Record abstentions and unresolved labels separately. Do not convert
missing labels into correct negatives. Count duplicates once and report them.

For each document and pooled, report source-field exact match, numeric claim
precision and recall, candidate precision, recall and false-candidate rate,
abstention rate, coverage and review workload. Report numerators, denominators,
missing outputs and errors. Zero denominators are undefined. Evaluate OCR and
text-layer extraction separately. Report table and cross-page results separately.

## Decision thresholds

Require at least 95% exact source-field match and numeric precision and recall,
at least 90% adjudicable comparison coverage, at most 10% false candidates among
adjudicated candidates, and at least 90% candidate recall. All provenance and
qualifier checks must pass for any proof-eligible premise. Missing provenance,
unresolved review, inadequate sample size or a missing denominator prevents a
pass. Report results even when thresholds fail. No finding is promoted to proven
by these aggregate metrics.

## Run record and release

Pin the code revision, source and reference hashes, protocol hash, tool versions,
configuration and exact output hash. The integrated CLI can bind output bytes to
a run record using `--run-record` and `--protocol`. Preserve failed runs. Keep
reference access separate until the engine output is frozen. Any repair after
unblinding requires a new sample and protocol version. Gate 1 remains open until
the source register and review requirements are satisfied.
