# Bounded numeric review

`horizonseed numeric-review manifest.json` runs locally on explicitly annotated
original UTF-8 text. It does not extract claims automatically or call a model.
It produces candidate discrepancies, rejected equalities, and indeterminate
comparisons. It never produces a proven finding. PDF and OCR text are outside
this command's supported input. The declared source kind and semantic annotations
still require independent review.

## Manifest format

Use version `numeric-review/1`. `sources` contains objects with `id`, `kind`
(`original_text`), `path` relative to the manifest, and the SHA-256 of the exact
file bytes. `claims` contains objects with `id`, decimal-string `value`, literal
`unit`, `subject`, `metric`, `definition`, `scope`, `period`, `qualifiers` (an
array of strings), and `qualifier_review` (`reviewed` only after checking the
source). Each claim has `evidence` with `source_id`, `start`, `end`, and `quote`.
Offsets are zero-based, half-open Unicode code points in the decoded file.
The quote must contain the value and unit together. Matching a quote does not
verify the interpretation of the quote.

`comparisons` contains `id`, `kind`, and ordered `claim_ids`.

| Kind | Order | Additional fields |
| --- | --- | --- |
| `tie_out` | first, second | None |
| `sum` | total, components | `partition_id`, `partition_members` and matching `partition_id` and `component` on each component |
| `share` | numerator, denominator, reported percent | Numerator `subset_of` matches denominator `population`, and reported `denominator_id` identifies the denominator |
| `pace` | target, achieved | ISO dates `start`, `as_of`, `deadline`, and matching `as_of` on the achieved claim |

All basis fields and qualifiers must agree. Units must agree literally, except
the reported share uses `%`. No unit conversion or rounding is inferred. Sum
partitions and a constant daily pace are supplied assumptions. The output binds
the manifest and source hashes and includes the annotations and comparison
specifications for review. Synthetic examples are constructed in
`tests_engine/test_numeric_review.py`.

## PDF quality and Gate 1

The bridge checks PDF source correspondence separately from interpretation
quality. OCR remains provisional. A native-text PDF needs a page-by-page review
of reading order, tables, qualifiers and cross-page sentences. A supplied review
record can establish coverage of those checks, but the application cannot verify
reviewer independence. Consequently even a complete declared review remains
ineligible for PDF proof promotion. `document_quality.py` defines the record
fields and reports unresolved checks. A trusted, independently reviewed register
and validation against original pages remain outstanding.

The legacy plain-text bridge retains its historical diagnostic behavior. Its
results do not establish PDF extraction quality or first-release reliability.
Gate 1 remains open. No held-out documents were used to develop these checks.
