# Run 27 v2.6 — Activation Record

Status: SIGNED — ACTIVE, AMENDED AND RE-SIGNED (see §13 and §14)
Record date: 2026-12-12
Repository: Discombulated/HorizonSeed
Required record path: docs/experiments/run27-v26-activation-record.md

This record is signed in §13. Signing activates v2.6 as defined here. It does not by itself authorize any workflow dispatch, create a branch, or authorize a merge; dispatch requires Vineet's separate authorization. Statements in §§5, 11 and 12 describe the state when this record was drafted. The activation branch was created and this record committed on 2026-12-14 (commit bb3d93d30369cc31132b448a92501614efc185e9).

---

## 1. Purpose and scope

This record consolidates the frozen protocol, sampling, fixture, Stage 2, runner, and scorer references for the proposed Run 27 v2.6 main experiment.

It records:

* the exact source references and content pins used to define the experiment;
* the selected runner and scorer implementations;
* the frozen request schedule and Stage 2 artifacts;
* the scoring and validity rules;
* operational halt conditions;
* known limitations and unresolved prerequisites;
* the intended Git ref for a future dispatch.

It does not certify that the main experiment has run. The Stage 2 generation report records GENERATED_NOT_EXECUTED. No real main-run response ledger or response set is available for scoring.

## 2. Protocol and provenance references

All Git commit references below identify the source branch head from which the referenced file was taken. Git blob IDs are Git object identifiers; SHA-256 values are independent content hashes.

### 2.1 Protocol and insertion decision

Source branch: spec/run27-v26-stage-isolated-harness-clean-20261210
Source head: 26a13be785de913bd690efc0fcb7667b3fe0eb30
Source: PR #25 branch head. The PR pull ref points to a different commit (ff5479a5…); the branch head listed here is the source reference for this record.


| File | Git blob ID | SHA-256 |
|---|---|---|
| docs/experiments/planted-contradiction-distance-v1.md | a34c187ff1728c26774b0425204a41917c50d23b | cfa2e562db138ffd489128ea92fb3755516fc7683ce6de5c0decb4bbbf25ea69 |
| docs/experiments/run27-v26-stage-isolated-harness-spec-v1.md | 5b161668d7662342b65bf6bcf7265db00cb79971 | e5d95fffe81fd90e5fd0352e3438e71c3abd450e372a642f94ced98584c870bb |
| docs/experiments/run27-v26-plant-insertion-form-decision-20261211.md | 64f64d5027caa43facd8243cfe490c4c4e6d5f10 | 530c77e9806de863a62f8dc044ca2528fc411da320fb56f224f39cecf86a857a |


The insertion decision specifies one ASCII space between the registered source sentence and the inserted plant sentence. The plant sentence is not wrapped. The registered sentence-end offset is used.

### 2.2 Sampling registry acceptance

Source branch: audit/run27-v26-sampling-freeze-proposal-20261211
Source head: d25e8d0c4ed50a2fe4de2fd52cb069d1cec3d8de

File: docs/experiments/run27-v26-sampling-registry-acceptance-20261211.md

* Git blob ID: aa3c1f3a78331b2574c9e0471f4fe0276608da10
* SHA-256: 8947f1d0ae92bb2e9fa538e127ed8cd97f2a44457ea555ba66bd50dc1cb5e62f

The acceptance record is reported byte-identical to the earlier accepted version at head 5020572f373c9624e7459f6b25fc07807f4e7d0f; the branch histories differ by a bot commit. The source head for this record remains the explicitly identified d25e8d0c… branch head.

### 2.3 Fixture acceptance

Source branch: artifacts/run27-v26-fixtures
Source head: 9000e51c4e899e1690a64712ee79616bcd9a781d

File: docs/experiments/run27-v26-fixtures/fixture-acceptance-20261212.md

* Git blob ID: 0fe83844aca35faddcd20290a1314f224f06c637
* SHA-256: bd06a28b4c801ba230a1549b09eed1bc04ae502d76bbce7179cb0ec03b6e73df

The long-line statistic cited in this record is sourced from this fixture acceptance record, not from the plant-insertion decision record.

### 2.4 Stage 2 schedule and context generation

Source branch: artifacts/run27-v26-stage2-schedule-contexts
Source head: 22d3606e4dea3547ac5adf93905ade32af6ff34a


| File | Git blob ID | SHA-256 |
|---|---|---|
| docs/experiments/run27-v26-stage2/generate_stage2.py | a86e7c78bc561fe5cae8dc23311ebfbb6af79059 | 513bd016ced02adbb18fd6eb3cc1e17e78ea67356b48bcc6edd0123a80063bbd |
| docs/experiments/run27-v26-stage2/verify_stage2.py | 51cc5de5db10c9867e767035dd20ca2bcf726fac | 84e89b6b07923816da19d04709752854136f2cd44029e5515c348c0dcb24f1cd |
| .github/workflows/run27-v26-stage2-offline.yml | a132f940329c981991e8f0c3505012119c263b61 | 88e8ad76d6d003c72b2e04479b088df1545507a7fa7da49e4270de66375717c8 |


Stage 2 artifact provenance

* Workflow run: 48868000935
* Artifact ID: 16564569230
* Artifact name: run27-v26-stage2-48868000935
* Archive SHA-256: 642224937692970d76df43d638a0a02e8222816d9464fb1fad1b9a01ea30648c

The following hashes were computed from the extracted files in that existing Actions artifact and independently recomputed by the independent reviewer from byte-identical copies; all three matched:


| Artifact file | SHA-256 |
|---|---|
| request-schedule.json | 1778a65c3fff92a216751afa747f47a52be775baf782e38591cdb458fb420f65 |
| context-index.json | 03ba3ce09300a530c5ff56ca7617a8248fafc0235d83f2ac29cad7568769aeed |
| generation-report.json | 3474d9949cd73e2644ddae41bddba8d85418908b34e2811af4d2f370b147314f |


The canonical source text is:

* Path: docs/experiments/fixtures/run27-canonical-legacy-poppler.txt
* SHA-256: 42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb

Remaining provenance qualification: nobody has independently verified the artifact archive SHA-256, workflow run ID, or artifact ID. Those three values remain agent-observed provenance, not independently user-verified values. The schedule, context-index, and generation-report hashes were independently recomputed and matched by the independent reviewer.

The generation report status is GENERATED_NOT_EXECUTED. It records 972 scheduled requests: 810 chunked and 162 whole-document. Generation of the schedule and contexts is not execution of the model requests.

## 3. Frozen inputs

The following frozen inputs are used by the experiment.


| Input | Repository path | SHA-256 |
|---|---|---|
| Plant registry | docs/experiments/run27-v2-plant-registry-v1.json | aa248a6b1f57128d089317d1f309a3673337c91490bd1c4d71e84cdf5db9b066 |
| Sampling registry | docs/experiments/run27-v26-sampling-registry-v1.json | ff81b9d8cb953ba91cfb43b963c1706ff1e0d127242858c2b51a05ce9c7043e6 |
| Caption exclusion register | docs/experiments/run27-caption-exclusion-list-v1.json | d6f0726c23dd84c367b11854f3a57d9e1411a7a0256d9699031bd3b2d302f58f |
| Fixture manifest | docs/experiments/run27-v26-fixtures/manifest.json | b3f3b613cc506a5c417cae7eba29b48dc62516fc2443752e5df661036580adf7 |


The fixture manifest Git blob ID is:

b55ea99f8e82d110e549f66cf56ebb38ead46d79

These are the frozen input hashes. They are not hashes of the eventual main-run ledger or model responses.

## 4. Runner and scorer implementation pins

### 4.1 Main-run runner

Source branch: artifacts/run27-v26-main-run-runner
Source head: 3730f3a499b3f8a631671605589179b2a2c2c8cf


| Item | Value |
|---|---|
| Runner file | tools/run27_v26_main_runner.py |
| Git blob ID | e3220f27c27ac6daac2f98525b4c7ec786ba80cd |
| SHA-256 | e6d1a607ffc9d155e7e6bdb530bc17023eeba36346bf96054503b7ef41f7c808 |
| Workflow | .github/workflows/run27-v26-main-run.yml |
| Workflow Git blob ID | d23fb2fbccf80c37fdb305d339be1795cc48b9c8 |
| Workflow SHA-256 | 0a3c69b8968352724e4bf165f72cb0cfded7fc3c3adbdce3c67002eb5fcff873 |


### 4.2 Scorer implementation

Source branch: artifacts/run27-v26-scoring
Scorer code pin head: 9ff6ae635d7fa3bc0f4056a86f118431748b2236


| Item | Value |
|---|---|
| Scorer file | tools/run27_v26_scorer.py |
| Git blob ID | 8e537c3490c2af14b49a19d0fe9c15732438284d |
| SHA-256 | e5368f6ed8f7becddcda295efed7383050122895aab6efb7ce1f88824d7539d6 |
| Scorer tests | tests/test_run27_v26_scorer.py |
| Test file SHA-256 | 3215fb58a73056acaf718910fcd63ad2b56aeee43533eeb709ad8ff241ab3702 |
| Scoring README | docs/experiments/run27-v26-scoring/README.md |
| README SHA-256 | f2fe5328044c1b8a0d797b0b5619cd9f6fe57319a37ae3da54da54e69ac50fd3 |


### 4.3 Scorer acceptance record

Source branch: artifacts/run27-v26-scoring
Source head containing acceptance record: 0ba3ff5c40b7a736e3ad78f4a9955b6a069889be

File: docs/experiments/run27-v26-scoring/scorer-acceptance-20261212.md

* Git blob ID: f6dc465c370d9a904bbf9c2cffa6acac9ffd8507
* SHA-256: efe5b3bddfcfd27f9bfe784c1e30ab8d598a0a56a4db6e294bfd979e50db737a

The scorer acceptance record reports:

* compile check passed;
* 13 unit tests passed;
* CLI scorer run against the frozen request schedule, fixture manifest, and both registries using a synthetic ledger;
* exit status 0;
* 20 scoring cells;
* byte-identical output across two runs.

These are reviewer-reported results. They are not represented here as tests independently executed by this agent.

The scorer self-test workflow, .github/workflows/run27-v26-scorer-selftest.yml, exists on the scoring branch but has not been executed on GitHub.

No real main-run response ledger or response files exist yet. Therefore, the scorer has not been demonstrated against the real main-run output.

### 4.4 Branch relationship

The scoring branch head 0ba3ff5c40b7a736e3ad78f4a9955b6a069889be is 24 commits ahead of the runner branch head 3730f3a499b3f8a631671605589179b2a2c2c8cf, and 0 commits behind.

The scoring branch therefore contains the runner branch state plus the scorer implementation and scorer acceptance record.

This branch relationship is a repository fact. It does not by itself authorize dispatch from either branch.

## 5. Intended dispatch reference and eligibility

Intended dispatch ref: artifacts/run27-v26-activation

Intended base: scoring branch head 0ba3ff5c40b7a736e3ad78f4a9955b6a069889be.

The intended activation branch has not been created. The branch name above records the selected target ref only.

Dispatch eligibility: unresolved

The GitHub Actions workflow-dispatch path is not yet established.

The main-run workflow path was observed to return 404 when checked on the repository’s default branch. GitHub’s workflow_dispatch requirements mean that the workflow must be present on the default branch for the workflow to be dispatchable in the expected way.

The fact that the Stage 2 workflow ran from a feature branch does not establish that the main-run workflow can be dispatched from a feature branch.

Before any main-run dispatch:

1. Check whether Run27 v2.6 main run appears in the repository Actions workflow list.
2. If it appears, inspect the available Run workflow branch selector and establish whether the intended ref can be selected.
3. If it does not appear, the scorer self-test workflow may be tested separately as a low-cost workflow-dispatch check. It has no model calls and does not require secrets. It has not yet been run on GitHub.
4. If the main-run workflow must be registered on the default branch, that is a separate change to main and requires explicit approval before it is made.

No dispatch path is claimed to work. No workflow has been dispatched as part of preparing this record.

The workflow file from the selected dispatch ref is intended to govern execution once dispatch eligibility is independently established. This record does not imply that a workflow file on a feature branch alone satisfies GitHub’s dispatch requirements.

## 6. Frozen experiment design and request budget

The total request cap is 972:


| Request mode | Requests |
|---|---|
| Chunked | 810 |
| Whole-document | 162 |
| Total | 972 |


Operational design:

* hard cap: 972 scheduled requests;
* zero retries;
* zero repairs;
* serial request order;
* minimum interval between request starts: 1.5 seconds;
* maximum output tokens: 16,384;
* temperature: 0.

The request schedule is generated before execution. Scheduled request identities are not to be silently replaced or resent.

## 7. Scoring and validity rules — Option B

The following rules are frozen for scoring.

### 7.1 Repeat validity

* A chunked repeat is valid only when all five chunk calls are valid.
* A whole-document repeat is valid when its single call is valid.
* Chunked and whole-document mode validity are evaluated independently.

### 7.2 Cell analyzability

* A plant cell-mode is analyzable at 12 or more valid placement-repeats out of 15.
* Controls and baseline cells require at least 2 valid repeats out of 3.
* Non-detections are counted only among valid repeats.

### 7.3 Detection and aggregation

A detection requires both:

1. the plant sentence; and
2. its registered partner passage;

each contiguous within a single quote field of the same insight. The two may be in the same or different fields. No text is concatenated across fields to create contiguity.

For each placement, calculate the detection proportion across its valid repeats. Average placement proportions within the cell.

Repeats are dependent observations. Do not report p-values or statistical significance claims.

### 7.4 Control and baseline reporting

* Report C1 separately from C2 and C3.
* Score baseline P1, P2, and P3 separately.
* Any-family baseline count may be reported descriptively only.
* Do not report a pooled baseline detection rate.

## 8. Operational halt conditions

The following thresholds are frozen. A halt means pause, write the ledger, and report. There is no automatic retry, endpoint switch, or resume. Resumption requires separate approval.


| Parameter | Frozen trigger and action |
|---|---|
| transport_failure_rate | Halt above 10%. Evaluate from 20 scheduled requests. Until 50 have accumulated, use all requests so far; thereafter use the most recent 50. Transport failure means connection error, timeout, or HTTP error. Unparseable output is separate. At 20 requests, 3 failures halt (15%); 2 do not (10%). |
| finish_reason_length_rate | Halt above 5% among completed responses, after at least 30 responses. |
| consecutive_failure_count | Halt at 5 consecutive failed scheduled requests. |
| http_429_5xx_count | Halt at 10 cumulative HTTP 429 or 5xx responses. |
| response_model_change | Halt on any change from the exact expected response_model string. Record the exact string returned in the pilot before the main run. No stratified continuation. |
| endpoint_terms_change | Halt on any change. Preserve before/after snapshots of provider model page and terms with URL, retrieval date, and content hash; also halt on a provider-announced change. |


Additional failure-accounting rules:

* An unparseable response is separate from transport failure for the transport-failure-rate denominator.
* An unparseable response counts as a failed request for the consecutive-failure counter.
* An interrupted slot where attempt_started has no matching attempt_finished is recorded as interrupted_before_completion.
* An interrupted slot consumes its reserved slot; its request identity is never resent.
* An interrupted slot counts as a failed request for the consecutive-failure counter.

## 9. Provider model identity and terms

Configured model:

nvidia/nemotron-3.5-super-vl-120b-a12b

Observed returned model:

private/nvidia/nemotron-3.5-super-120b-a12b

These identifiers are not treated as equivalent. The exact returned response_model string is expected to be recorded during the pilot. Any change from that exact string triggers the model-change halt rule.

Provider model-page and terms snapshots must be supplied and attested by Vineet before the run. They are not embedded or independently attested by this record.

Before-run snapshot

* URL: ______________________________
* Retrieval date/time: ______________________________
* Content SHA-256: ______________________________
* Attested by: ______________________________

After-run snapshot

* URL: ______________________________
* Retrieval date/time: ______________________________
* Content SHA-256: ______________________________
* Attested by: ______________________________

## 10. Known limitations and interpretation constraints

### 10.1 Model identifier mismatch

The configured model identifier and returned model identifier differ:

* configured: nvidia/nemotron-3.5-super-vl-120b-a12b
* returned: private/nvidia/nemotron-3.5-super-120b-a12b

No equivalence claim is made. The returned identifier must be recorded exactly, and the model-change halt condition applies to any subsequent change.

### 10.2 Fixture line-length limitation

The fixture acceptance record reports that inserted plant sentences remain on their original source lines and are not wrapped.

Reported plant-sentence line-length medians:

* P1: 137 characters
* P2: 184 characters
* P3: 218 characters
* maximum: 228 characters

Typical body lines are approximately 92–100 characters. The canonical text contains 10 lines longer than 140 characters out of 1,178 lines.

Control sentence lengths:

* C1: 66 characters
* C2: 165 characters
* C3: 146 characters

C1 begins a separate paragraph.

The long-line statistic is credited to the fixture acceptance record. It is not attributed to the insertion decision record.

This limitation is not grounds to alter fixtures, placements, or the frozen protocol. Option B wrapping is not reopened.

Interpretation constraints:

1. Primary analysis is within-family distance effects only. Do not make cross-family detection comparisons.
2. Report line_length_containing_insertion descriptively for each placement. Do not use it as a post-hoc exclusion or adjustment.
3. Report C1 separately from C2 and C3 because insertion form and chunk exposure differ.

### 10.3 C3 stale-constant debt

tools/freeze_run27_v26_sampling.py contains stale CONTROLS["C3"] metadata:

* script constant: PDF page 20, printed page 12;
* frozen sampling registry and selected C3 candidate records: PDF page 12, printed page 4;
* page-break scope note: sentence begins on PDF page 11.

The stale constant is unused for C3 output.

Changing it would change the script hash and requires separate script-only approval. It must not be silently fixed as part of this activation record.

### 10.4 Scorer execution limitation

The scorer acceptance record reports synthetic-ledger validation. The real main-run ledger and responses do not yet exist.

The scorer self-test workflow has not been executed on GitHub. No claim is made that the scorer has processed actual main-run output.

### 10.5 Stage 2 extraction and artifact provenance limitation

The independent reviewer independently recomputed the request-schedule, context-index, and generation-report SHA-256 values from byte-identical copies; all three matched the values recorded in §2.4.

The artifact archive SHA-256, workflow run ID, and artifact ID have not been independently verified. Those are the only Stage 2 artifact provenance values retained here as agent-observed and not independently verified.

## 11. Execution prerequisites

Before any main-run dispatch, all of the following must be satisfied:

1. This record is committed to the intended activation branch only after the user has reviewed and approved the exact text.
2. The intended activation branch is created from scoring head 0ba3ff5c40b7a736e3ad78f4a9955b6a069889be.
3. The record’s committed file SHA-256 is computed after commit and supplied as the dispatch input where required. This record intentionally does not contain its own hash.
4. Dispatch eligibility is independently established. No assumption is made that the workflow can be dispatched from the selected ref.
5. The provider model-page and terms snapshots are supplied and attested.
6. The exact response_model returned in the pilot is recorded.
7. The frozen request schedule, context index, generation report, and all frozen input hashes are checked against the pins in this record.
8. The operator confirms that the hard cap, zero-retry rule, serial ordering, request-start interval, output-token limit, and temperature match the frozen settings.
9. The user separately authorizes the actual workflow dispatch.

No item in this list is represented as completed merely because this draft records it.

## 12. Change control

The following are separate actions and are not authorized by this draft:

* creating artifacts/run27-v26-activation;
* committing this record;
* changing any frozen input, fixture, placement, or protocol;
* fixing the C3 stale constant;
* registering or changing a workflow on main;
* dispatching the main-run workflow;
* making model calls or accessing provider credentials;
* merging any branch;
* activating v2.6.

Any such action requires the relevant explicit approval.

## 13. Activation statement

Current state: SIGNED — ACTIVE. Re-signed by Vineet on 15/12/2026 after Amendment 1 (see §14). The first signature, dated 14/12/2026 8:26pm (IST), applied to the pre-amendment record and is superseded by the date and time below.

v2.6 is ACTIVE from the moment Vineet writes the line below. Until then the record is a draft.

Activation line:

Run it

---

Date and time (with timezone):

15/12/2026 11:50am (IST)

---

## 14. Amendment 1 — 2026-12-15

Reason: a dispatch of the main-run workflow from commit 6d4cb5337db615d838a1bd5d57a66884d7023a2e failed in preflight (run 49474671652) because of incorrect hash inputs entered at dispatch. The Execute step was skipped and no model call was made. A second dispatch was then refused by the prior-attempt check, which counted the skipped Execute step as started. No model call was made in either run.

Change: in .github/workflows/run27-v26-main-run.yml, the filter on the line that sets execute_step_count was changed from
select(.started_at != null or (.conclusion == "success" or .conclusion == "failure" or .conclusion == "cancelled"))
to
select(.status == "in_progress" or .conclusion == "success" or .conclusion == "failure" or .conclusion == "cancelled")
No other line of the workflow changed. Amendment commit: 38da4c70e82c285f3d63018ab28c2592e7657afe (parent 6d4cb5337db615d838a1bd5d57a66884d7023a2e).

No experiment rule, threshold, input, fixture, schedule, runner, scorer or provider setting was changed. No results existed when this change was made. The change makes the prior-attempt lock-out count only steps that are in progress or concluded success, failure or cancelled.

Dispatch ref after re-signature: artifacts/run27-v26-activation-v2. The activation_record_sha256 dispatch input is the SHA-256 of this file as committed at the re-signed head. Dispatch still requires Vineet's separate authorization.
