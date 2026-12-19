# Changes made for this derivative

The 56-file source allowlist contains the engine, deterministic gates, proposal
package, evaluation code and selected tests. Engine source, prompts, configured
model identifiers, signal lexicon and numerical thresholds are byte-preserved.
No live run, semantic repair, gold change or private repository mutation is part
of this preparation.

Portability edits resolve the public repository root from the script location
and replace fixed external input paths with documented environment settings.
The evaluator and finding-level scorer algorithms are unchanged. A miner test's
import path is made relative to its location.

The public suite omits three archive-dependent modules (`test_v421_offline`,
`test_v43_phase0`, `test_evaluation_release`) and two individual private-input
cases (the miner anchor replay and canonical R1 document signal replay). This
does not remove those tests from the private source. Two source-inspired V4.2.1
fixture texts are replaced with explicit invented equivalents. Its 13-test count
is retained; the suite is a public derivative, not the byte-frozen archive suite.
The associated count-check wording reflects that distinction.
The opt-in trace fixture uses a temporary state root, so running the public suite
does not leave its synthetic trace inside the candidate.

Separate maintenance changes only two assertions in `tests/test_v3_semantics.py`
from `5% tolerance` to `4% tolerance`. The saved pre-Phase-3A/B and current
`deterministic_finding_gate` functions have identical ASTs and both produce the
same 4% rejection for these cases. The threshold remains 0.04. The pre-maintenance
public selection reproduced exactly those two failures, with 300 other passes.

New files provide dependency metadata, safe offline test entry points, two
synthetic scorer integration checks, invented examples, documentation and
provenance. New documentation is an independently written summary; private audit
internals, source texts, traces, runtime state and history are not transferred.

Recruiter-facing documentation maintenance adds a short technical review guide
and clarifies the AI-assisted engineering story. The failed R1 results,
claim-pair-only V4.2.1 scope, offline-only Phase 3A/B repair and unresolved six
false negatives remain explicit. Original manifest origins are retained, with
revision notes and updated public hashes. No engine, tests, model settings,
thresholds or aggregate results change in this documentation maintenance.

## Scope note — 2026-12-19

This file documents the initial 56-file curated derivative and subsequent
maintenance to that derivative. It is not an inventory of the current default
branch. The current tree has since gained additional engine, pilot, source and
evaluation files. In particular, the original source-exclusion statement must
not be used to infer that the current branch contains no source documents or
raw evaluation material; inspect the live tree and `LICENSE_DECISION.md` before
redistribution. The historical `provenance/manifest.json` remains a record of
its original snapshot, not a manifest of the current tree.

The 2026-10-02 R2 history correction records subsequent canonical offline recall
work and the permission-denied R2 attempt. It qualifies that attempt as not
semantically evaluable, without changing the established R1 or archived replay
metrics. The later canonical recall and runtime-validity implementation is not
copied into this derivative by this documentation correction. Evidence remains
private; aggregate facts and evidence hashes are updated with preserved origins.
The same update records later private assertion-only tolerance maintenance
(401 deterministic tests passed, production thresholds unchanged) and a successful
two-request synthetic preflight after credential replacement. It does not report
a fresh semantic evaluation or distribute the later private implementation.
