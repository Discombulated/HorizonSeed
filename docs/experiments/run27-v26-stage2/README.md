Offline Stage 2 schedule/context builder. No generated output or hashes are claimed in this commit.

Generator imports tools/run27_pilot_runner.py unchanged and calls build_inputs for pinned source/context validation; fixture prompts use its loaded production template and chunk constants. Independent verifier does not import the generator and reconstructs all prompt hashes and seeded ordering.

Manual workflow_dispatch only. No secrets, model calls, or reference to run27-pilot.yml. Full-history checkout of the branch, source commit and Pass 1 context commit; tests, two deterministic builds, diff, independent verification, artifact upload.

972 requests = 54 documents × 3 repeats × 6 calls; 810 chunked, 162 whole-document. Seed hs-run27-v26-request-schedule-v1-20261212. Halt thresholds and mode-specific validity rules transcribed from PR #25 amendments.

Not run here: Python syntax checks, unit tests, full-checkout integration, baseline prompt cross-check, generation, deterministic diff, independent verification, and Actions workflow execution. Dispatch remains Vineet's action.
