# Independent review needed

Gate 1 remains open. The source and numeric diagnostics have not received
independent adjudication. No reviewer has been assigned or contacted.

Review `binding-numeric-diagnosis.json` and `reference-review-candidates.json`.
Use the pinned source files and annotation revision to inspect each candidate.
For every case, record the source identity and page coordinates, expected
reading order or interpretation, reviewer role, decision and rationale.
For tables, include row and column associations. For qualifiers, identify the
claim and its scope. For cross-page sentences, verify the continuation against
both pages. Record disagreements and their resolution separately.

The prior holdout includes five opaque page names. Original source PDF hashes
and page mappings were unavailable. The original results remain page-level
diagnostics. Before a new document-disjoint evaluation, obtain original source
PDFs and verify their hashes and page mappings across every split. The
`tools/verify_document_identity.py` utility checks byte identity and split
overlap once those files and mappings are supplied. Equivalent PDFs with
different bytes still need reviewer assessment.

The numeric repair classifies explicit calendar dates separately from resource
demands. Review the actual C0134 date and the remaining numeric records before
accepting their interpretation. A passing test does not supply that review.
