# Repository cleanup report — 2026-12-19

## Scope and safety boundary

This cleanup is prepared on `cleanup/safe-repo-hygiene-2026-12-19`, based on default-branch commit
`6450d5205290950228a73b71d4fb31c7553daa8f`. It does not modify `main`
directly. It is intended for review through a pull request.

No model/API calls were made. No GitHub Actions workflow was dispatched.
No tests or CI workflows were run by this cleanup. No source-engine module,
test, evaluation dataset, source PDF, historical artifact, secret, branch,
tag, release, or existing pull request was deleted or modified.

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

7. Added this audit report.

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
  directly verified.

## Verification still required

Before merging:
- Confirm the three archived files are byte-identical to their former
  workflow definitions.
- Confirm their old paths are absent from the cleanup branch's workflow
  directory and no `workflow_dispatch` entry point remains for them.
- Review the complete pull-request diff.
- Run normal non-model CI on the PR branch, if it can be configured to
  avoid dispatching any model workflow.
- Reconcile the 198/200 total against the authoritative call ledger before
  any future call is considered.

This is a repository hygiene change, not a production-readiness certification.
