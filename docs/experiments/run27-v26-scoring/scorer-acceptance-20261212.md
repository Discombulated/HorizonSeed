# Scorer acceptance record — 2026-12-12

Vineet accepted the scorer as the frozen scoring code for the v2.6 main run at head `9ff6ae635d7fa3bc0f4056a86f118431748b2236`. Date: 2026-12-12.

Pinned file hashes (SHA-256):

- `tools/run27_v26_scorer.py`: `e5368f6ed8f7becddcda295efed7383050122895aab6efb7ce1f88824d7539d6`
- `tests/test_run27_v26_scorer.py`: `3215fb58a73056acaf718910fcd63ad2b56aeee43533eeb709ad8ff241ab3702`
- `docs/experiments/run27-v26-scoring/README.md`: `f2fe5328044c1b8a0d797b0b5619cd9f6fe57319a37ae3da54da54e69ac50fd3`
- `.github/workflows/run27-v26-scorer-selftest.yml`: `1d0b136205716dab31bb2f0b956e2dc02c2a2928ec08c73b2eafce4155fad3c6`

The independent reviewer, not the agent and not Vineet, reports that the compile check passed and all 13 unit tests passed.

The independent reviewer reports that the scorer was run end to end through its command-line entry on the real frozen request schedule (`1778a65c…`), fixtures manifest (`b3f3b613…`) and both registries (`aa248a6b…`, `ff81b9d8…`), using a synthetic ledger. It exited 0, produced 20 cells and gave byte-identical output on two runs.

The following were not verified:

- No run on real main-run ledger or response files, because none exists yet.
- The self-test workflow has not been executed on GitHub.
- No separate reference scorer was written.

This acceptance covers the scoring code and rules only. It does not authorize v2.6 activation, any dispatch, any model call, the main run, or any merge.

Pending gates are the activation record and its hash, the provider-terms snapshot, Vineet's schedule/context review, the consecutive-failure interpretation, and the model-identity mismatch.

No scoring rule or threshold may change after any main-run output exists. Any change requires a new, separately approved record made before the main run.
