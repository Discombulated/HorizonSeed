# Run 27 baseline-only pilot runner (draft)

**Status:** offline design/code draft only. The pilot itself is not authorized by this PR. No workflow dispatch or model call is implied.

## Fixed pilot scope
- Untouched baseline only.
- Three repeats of six distinct inputs: five chunk inputs and one whole-document input.
- Both modes: five chunked requests and one whole-document request per repeat.
- Seeded interleaving across all 18 request identities.
- Hard cap: 18 outbound attempts across the persisted ledger. No retries, JSON repair, endpoint switching, or substitution.
- The baseline is observed here and rerun in the main experiment.

## Pinned inputs and request settings
The runner checks out source commit 58431f346eba8d23f6d990a365ccd4e223bdaf82, verifies four source Git blob IDs and canonical text SHA-256 42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb, and verifies frozen Pass 1 context from commit 52f244357f984220f854b85bccef9565f7d0c753. The frozen context.json SHA-256 is 5adda5a0cc017c1c41bc397f51be4cf6d05cb4b3f0a080a50ea5067230ea9b53; the rendered whole-document prompt SHA-256 is 47030c5fe33f7399feeddbce3a550cf3e30425ee87f322b7fe9143a1dfee3ead.

The prompt template, domain detector, and parser are AST-extracted from the pinned source. The parser is called only after strict JSON parsing succeeds, so its repair/salvage branches are never reached. Malformed or nonconforming output is recorded as unparseable; there is no repair.

Request settings: model nvidia/nemotron-3.5-super-vl-120b-a12b, temperature 0.0, max output 16,384, JSON mode, extra body {"chat_template_kwargs":{"enable_thinking":false}}; top_p omitted and seed unset. Direct OpenAI-compatible client, max_retries=0. Chunk geometry: cap 16,000, overlap 1,280, stride 14,720; TARGET_CHUNKS=1 is recorded as a fixed runner setting. The five chunk prompt character counts are checked against worksheet values 24,288 / 24,288 / 24,288 / 24,288 / 12,428. Any mismatch is printed and fails closed; neither side is adjusted.

## Ledger and restart semantics
The schedule is sorted by SHA-256 of the seed string run27-v26-pilot-schedule-v1|20261211 plus newline plus canonical request identity JSON (UTF-8, sorted keys, compact separators). The schedule and prompt/input bundle are written before any request. The append-only JSONL ledger reserves an attempt with an fsynced attempt_started event before sending. Each attempt consumes one of 18 slots. A restart validates the existing schedule and ledger, preserves the accumulated count, marks an interrupted started request as consumed, and does not resend that identity. Any 19th attempt is a hard error.

Each completed record includes request identity, mode, repeat, chunk ID, prompt hash and character count, UTC start/end, latency, HTTP status, finish reason, prompt/completion token usage, configured model, exact returned response_model, response ID, raw content and SHA-256, category, parsed JSON, and quote-grounded spans.

## Offline analysis
tools/analyze_run27_pilot.py is keyless and report-only. It computes per-mode latency and completion-token distributions, finish-reason counts, transport/HTTP failure rates, distinct returned model strings, exact raw-output identity across the three repeats for each input, and whether sets of quote-grounded sentence pairs differ across repeats after whitespace normalization. It applies no decision.

## Decision boundary
The pilot may influence only (1) the decision on r, (2) the exact expected response_model string, and (3) timing and token estimates. It may not change prompts, rules, thresholds, model, or placements. Revisit r if any of the six inputs has a different set of quote-grounded alert spans across its three repeats; wording-only differences do not count. The pilot characterizes observed behavior and does not validate sustained provider capacity.

## Execution gate
The workflow is workflow_dispatch only and is not dispatched by this PR. It checks out the workflow commit, pinned source commit, and frozen context commit. A keyless validate-only and dry-run precede the execute step. NVIDIA_API_KEY is scoped only to the single execute step. A preflight requires retry_approved=true before any second pilot attempt and restores the prior artifact ledger before resumption. Artifacts upload with 30-day retention on success or failure.

The provider model page and terms snapshots are manual; see docs/experiments/run27-pilot-provider-terms-checklist-20261211.md. The workflow does not fetch them.

## Not authorized
This PR authorizes only offline runner design/code and tests. It does not authorize pilot execution, workflow dispatch, any model call, fixtures, review contexts, sampling freeze, C2/C3 offset generation, v2.6 activation, or changes to production files at the base commit.
