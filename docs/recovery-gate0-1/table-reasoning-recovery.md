# Table reasoning recovery

The integrated path creates typed table cells and comparison edges for
table-local, same-row, same-year values. The kernel recomputes eligible
differences and returns an unknown compatibility verdict. The adversarial
stage checks the typed evidence and arithmetic again and records missing
interpretation evidence. An actual versus estimate difference is a variance
observation, never a demonstrated discrepancy.

Each cell records table, row and column identity, role, period, unit, explicit
context and source spans for the value and headers. The parser recognizes
adjacent `Institution:`, `Definition:`, `Denominator:` and `Basis:` lines,
including role-specific forms such as `Actual denominator:`. Missing context
remains unknown. Changed bases, footnotes and unresolved qualifiers block
comparison. Text-based footnote associations are provisional.

For PDFs, the integrated CLI also obtains Poppler word boxes and maps them to
layout rows and column headers. A missing or ambiguous mapping blocks a PDF
comparison. Boxes use top-left PDF points and represent text bounds. The
parser does not recover true cell borders, merged cells or full visual reading
order. Complex tables still require review.

`intelligence-run/2` records the Git revision, tree and working state, Python
and platform versions, loaded project module hashes, loaded third-party
distribution versions, Poppler version, parameters, source hashes, protocol
hash and output artifact path and hash. The record describes the checkout
actually used. An unavailable Git checkout is reported as such.

Use `horizonseed analyse-integrated report.pdf --json result.json --run-record run.json --protocol protocol.md`.
`verify_output` checks the record and exact JSON bytes. The run record is a
content binding and does not certify source interpretation.

Gate 1 remains open. The blind protocol is frozen separately before any fresh
sample selection. Model-assisted review and founder adjudication remain pending.
