# HorizonSeed planted contradiction distance experiment v2.6 (review draft)

**Status:** REVIEW DRAFT ONLY. Not active, not approved, and not a protocol freeze. No fixtures, contexts, feasibility certification, or model calls are authorized by this draft.

**Base protocol:** `docs/experiments/planted-contradiction-distance-v1.md` through v2.5 on `diagnostic/page-mapped-plant-builder-v22`.

## 1. Source identity and provenance

The canonical Run #27 source text remains the recovered `N0_unmodified.txt` with:

- SHA-256: `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb`
- UTF-8 character count: `63,020`
- Run #27 fixture manifest `source_sha256` and `source_chars` agree with those values.

The Run #27 manifest contains no source PDF SHA-256 field. Every report must therefore state:

- `manifest_pdf_provenance_status: NOT_RECORDED_IN_MANIFEST`
- This status is permanent for the recovered Run #27 manifest. No later check may relabel it as recorded or backfill a hash into the historical manifest.

### Repository-history check

The PDF path is `data/2026-national-defense-strategyHorizon.pdf`.

The Run #26 live workflow checked out branch `fix/kimi-redteam-and-verifier-incomplete` at commit `66617dfc03b8fa62b997ca488fa0124f79e00773`.

The Run #27 live workflow checked out branch `diagnostic/whole-doc-redteam-one-call` at commit `9370e3f33005af93ccb45b863e93a2e7dd31e310`.

The Git blob SHA for the PDF at both commits is `377176b8b7e4cff6441c6cea4116a8495e807d7c`. The current `main` PDF blob SHA is also `377176b8b7e4cff6441c6cea4116a8495e807d7c`.

Accordingly, record:

- `repo_history_pdf_status: PINNED_BY_REPO_HISTORY`
- `run26_commit`: `66617dfc03b8fa62b997ca488fa0124f79e00773`
- `run27_commit`: `9370e3f33005af93ccb45b863e93a2e7dd31e310`
- `run26_pdf_blob_sha`, `run27_pdf_blob_sha`, and `current_pdf_blob_sha`: the identical blob SHA above.

This is repository-history evidence that both runs checked out the same tracked PDF blob that is present now. It is not a PDF hash recorded by the Run #27 manifest, and it does not alone prove that the recovered text was extracted from that PDF.

### Exact page alignment outcome

The alignment-only workflow must extract the checked-out PDF page by page and compare each page's cleaned text against the canonical 63,020-character Run #27 text using exact, ordered substring matching only.

- No fuzzy matching, normalization, OCR repair, offset adjustment, or canonical-text modification.
- Preserve exact page order, PDF page number, OCR/text-layer source label, canonical start/end offsets, page-text SHA-256, and every unmatched canonical span/page.
- Account for the exact page separator only if it is verified byte-for-byte in the canonical text; record separator offsets separately from page-content coverage. Do not silently count separators as page text.
- OCR pages remain explicitly labelled. Any OCR-page mismatch is an exception, not a successful page match.
- Report aligned page-content characters, total canonical characters (63,020), coverage, all unaligned offsets/spans, and per-page outcomes.

Allowed alignment status values:

- `SOURCE_IDENTITY_SUPPORTED_BY_ALIGNMENT`: exact ordered page-content coverage accounts for the canonical text, with no unexplained canonical content gaps; any permitted OCR exceptions are explicitly enumerated and separately reviewed. This is inferential support, not a recorded provenance fact.
- `NOT_SUPPORTED`: substantial or unexplained mismatch, missing pages, reordered content, or unexplained canonical gaps. Stop page-aware work.

A passing alignment must never change `manifest_pdf_provenance_status` from `NOT_RECORDED_IN_MANIFEST`. The report must say that the source relationship is inferred, not recorded.

The overall source-lineage assessment is supported only when the repository-history check is `PINNED_BY_REPO_HISTORY` and alignment is `SOURCE_IDENTITY_SUPPORTED_BY_ALIGNMENT`. If either fails, stop page-aware work. The recovered 63,020-character text may remain a fixed experimental text identified by its hash, but page-aware sidecar claims are unsupported. Character-offset-only experimentation would require a separate explicit user decision and a new protocol amendment.

## 2. Retained failed gate

Retain GitHub Actions run `47771771955` as an immutable audit event:

- PDF file identity check passed.
- Recovered Run #27 text SHA-256 and 63,020-character count passed.
- Manifest source hash and character count agreed.
- The workflow halted because the manifest did not record the PDF SHA-256.
- Extraction and alignment did not run.

This was the prior gate working as designed under the previous rule. Do not rewrite its result, rerun it as though it had passed, or remove its link: https://github.com/Discombulated/HorizonSeed/actions/runs/47771771955

## 3. Canonical text and sidecar invariants

The canonical Run #27 text remains immutable. The page-aware sidecar is an overlay only and must bind to canonical SHA-256 `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb` and character count `63,020`.

The overlay must not rewrite, normalize, repair, or regenerate the canonical text. All page offsets refer to the exact canonical string. Unaligned spans are reported, never patched.

## 4. Geometry and feasibility expectations withdrawn

This draft withdraws all previous plant-family eligibility expectations, including the approximate P1/P2/P3 far-bin expectation in v2.3 and any derivative expectation based on the earlier extraction geometry.

After source lineage and sidecar verification, recompute all 12 plant-family × distance-bin rows from the canonical 63,020-character text and the actual production chunker. Do not predeclare that Russia, South Korea, or Counterterrorism has an eligible far slot. Do not reuse old approximate offsets, fixture placements, or geometry results.

Publish the complete 12-row feasibility table and stop for user review. No fixture documents, contexts, or model calls before that review.

## 5. Workflow requirements

The alignment-only workflow must enforce, in order:

1. Check out the experiment branch and record the exact checked-out commit.
2. Verify the tracked PDF SHA-256 equals the supplied file hash `ef923286a1619be687e3f42320ba9830232a78c57c967826eaa5b381c5031cc2`.
3. Verify the Run #26 and Run #27 historical PDF Git blob SHAs and compare them with the current checked-out PDF blob SHA.
4. Download the original Run #27 fixture artifact and require canonical text SHA-256, manifest source SHA-256, and character count to match the frozen values above.
5. Record manifest PDF provenance as `NOT_RECORDED_IN_MANIFEST`; do not fail solely because that field is absent.
6. Run exact page alignment and publish the overlay and diagnostic extraction artifact.
7. Report the independent repository-history and alignment statuses separately, plus the inferred/not-recorded distinction.

Any mismatch in steps 2–4 is a hard stop before alignment. A `NOT_SUPPORTED` alignment is a hard stop before sidecar use or feasibility. The workflow performs no fixture creation, context generation, model calls, or protocol activation.

## 6. Review and approval boundary

This file is a review draft only. Do not replace or amend the active v2.5 protocol, do not treat this draft as approved, and do not run feasibility until the user reviews and approves v2.6 and the alignment result.