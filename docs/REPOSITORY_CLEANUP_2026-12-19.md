# Repository cleanup report — 2026-12-19

## Scope and safety boundary

This cleanup is prepared on `cleanup/safe-repo-hygiene-2026-12-19`, based on default-branch commit
`6450d5205290950228a73b71d4fb31c7553daa8f`. It does not modify `main`
directly. It is intended for review through a pull request.

No model/API calls were made and no model workflow was dispatched. Automatic
non-model CI ran after the draft PR was opened; its final results are recorded
below. No source-engine module, evaluation dataset, source PDF, historical
artifact, secret, branch, tag, release, or existing pull request was deleted
or modified. Two documentation-assertion tests were updated to match the
verified 198/200 call ledger; no engine-semantic test logic was changed.

## Changes prepared

1. Archived the three Stage 1 model-call workflow definitions outside
   `.github/workflows/`, preserving their exact file contents:
   - `docs/archive/workflows/hs3-stage1-pilot.yml.disabled`
   - `docs/archive/workflows/hs3-stage1-fixtures.yml.disabled`
   - `docs/archive/workflows/hs3-stage1-pilot-rev2.yml.disabled`

   Their active paths were removed on this cleanup branch. The first two
   contained stale 60- and 120-attempt baselines. Revision 2 also became
   stale after Run `50058492284`: it still starts from 180 prior attempts
   despite that run having executed 18 attempts. Re-dispatching any of
   these workflows could exceed the recorded 200-attempt ceiling.

2. Corrected the current call-budget statements in:
   - `ENGINE_README.md`
   - `docs/PRODUCTION.md`
   - `docs/PRODUCTION_READINESS.md`
   - `docs/RELEASE_CHECKLIST.md`

   The current recorded state is 198/200 attempts, with 2 remaining.
   Evidence: GitHub Actions Run
   https://github.com/Discombulated/HorizonSeed/actions/runs/50058492284
   completed 18 calls, and its execution log records cumulative 198/200.
   The scoring step reported G3 >5%, so revision 2 did not clear the gate.
   A green workflow conclusion means the workflow completed, not that the
   quality gate passed. No further model call is authorised by this report.

3. Archived the cancelled isolated Mistral benchmark workflow, preserving
   its exact contents at `docs/archive/workflows/mistral-isolated-benchmark.yml.disabled`.
   It was removed from the active workflow directory; no benchmark was run.

4. Updated `README.md` to distinguish the older curated derivative narrative
   from the later offline demo engine and Stage 1 records now present in the
   default branch.

5. Updated `docs/CHANGES.md` to clarify that its 56-file allowlist and the
   historical `provenance/manifest.json` describe the original derivative
   snapshot, not the current repository tree.

6. Updated `docs/PRODUCTION.md` to point to the archived Stage 1 workflow
   rather than the removed active workflow path.

7. Updated two documentation-contract assertions in
   `tests_engine/test_hardening.py` and
   `tests_engine/test_model_client_security.py` from the stale 180/200
   expectation to the verified 198/200 state.

8. Added this audit report.

## Items deliberately not changed

- `main` remains unchanged until the pull request is reviewed and merged.
- No branch was deleted or rewritten. Experimental branches may contain
  irreplaceable provenance.
- No PR was closed or merged. Existing PRs need individual review.
- No CI artifact was deleted. Retain experiment outputs until their
  provenance and archival requirements are resolved.
- No source PDF, canonical text, labels, or evaluation data was removed.
  Their public distribution/licensing status requires an explicit owner
  decision; this cleanup does not make a legal determination.
- No branch protection or ruleset was created. The audit found no
  repository rulesets and reported all inspected branches as unprotected.
  This requires a separate repository-settings operation.
- The old runner source constants remain in their tools directories.
  They are not removed because they are part of the historical record.
  They must not be reused without a newly approved budget and ledger.
- Other historical/manual workflows were not globally disabled. Their
  purposes and external-call effects need individual review; this change
  is limited to the three Stage 1 workflows whose stale budgets were
  directly verified and the cancelled Mistral workflow.

## Verification completed

- All four archived files were fetched from `main` and their archived copies
  were compared on the cleanup branch. All four Git blob SHAs match exactly.
- The four former workflow paths are absent from the cleanup branch's
  `.github/workflows/` directory.
- Automatic PR CI passed on the latest PR head:
  - Engine CI Run `50493056744`: Python 3.11 **206 passed**; Python 3.12
    **206 passed**; Docker build and smoke job **passed**.
  - Offline tests Run `50493056820`: **367 passed**.
- An earlier CI run failed two tests because they still asserted the stale
  `180/200` value. The two documentation assertions were updated, and the
  latest PR-head runs above passed. The earlier failure was not hidden.
- The PR is still a draft and has not been merged. `main` remains at its
  original base commit.

## Remaining before merge or future work

- Review the complete PR diff and confirm the archive/reconciliation choices.
- Reconcile the 198/200 total against the authoritative call ledger before
  any future model call is considered.
- Set branch protection/rulesets separately; they were not created here.
- Make an explicit owner/licensing decision about public source PDFs and
  evaluation material before redistribution.
- Review remaining manual Run 27 workflows individually; this PR does not
  globally disable them.

This is a repository hygiene change, not a production-readiness certification.
