# Run #27 v2.6 Stage-Isolated Red-Team Harness Specification

**Status:** design draft only. Not an execution authorization.  
**Active protocol:** v2.5 remains active.  
**Specification branch base:** `diagnostic/page-mapped-plant-builder-v22`  
**Reference implementation audit:** `work/run27-v26-enumeration-amendments-20261208`, commit `58431f346eba8d23f6d990a365ccd4e223bdaf82`.  
**No fixtures, review contexts, model calls, workflow dispatches, or v2.6 activation are authorized by this document.**

## 1. Objective and scope

Measure whether the production red-team candidate-generation stage detects the three registered planted contradiction families across the four registered distance bins, comparing the production-style chunked input with a matched whole-document input.

This is a stage-isolated retrieval/pairing experiment. It is not an end-to-end HorizonSeed evaluation and does not invoke Pass 1, candidate mining, semantic verification, judging, ranking, scenario generation, or other downstream pipeline stages.

The 34-document design is 30 planted placements (3 families × 10 viable cells × 3 selected placements as defined by the frozen selection preview), three compatible controls, and one untouched baseline. The selection preview contains 17 unique canonical source offsets; repeats are model repeats, not independent placement samples. Preserve that distinction in all reporting.

## 2. Frozen source and plant protocol

- Canonical legacy Poppler text: 63,020 characters.
- Canonical text SHA-256: `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb`.
- Source PDF SHA-256: `ef923286a1619be687e3f42320ba9830232a78c57c967826eaa5b381c5031cc2`.
- Plant and control wording, partner registry, occurrence-resolution rules, distance bins, post-insertion geometry, and exclusion rules remain governed by the active v2.5 protocol and the frozen selection/exclusion artifacts. Do not restate or silently modify them here.
- This experiment is specific to the legacy Poppler text. It must not be described as a test of the current production PDF extractor.

The six-call comparison artifact records the same canonical source hash and a 63,020-character document. It does not contain the Pass 1 context object.

## 3. Existing extraction implementation and context provenance

The existing extraction logic is in `tools/run_run27_six_call_comparison.py`, blob `898a48ae24b5b2d263587f00195a93a08263c3a1`, on reference commit `58431f346eba8d23f6d990a365ccd4e223bdaf82`.

The script:

1. Verifies the canonical text hash and the Run #27 trace hash before parsing.
2. Reads trace JSONL events in file order.
3. Selects events with `stage == "pass1_response"` and a dictionary-valued `data.parsed`.
4. Merges, in first-seen order with deduplication, the fields `actors`, `policy_instruments`, `dependencies`, `constraints`, `preconditions`, `mandates`, `numbers`, `timing`, and `geography`.
5. Applies the same field limits used by the existing exact Pass 2 template call: actors 30, instruments 20, dependencies 30, constraints 30, preconditions 30, mandates 30, numbers 25, timing 20, geography 15. If no policy instruments exist, the script supplies its explicit fallback object.
6. Loads `ADVERSARIAL_PROMPT_TEMPLATE_REDTEAM` from `app.py` and formats the complete template, including the fixed domain snippet.

The six-call artifact manifest reports four parsed Pass 1 responses and one unique red-team model. The source trace SHA-256 expected by the script is `1e32c8cd163d31dba5f8c4bcc0f94a8cf1cfec18883eb703fc779b809f5f95bf`.

### Context hash is an execution gate, not a guessed value

**Full-template context SHA-256: NOT YET AVAILABLE.**

The six-call artifact stores the complete prompt SHA-256 and prompt character count, but not the context object or its serialized fields. The exact Arm B prompt SHA-256 is `e2889acb9117fc825fb70af20188a2cf766a6c1ebbb4e961e3cc936a1e59de20` (75,183 characters). This is a hash of the *entire prompt including document text*, not the requested context-only hash. It must not be relabelled as a context hash.

Before any harness call, recover the original trace or obtain explicit authorization for a new Pass 1 context. Then use the existing extraction function, without hand-copying or manually reconstructing fields, and create a committed context artifact.

The context-only hash must cover every value consumed by the full template other than the document text:
- exact template SHA-256;
- actors and policy instruments after the existing order-preserving merge and truncation;
- dependencies, constraints, preconditions, and mandates after merge and truncation;
- the complete `elements` object (numbers, timing, geography) after the existing deduplication and truncation;
- the exact fixed domain snippet;
- the explicit no-instruments fallback, if applicable;
- source text SHA-256 and extraction script identity as provenance fields.

Serialize the context payload as UTF-8 canonical JSON (`sort_keys=True`, separators `,:`, `ensure_ascii=False`), then SHA-256 the exact bytes. Store both the JSON and its hash in the repository before any fixture or model execution. Record the template hash separately. The manifest must distinguish source trace hash, context payload hash, template hash, and full prompt hash.

The Run #27 trace artifact is currently not listed in GitHub Actions artifacts. Its run record still exists, but the artifact's disappearance cause cannot be proven from the listing alone. The live workflow's one-day retention setting is being corrected separately in PR #23. No reconstruction from the six-call prompt hash is permitted.

### Context source choices

- **Recovery path:** if the original trace is found, verify its SHA-256 against the exact expected hash above, then invoke the existing extraction logic. This preserves Run #27 context comparability.
- **New-context path:** if recovery fails, a new Pass 1 run on the unmodified canonical text may be considered only after explicit user authorization. Save all four Pass 1 responses, the extracted context JSON, its context hash, and the new source-run provenance. The protocol must explicitly state that this is a new context and is not directly comparable with the six-call Arm B evidence. It must not be labelled Run #27 context.

No third path is allowed. In particular, do not infer context from the six-call prompt hash, prompt length, candidate outputs, or memory.

## 4. Frozen model request

Primary experiment settings:

- Model: `nvidia/nemotron-3.5-super-vl-120b-a12b`.
- Temperature: `0.0`.
- Top-p: omitted; provider default, matching the six-call comparison.
- Seed: unset.
- Maximum output tokens: `16384`.
- JSON response format.
- Thinking disabled using the same NVIDIA chat-template setting as the six-call comparison.
- One request per chunk or whole-document input; no retries and no JSON repair in the primary arm.

Fail closed if the configured model identifier differs. Do not silently fall back to another model or endpoint.

The six-call artifact independently confirms the model identifier and request settings. All six calls completed with `finish_reason=stop`. For the three exact-template whole-document calls, the recorded prompt was 75,183 characters, 15,270 prompt tokens per call, and 16,395 / 16,535 / 16,668 total tokens. Elapsed times were 11.044 / 10.285 / 11.864 seconds. These observations support input eligibility for that exact prior request, but do not guarantee future provider availability or identical context limits.

## 5. Input modes and chunk geometry

### Chunked primary mode

- Use the production character-based chunking semantics.
- Pin `TARGET_CHUNKS=1`.
- Maximum chunk size: 16,000 characters.
- Overlap: 8%, giving a 14,720-character stride.
- Recompute and persist the exact chunk boundaries and lengths for every modified document.
- Do not inherit the application's ordinary `TARGET_CHUNKS=8` default.
- Run only the red-team candidate-generation prompt.

The current production Pass 2 path includes other agents and downstream processing and is not the harness call path. The harness must isolate the red-team request while preserving the exact template and frozen context.

### Whole-document comparison mode

Use the same full red-team template and frozen context with the complete 63,020-character document. The whole-document path is a dedicated harness path; do not claim the existing production `compute_pass2_chunk_size` path supports a 63k document.

The prior six-call comparison is empirical precedent for the same template on the complete source at temperature 0.0 and max output 16,384. Before any future call, perform a complete-prompt eligibility check using the actual frozen context. If the provider rejects or cannot accept the full prompt, mark the whole-document arm ineligible before dispatch. Never truncate, summarize, split, or silently fall back.

## 6. Repeats, order, and concurrency

- Three repeats per document per mode.
- Repeat index is a repeated inference on the same placement, not an independent sample of source locations.
- Use sequential execution with one worker.
- Generate and freeze a seeded randomized interleaving schedule across documents, modes, and repeats before the first call.
- Record the random seed, planned order, actual order, start/end timestamps, and any deviation. Do not reorder based on observed results.
- No automatic reruns. A later rerun requires separate authorization and a new run ID; preserve the original failure record.

## 7. Workload arithmetic and unresolved call-cap conflict

For 34 documents, five chunk inputs per document, one whole-document input per document, and three repeats:

`34 × (5 + 1) × 3 = 612` planned base requests.

This is a logical request count before transport failures. With the primary no-retry/no-repair policy, each logical request is attempted at most once. The estimate assumes five chunks for every document; actual post-insertion chunk counts must be computed and replace the estimate before execution.

**Blocking inconsistency:** the separately specified `MAX_TOTAL_CALLS_PER_RUN=350` cap is below the 612-request base design. The harness must not bypass or reset the cap. Before execution, the protocol owner must either explicitly raise the cap to at least the recomputed base request count (plus any separately approved allowance), or reduce the matrix/modes/repeats and issue a new pre-registration. This specification does not choose between those alternatives.

Do not claim a cost ceiling until actual request token usage, provider pricing, and the final chunk schedule are available. The prior six-call token counts are useful empirical observations, not a substitute for measuring all harness prompts.

## 8. Request logging and failure accounting

For every planned request, persist:

- run ID, document ID, plant/control identity, family, bin, placement ID, mode, repeat, and schedule index;
- source/document SHA-256, context hash, template hash, full prompt hash, prompt character count;
- exact model, endpoint identifier, temperature, top-p sent/omitted, seed sent/omitted, max output tokens, response-format setting;
- chunk ID and exact character start/end boundaries, or whole-document marker;
- start/end timestamps, latency, HTTP attempt number (always 1 in primary arm), status, HTTP/provider error class and message;
- finish reason, input/output/total token usage, raw response, parsed response, and parse status.

Failure categories are mutually distinguishable:
- **transport/provider failure:** no usable response; infrastructure failure, never a non-detection;
- **unparseable response:** response received but not parseable; neither a clean zero nor a detection;
- **valid response with detection**;
- **valid response without detection**.

Do not convert failures into non-detections. Do not repair JSON or retry in the primary arm. Keep partial run outputs and stop metadata if the hard call cap is reached.

## 9. Frozen strict detection rule

Use the v2.5 definition verbatim:

> A strict quote-grounded detection is a candidate whose quoted evidence contains the inserted plant sentence as a contiguous substring after whitespace normalization, and at least one registered partner passage for that plant, also as a contiguous substring after whitespace normalization.

Both spans may be separate quote fields of the same candidate. Paraphrases, partial spans, stitched passages, and evidence spread across different candidates do not count.

Scoring must be deterministic and script-based, with no model or human adjudication. Before execution, quote the scoring rule in the scoring script, verify it against the protocol text, freeze the script blob SHA-256, and record that hash in the run manifest. The script must report candidate-level evidence spans and distinguish valid non-detections from failed/unparseable calls.

## 10. Artifact and provenance requirements

Before model execution, commit:
- frozen context JSON and context SHA-256;
- template SHA-256;
- source and plant/selection/exclusion references;
- final per-document chunk maps;
- seeded randomized schedule;
- exact scoring script and its SHA-256;
- final call-count calculation and approved cap;
- whole-document eligibility result.

After execution, preserve:
- manifest and all request/response records;
- raw and parsed outputs;
- scoring output;
- failures and partial outputs;
- exact source, context, template, scoring-script, and modified-document hashes.

Artifacts uploaded to Actions must use a retention period long enough for audit (minimum 30 days for this experiment). The context JSON and hash must also be committed to the repository; an Actions artifact alone is not the canonical frozen copy. The live-run artifact retention correction is tracked separately in PR #23.

## 11. Execution gates

No model call may occur until all of the following are true:

1. The context source is recovered and hash-verified, or a new Pass 1 context is explicitly authorized.
2. The full-template context JSON and context-only hash are committed and independently verified.
3. The active v2.5 plant, selection, and exclusion rules are unchanged or any amendment is separately reviewed and versioned.
4. Every modified document has a verified post-insertion production chunk map.
5. The whole-document full-prompt eligibility check passes, or the whole-document arm is explicitly excluded before the schedule is frozen.
6. The 612-request arithmetic is reconciled with the 350-call cap.
7. The final seeded schedule, scorer hash, cost estimate, and artifact-retention settings are frozen.
8. The user explicitly authorizes fixture/context creation and model execution as separate steps.

This specification does not activate v2.6, create fixtures, create review contexts, dispatch workflows, or make model calls. v2.5 remains active until separately approved.
