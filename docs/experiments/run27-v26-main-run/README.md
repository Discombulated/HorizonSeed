# Run 27 v2.6 main-run runner

## Status and scope

This directory documents the execution runner only. It does not activate v2.6, authorize a workflow dispatch, make a provider call, or implement scoring. The runner must not be treated as dispatch-ready until its offline tests and workflow have been independently reviewed.

The runner file is **tools/run27_v26_main_runner.py**. Its review-accepted fetched-file SHA-256 is:

e6d1a607ffc9d155e7e6bdb530bc17023eeba36346bf96054503b7ef41f7c808

The runner imports the existing **tools/run27_pilot_runner.py** at runtime and uses its source-loading, response-classification, field-access, usage, error-redaction, JSON-writing, and event-ledger helpers. The pilot file is not copied or modified.

## Frozen inputs and request envelope

The keyless Stage 2 generator and independent verifier are pinned by their Git blobs in the workflow. The workflow regenerates the schedule and prompts; prompt text is not committed.

- Schedule SHA-256: 1778a65c3fff92a216751afa747f47a52be775baf782e38591cdb458fb420f65
- Context-index SHA-256: 03ba3ce09300a530c5ff56ca7617a8248fafc0235d83f2ac29cad7568769aeed
- 972 scheduled requests: 810 chunked and 162 whole-document.
- 133 unique prompt files, each addressed by its SHA-256.
- Hard cap: 972 outbound attempts. A failed or interrupted attempt consumes its scheduled slot; no retry, repair, substitution, or replacement request is allowed.

The runner checks the schedule and context-index hashes, request counts and order, identities, prompt-file names and hashes, prompt references, and frozen request settings before execution. It checks fixture document hashes against the accepted manifest before sending the corresponding request.

Frozen request settings:

| Setting | Value |
|---|---|
| API base URL | https://integrate.api.nvidia.com/v1 |
| Configured model | nvidia/nemotron-3.5-super-vl-120b-a12b (from frozen schedule) |
| Expected returned response_model | private/nvidia/nemotron-3.5-super-120b-a12b |
| Temperature | 0.0 |
| Maximum output tokens | 16384 |
| Response format | JSON object |
| Thinking | chat_template_kwargs.enable_thinking=false |
| top_p | Omitted |
| Seed | Unset |
| Retries | Zero |
| Request pacing | At least 1.5 seconds between request starts (40 RPM application limit) |

Requests are sent serially in the frozen schedule order. Each request reserves one ledger slot before the call. The append-only ledger is flushed after each event. The record includes identity and schedule order, timestamps, latency, HTTP status/error class, finish reason, token usage, returned response model, raw response text, raw content, and the pilot-style runtime classification.

## Halt rules

The following table is quoted from the **Run-level halt thresholds and definitions** amendment in [PR #25](https://github.com/Discombulated/HorizonSeed/pull/25), dated 2026-12-11:

| Parameter | Frozen trigger and action |
|---|---|
| transport_failure_rate | Halt above **10%**. Evaluate from 20 scheduled requests. Until 50 have accumulated, use all requests so far; thereafter use the most recent 50. Transport failure means connection error, timeout, or HTTP error. Unparseable output is separate. At 20 requests, 3 failures halt (15%); 2 do not (10%). |
| finish_reason_length_rate | Halt above **5%** among completed responses, after at least 30 responses. |
| consecutive_failure_count | Halt at **5 consecutive failed scheduled requests**. |
| http_429_5xx_count | Halt at **10 cumulative HTTP 429 or 5xx responses**. |
| response_model_change | Halt on any change from the exact expected response_model string. Record the exact string returned in the pilot before the main run. No stratified continuation. |
| endpoint_terms_change | Halt on any change. Preserve before/after snapshots of provider model page and terms with URL, retrieval date, and content hash; also halt on a provider-announced change. |

A halt means pause, write the ledger, and report. No automatic retry, endpoint switch, or resume; resumption requires separate approval.

### Explicit interpretation for consecutive failures

Two cases are treated as failed scheduled requests for the **consecutive-failure** rule:

1. **Unparseable response:** it remains separate from transport failure for the transport-failure-rate denominator, but it is a failed request for the consecutive-failure counter.
2. **Interrupted slot:** if an attempt_started event has no matching attempt_finished event, the runner records an interrupted_before_completion failure. The reserved slot is consumed and that identity is never resent. It counts as a failed request for the consecutive-failure counter.

The runner's runtime categories (valid_detection, valid_non_detection, transport_failure, and unparseable) are **bookkeeping categories only; they are not the primary experimental outcome**. The primary outcome remains the preregistered strict quote-grounded detection measure, determined by the separate frozen scoring stage. This runner does not score the experiment and must not turn a failed or unparseable response into a non-detection.

The endpoint_terms_change rule cannot be established by response parsing. The workflow therefore requires a human attestation that the before-run provider model-page and terms snapshot has been recorded. A change observed during execution requires a halt; the workflow does not claim to monitor provider terms automatically.

## Resume and halt persistence

- Existing attempt records cause execution to refuse unless the explicit restore-and-resume approval input is supplied.
- Completed request identities are skipped; they are not sent again.
- A started identity without a finished record is converted to an interrupted failure and its slot remains consumed.
- If halt-report.json exists, the runner refuses to continue. A halted run stays halted; it cannot be resumed through the ordinary resume path.
- The workflow must restore a prior attempt artifact explicitly before a resume can be considered. A run ID alone is not approval.

## Workflow gates and secret boundary

The workflow is **.github/workflows/run27-v26-main-run.yml** and is workflow_dispatch only. It requires:

- confirm_schedule_sha256 to equal the frozen schedule hash above;
- activation_record_sha256 to match the committed **docs/experiments/run27-v26-activation-record.md**;
- terms_snapshot_before_recorded to be the literal **yes**;
- explicit restore-and-resume approval and a prior run artifact identifier if a prior attempt is being restored.

The activation record is a hard prerequisite. This README and workflow do not create it or activate v2.6.

The workflow's only provider-execution step is the single execute step. Both RUN27_MAIN_EXECUTE_ALLOWED=1 and NVIDIA_API_KEY are scoped only to that step's env. The key is masked and is not passed to preflight, schedule generation, verification, mock dry-run, or packaging. No provider call occurs in any keyless step.

The workflow first verifies pins and gates, regenerates Stage 2 schedule/context inputs keylessly, verifies them independently, and performs a network-free synthetic mock dry-run. Only after those steps can the one execute step run. Packaging is keyless and uploads the ledger, raw responses, manifest, halt report (if any), and frozen generated inputs for audit.

## Offline tests

The test module is **tests/test_run27_v26_main_runner.py**. It uses an SDK-shaped mock at client.chat.completions.with_raw_response.create; it does not contact NVIDIA.

Run from the repository root:

    python -m unittest discover -s tests -p 'test_run27_v26_main_runner.py' -v

The suite includes py_compile checks for the runner, unchanged pilot runner, and test module. It covers the PR #25 halt boundaries, the rolling-50 transport window, the 972-attempt cap, resume approval, halted-stays-halted behavior, SDK-shaped run() execution, and key redaction.

These are test definitions, not a claim that tests have been run. No workflow has been dispatched from this code-only work.
