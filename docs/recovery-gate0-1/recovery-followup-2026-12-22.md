# Recovery follow-up

**Gate 1 remains open.** Independent adjudication, full original-document
identity, reliable reading order and numeric semantics remain unverified.
The OCR holdout remains at 46.32% CER and 66.67% WER. No downstream proof
reliability or production readiness is claimed.

## Branch and commits

Work began at [069a4f4](https://github.com/Discombulated/HorizonSeed/commit/069a4f4f2839c019f9e7d9d9a82b98ee22d0c289)
on the recovery branch. The following commits are linear additions.

| Commit | Files and outcome |
| --- | --- |
| [00a5999](https://github.com/Discombulated/HorizonSeed/commit/00a5999d09486d0ece3135f5092b50b960574f2d) | `horizonseed_engine/evidence_bridge.py`, `tests/test_numeric_context_binding.py` add abbreviated months and the actual C0134 regression. |
| [c3a2f57](https://github.com/Discombulated/HorizonSeed/commit/c3a2f572f2845b073197ee9f7a8de8932b5ae4ed) | `tools/diagnose_c0134.py`, `c0134-post-fix-v1.json` record the fresh source recheck and all numeric records. |
| [d7af3a1](https://github.com/Discombulated/HorizonSeed/commit/d7af3a1e3749c580c7d99750d7454e6b871ba3de) | `tools/verify_document_identity.py`, `tests/test_document_identity.py`, `tools/report_holdout_identity.py`, `holdout-identity-review-v1.json` check mappings and record source leads. |
| [6169d4a](https://github.com/Discombulated/HorizonSeed/commit/6169d4a5ecea39310aae6007c9ffbcce37c50fe0) | `tools/verify_fidelity_run.py`, `tests/test_fidelity_run.py` check case order, totals, hashes and malformed records. |
| [ca5758a](https://github.com/Discombulated/HorizonSeed/commit/ca5758aabb907bc30acf6ce5c300f65190c6902a) | `horizonseed_engine/report.py` displays rejected pairs. Four engine test files use explicit synthetic scope in `tests_engine/fixtures/explicit_strategy.txt` and `explicit_review.txt`. |
| [8eb073e](https://github.com/Discombulated/HorizonSeed/commit/8eb073e1dee0dcbae57dd90e74e0d7712de25e61) | `ENGINE_README.md`, `docs/PRODUCTION.md`, `docs/PRODUCTION_READINESS.md`, `docs/RELEASE_CHECKLIST.md` align the cap with the recorded 198/200 ledger. |
| [1766c61](https://github.com/Discombulated/HorizonSeed/commit/1766c61fe43e90c9be26580e0f0993a257354b79) | `pyproject.toml` includes reasoning subpackages in installed distributions. |
| [a313a1c](https://github.com/Discombulated/HorizonSeed/commit/a313a1ca76fb054decab9baa83a633c5fcd48266) | `tools/verify_document_identity.py`, `tests/test_document_identity.py` add a real PDF mapping test and support Windows subprocess handles. |
| [dddc237](https://github.com/Discombulated/HorizonSeed/commit/dddc2377334c46535d9f945c909578dda5e5dcc8) | `tools/prepare_independent_review.py`, `independent-review-packet-v1.json`, `review-packet-guide-v1.md` prepare the pending review. |

The final follow-up adds replay comparison, its second run record, tests and
CI path triggers. The final commit and its Actions run are linked in the
delivery message.

## Source and identity

The actual repository PDF SHA-256 is
`ef923286a1619be687e3f42320ba9830232a78c57c967826eaa5b381c5031cc2`.
The extracted text SHA-256 is
`033ada27f688d13f106c7cec7ac7348b0d37f584a4ccd0c1e53aa550de9c3ba1`.
Page 13, source offsets [20906,20908), contains the day in the caption
September 11, 2025. The previous demand role is now date. The page image
confirms that the caption and body were interleaved in the extraction.
The source has no resource quantity in C0134. A separate synthetic test
checks that a genuine quantity remains a demand beside a date.

The 18 numeric records and provisional interpretations are in
`c0134-post-fix-v1.json` and `review-packet-guide-v1.md`. The diagnostic
records local revision c25a934, whose tree equals published commit
00a5999. Its results are development evidence. The remaining roles require
independent review.

`holdout-identity-review-v1.json` records the eight frozen cases. Three
filename matches have dataset-provided single-page PDF slices at revision
d8d5c0c. Their Git blob identities and SHA-256 values were checked. The five
opaque names had no filename match in the inspected listings. No full
original-document identity or original page mapping was established for
any case. No identical image hashes overlap the exposed sample. This does
not establish document-level separation.

The source listings were obtained from the
[pinned dataset tree](https://huggingface.co/datasets/opendatalab/OmniDocBench/tree/d8d5c0c0325c268dafd55f60ce6284cd63779262).
Reproduce with the pinned annotation, saved `tree-ori_pdfs.json` and
`tree-pdfs.json` listings and the matching downloaded slices, then run
`python tools/report_holdout_identity.py <annotation> <evidence-dir> <new-report>`.
The listing API is
`https://huggingface.co/api/datasets/opendatalab/OmniDocBench/tree/d8d5c0c0325c268dafd55f60ce6284cd63779262/<folder>?limit=1000`.
Document equivalence across different bytes still requires review.

## Replay and review

The two replays matched all eight extracted-text hashes, input and reference
hashes, result bytes and recorded tool versions. See
`replay-verification-v1.json`, `holdout-replay-run.json` and
`holdout-second-replay-run.json`. The second record's local revision
9e435dc has the same tree as published dddc237. The saved source and result
hashes verify, but the first historical OCR output was not retained as text.
These are reproductions in the same tool environment, not fresh holdouts.

```text
python tools/verify_fidelity_run.py docs/recovery-gate0-1/holdout-replay-run.json docs/recovery-gate0-1/holdout-replay-selection.json docs/recovery-gate0-1/holdout-replay-results.json --prior docs/recovery-gate0-1/heldout-results.json --sample <sample-dir> --check-revision
python tools/compare_fidelity_replays.py docs/recovery-gate0-1/holdout-replay-run.json docs/recovery-gate0-1/holdout-second-replay-run.json <new-report>
```

The review packet includes pinned image URLs and hashes, annotation
coordinates, proposed order and table cell positions, plus a pending decision
and disagreement template. An authorized independent reviewer must inspect
the source images, establish qualifier scope and cross-page continuity,
review numeric interpretations and record decisions. No reviewer has
approved the packet.

## Validation

The [previous run](https://github.com/Discombulated/HorizonSeed/actions/runs/51047495513)
reported 13 engine failures and 1,067 passes per Python version. The
[follow-up run](https://github.com/Discombulated/HorizonSeed/actions/runs/51055977688)
reported 5 failures and 1,076 passes per version. Its provenance step
passed 35 tests on both Python 3.11 and 3.12. The Docker and Compose job
passed. Overall engine CI remains failed. Five deployment/configuration
assertions remain unresolved and require separate authorized review.
The packaging and HTTP steps in the Python jobs were not reached.

Locally, 45 selected tests passed on each of Python 3.11.16 and 3.12.14.
The compile check, isolated package installation, console commands and
HTTP health/version smoke passed on 3.12 after the packaging correction.
Docker was unavailable locally. The GitHub Docker job supplies the
container and Compose results.

The original demo quotes did not establish a common actor, resource and
period. The stricter checks rejected them. The new synthetic fixtures add
those explicit facts without altering the original demo or weakening the
test assertions. Rejected pairs now appear in the HTML report with reasons.
The fixture does not establish real-document contradiction accuracy.

No paid or external model calls were made. Frozen selections, historical
diagnoses and prior results were preserved. Only the recovery branch was
updated. Main was neither modified nor merged.
