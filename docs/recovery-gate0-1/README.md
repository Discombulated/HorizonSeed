# Recovery baseline and source provenance

The initial run is recorded below. The subsequent working Poppler run and
external annotation comparison are in [Poppler validation](poppler-validation.md).

## Baseline

The observed recovery branch was `recovery/authoritative-engine-v236` at
`d9d8f7e0cfb4bb8b570afda9fe15df16a6cd1399`. The local clone was checked against
GitHub before creating `recovery/source-provenance-gate1`. The default branch
was `main` at `6450d5205290950228a73b71d4fb31c7553daa8f` in the branch snapshot.
No remote branch was changed. No model calls were made.

`baseline-tree.json` lists the 340 tracked files with Git object IDs and sizes.
`branch-snapshot.json` records the 57 branches returned by GitHub. The tree
can be reproduced with `python tools/inventory_git_tree.py <commit> <new-file>`.
The GitHub Actions query for the exact baseline SHA returned zero runs. No CI
success is asserted. The inventory covers all tracked files; the detailed
source review concentrated on ingestion, the bridge, discovery and formal
interfaces. It does not establish that every historical implementation is active.

## Architecture map

| Surface | Source and role |
| --- | --- |
| Demo | `horizonseed_engine/cli.py` routes `analyse` to `pipeline.py` and `analyse-integrated` to `integrated_pipeline.py`. These are distinct paths. |
| Ingestion | `ingestion.py` reads text or invokes Poppler. Its PDF adapter joins page text and separately tracks page starts. `tools/pdf_text_extraction.py` is a separate OCR-capable tool. |
| Selection and typing | `extraction.py` selects sentences, and `claims.py` types them. `evidence_bridge.py` has its own layout and claim extraction path. These heuristics remain unvalidated. |
| Bridge | `evidence_bridge.py` builds claims, graph records, hypotheses and proof objects. `fidelity_gate.py` and `proof_eligibility.py` can demote proof labels. |
| Discovery | `discovery.py` invokes the bridge and retrieves candidates using indexes. Candidate similarity alone does not establish a relationship. |
| Formal reasoning | `formal.py` constructs typed propositions and numeric verdicts. `reasoning/constraints.py` implements bounded exact rational linear feasibility. The result depends on the encoded premises. |
| Challenges | `adversarial_verification.py` records challenges and can downgrade hypotheses. Survival alone is not independent confirmation. |
| Research | The separate `research/formal-semantics-v1-on-v236` branch at `fca68a5d9a5ceeba385b86644e17c3bc3f7dc999` contains the proposed decision record and benchmark protocol. Its specification is not evidence of implementation. The structural specification branch was observed at `686b991f68ce804843744875ce3fe9324486cc61`. |
| Tests and workflows | `tests/` and `tests_engine/` contain multiple generations of tests. `.github/workflows/engine-ci.yml` describes the engine matrix and `offline-tests.yml` describes a separate selected suite. Workflow definitions are not run records. |

## Gate 1 change

The bridge previously reconstructed text and recorded page labels without
replayable character offsets. Its token-budget processing could also alter the
input before the recorded input hash was calculated. The discovery path
recomputed the fidelity gate and could omit additional bridge checks.

`source_provenance.py` now binds each claim to a unique span of the supplied
text using zero-based, half-open Unicode code-point offsets. Only whitespace
normalisation is permitted for matching. Rewritten and ambiguous quotes stay
unresolved. Page numbers remain unknown for unmarked text. The original
input hash and analysis hash are recorded separately. A changed analysis
input or incomplete binding blocks proven labels. The discovery path retains
the bridge gate and demoted proof identities are finalised again.

The PDF tool preserves its historical text output and also returns page-separated
text and a manifest with the PDF hash, page hashes, extraction method and
offsets. It marks sparse or missing pages incomplete. It checks that the PDF
did not change during extraction. The bridge checks a supplied manifest against
the text and document identity. PDF byte offsets and OCR confidence remain
unknown. A manifest hash alone cannot establish visual reading order.

The new offline command `tools/analyse_pdf_provenance.py` writes to a new
directory only. It uses Poppler and Tesseract where required and makes no
model calls. The earlier live runner remains unchanged.

## Validation and limitations

The selected regression command passed 103 tests on Python 3.14.6. Earlier
test runs and one corrected test expectation are recorded in the ledger.
The real PDF command could not start because `pdftotext` was unavailable on
the process path. An existing copy also failed to start with a Windows DLL
relocation error. The PDF extraction tests use simulated tool output.

The exposed development documents yielded the following binding diagnostics.
These counts measure unique text correspondence only.

| Input | Claims | Bound | Ambiguous | Unresolved |
| --- | ---: | ---: | ---: | ---: |
| `data/nds_canonical_text.txt` | 397 | 380 | 11 | 6 |
| `data/2026-national-defense-strategyHorizon.pdf`, PyMuPDF 1.28.2 sorted text | 362 | 355 | 2 | 5 |

Both runs reported incomplete extraction coverage. PyMuPDF was already an
optional dependency and was used only for the separate diagnostic. No
held-out result or independent adjudication is claimed. These documents were
already exposed and must not be used to tune the engine and then presented as
independent validation.

Gate 1 remains open. Visual reading order, table reconstruction, cross-page
sentences, OCR quality and source-to-proposition fidelity still need measured
evaluation. The new binding check cannot establish those properties. Gate 2 and
later work have not been started. The next step is to run the Poppler path in a
working environment and obtain independently adjudicated extraction examples.

## Reproduction

Run the selected tests from the repository root.

```text
python -m pytest tests_engine/test_evidence_bridge_p0_progress50.py tests_engine/test_evidence_bridge_progress48.py tests_engine/test_progress282_v236.py tests_engine/test_claim_typing.py tests_engine/test_formal_progress52.py tests/test_source_provenance.py tests/test_pdf_text_extraction.py -q
python tools/measure_source_bindings.py data/nds_canonical_text.txt --document-id nds-development-diagnostic
python tools/measure_source_bindings.py data/2026-national-defense-strategyHorizon.pdf --document-id nds-pdf-development-diagnostic --pdf-pymupdf
```

The last command requires the optional PyMuPDF package. The binding diagnostic
prints counts and hashes without copying source passages into its output.
