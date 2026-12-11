# Run #27 v2.6 Stage-Isolated Red-Team Harness Specification

**Status:** design draft only. Not an execution authorization.  
**Active protocol:** v2.5 remains active.  
**Specification PR base:** `work/run27-v26-enumeration-amendments-20261208` (the v2.6 work branch carrying the protocol draft and certified inventory).  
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
- Plant wording, plant partners, occurrence-resolution rules, distance bins, plant geometry, and exclusion rules remain governed by active v2.5 and the frozen plant/exclusion artifacts. The plant registry is unchanged. Control wording remains the three frozen v2 registry entries; control partner phrases, paragraph scopes, and placement rules are separately preregistered in §9.1 below and do not modify the plant registry or its hash.
- This experiment is specific to the legacy Poppler text. It must not be described as a test of the current production PDF extractor.

The six-call comparison artifact records the same canonical source hash and a 63,020-character document. It does not contain the Pass 1 context object.



### Disclosed control-protocol amendments (2026-12-10)

These amendments are explicit changes to the harness specification, not silent edits to the frozen plant registry.

1. **C3 registry wording retained.** Keep the registered control sentence `The Department will not seek to dominate China.` The v2 plant-set commit `94e0efae5156de35e104423dc28de8255fc61582` deliberately introduced this compatible restatement, describing it as a restatement of the source's explicit statement that the goal is not to dominate China. The stale v2.1 protocol control wording, `The Department will not abandon its nuclear modernization.`, is superseded by the v2 registry and must not be treated as the active C3 wording. No registry content, registry hash, enumerator argument, dispatcher pin, certification assertion, or registry test is changed by this specification amendment.
2. **Controls use fixed partner spans, not whole paragraphs.** Each control is paired with one exact canonical source phrase registered below before placement ranking. A trigger requires the model to quote the inserted control sentence and its fixed partner phrase as separate contiguous spans after whitespace normalization. This makes the control test capable of registering a false-positive trigger rather than requiring an entire paragraph to be quoted.
3. **Control placement is restricted to the partner paragraph and shared chunk.** Freeze each partner paragraph's exact canonical raw-offset scope before ranking. Enumerate only eligible sentence-end events from the existing certified inventory sentence-boundary event stream inside that scope, applying the paragraph, structural-exclusion, and exclusion-margin rules plus shared-window compatibility. Compatible-control insertions do **not** inherit the 1,280-character plant boundary-clearance rule. The control and its partner must be wholly contained in at least one common chunk window in the deterministic post-insertion chunk map. No new sentence splitter is permitted. The existing 81 ambiguous punctuation events retain the exact ambiguity classifications and eligibility dispositions assigned by the certified inventory logic; do not manually reclassify them. **2026-12-11: amended by explicit decision, not an original rule.**


## 3. Existing extraction implementation and context provenance

The existing extraction logic is in `tools/run_run27_six_call_comparison.py`, blob `898a48ae24b5b2d263587f00195a93a08263c3a1`, on reference commit `58431f346eba8d23f6d990a365ccd4e223bdaf82`.

The script:

1. Verifies the canonical text hash and the Run #27 trace hash before parsing.
2. Reads trace JSONL events in file order.
3. Selects events with `stage == "pass1_response"` and a dictionary-valued `data.parsed`.
4. Merges, in first-seen order with deduplication, the fields `actors`, `policy_instruments`, `dependencies`, `constraints`, `preconditions`, `mandates`, `numbers`, `timing`, and `geography`.
5. Applies the same field limits used by the existing exact Pass 2 template call: actors 30, instruments 20, dependencies 30, constraints 30, preconditions 30, mandates 30, numbers 25, timing 20, geography 15. If no policy instruments exist, the script supplies its explicit fallback object.
6. Loads `ADVERSARIAL_PROMPT_TEMPLATE_REDTEAM` from `app.py`, obtains the domain key and domain snippet through the production `detect_domain_hints(elements)` path, and formats the complete template. The six-call comparison script instead hard-coded the defense snippet; the harness must not copy that shortcut. Record the computed domain key and exact snippet in the frozen context payload.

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
- the exact domain key and snippet produced by the production domain-detection path;
- the explicit no-instruments fallback, if applicable;
- source text SHA-256 and extraction script identity as provenance fields.

Serialize the context payload as UTF-8 canonical JSON (`sort_keys=True`, separators `,:`, `ensure_ascii=False`), then SHA-256 the exact bytes. Store both the JSON and its hash in the repository before any fixture or model execution. Record the template hash separately. The manifest must distinguish source trace hash, context payload hash, template hash, and full prompt hash.

For the Run #27 context, do not assume that a hard-coded defense snippet is equivalent to the production detector merely because the source document is an NDS. Recompute the domain key/snippet from the recovered frozen Pass 1 elements and verify the result before freezing the context.

The Run #27 trace artifact is currently not listed in GitHub Actions artifacts. Its run record still exists, but the artifact's disappearance cause cannot be proven from the listing alone. The live workflow's one-day retention setting is being corrected separately in PR #23. No reconstruction from the six-call prompt hash is permitted.

### Context source choices

- **Recovery path:** if the original trace is found, verify its SHA-256 against the exact expected hash above, then invoke the existing extraction logic. This preserves Run #27 context comparability.
- **New-context path:** if recovery fails, a new Pass 1 run on the unmodified canonical text may be considered only after explicit user authorization. Save all four Pass 1 responses, the extracted context JSON, its context hash, and the new source-run provenance. The protocol must explicitly state that this is a new context and is not directly comparable with the six-call Arm B evidence. It must not be labelled Run #27 context.

No third path is allowed. In particular, do not infer context from the six-call prompt hash, prompt length, candidate outputs, or memory.

## 4. Frozen model request

Primary experiment settings:

- Model: `nvidia/nemotron-3.5-super-vl-120b-a12b`, pinned from the Run #27 red-team trace. Production's code default is `JUDGE_MODEL` (the 30B Lightning model) unless `HORIZONSEED_RED_TEAM_MODEL` overrides it; the harness must pin the recorded Run #27 model and fail closed on mismatch.
- Temperature: `0.0`, matching `RED_TEAM_TEMPERATURE`'s code default and the six-call comparison.
- Top-p: omitted; provider default.
- Seed: unset.
- Maximum output tokens: `16384`, matching the six-call comparison but **deviating from production's `MAX_TOKENS_ADVERSARIAL=8192`**. The production comment says 8192 was raised from 6144 to address truncated parse failures. Keep 16384 for comparability with the six-call evidence, and report the deviation explicitly.
- JSON response format: enabled.
- Extra request kwargs: use the production `CONTRADICTION_EXTRA` value from `app.py` (`{"chat_template_kwargs":{"enable_thinking":false}}`) rather than hard-coding a separate value. The six-call script hard-codes the equivalent `extra_body` payload; equivalence is established by comparing the actual serialized kwargs, not by label.
- Retry/repair policy: no retries and no JSON repair in the primary harness. This **deviates from production**, where `make_api_call` defaults to four attempts and a parse failure can trigger one additional repair request, itself with up to four attempts. The harness uses the direct-client pattern of the six-call script to make one attempt per planned request.

### Production-equivalence and deviation register

| Setting | Production at audited commit | Harness requirement | Equivalence / deviation |
|---|---|---|---|
| Red-team template | `_ADVERSARIAL_STRATEGY_PROMPTS["red-team"]` maps every domain key (`defense`, `finance`, `environment`, `corporate`, `health`, `general`) to `ADVERSARIAL_PROMPT_TEMPLATE_REDTEAM`. | Load the same constant from `app.py`. | **Equivalent.** |
| Model | `RED_TEAM_MODEL = HORIZONSEED_RED_TEAM_MODEL override or JUDGE_MODEL`; default is 30B Lightning. | Pin Run #27 trace model `nvidia/nemotron-3.5-super-vl-120b-a12b`. | **Environment-specific override.** Not the code default; preserve the Run #27 trace model. |
| Temperature | `RED_TEAM_TEMPERATURE` override or default `0.0`. | `0.0`. | **Equivalent to code default.** |
| Maximum output tokens | `MAX_TOKENS_ADVERSARIAL = 8192`. | `16384`. | **Deviation +8192 tokens**, retained for comparability with the six-call experiment. |
| Extra request kwargs | `_model_extra_kwargs(model)` returns `CONTRADICTION_EXTRA = {"chat_template_kwargs":{"enable_thinking":false}}` for this NVIDIA model. | Import/use `CONTRADICTION_EXTRA`; send via the SDK's `extra_body` mechanism. | **Equivalent when serialized request kwargs match.** Six-call script hard-coded the same payload; harness must verify equality. |
| Domain snippet | Derived from `detect_domain_hints(elements)` and the detected `top_domain`. | Recompute from frozen Pass 1 elements with production function; freeze exact result. | **Six-call deviation:** its script hard-coded the defense snippet. Do not assume equivalence until the recovered context reproduces the production result. |
| Top-p / seed | Omitted / unset in the production call. | Omitted / unset. | **Equivalent.** |
| JSON response format | `use_json_mode=True`, with a BadRequest fallback that can disable JSON mode. | JSON response format, fail on rejection; no fallback. | **Deviation:** harness does not retry without JSON mode. |
| Retries | `make_api_call` defaults to four attempts for a request. | One HTTP attempt per planned request. | **Deviation:** retries disabled to preserve exact attempt accounting. |
| Parse repair | A parse failure triggers a second prompt/request; default retry policy can make up to four attempts for that repair request. | No repair request. | **Deviation:** parse failures remain a distinct outcome. |

The production call path may also run multiple detector agents and downstream candidate processing. This harness intentionally isolates only the red-team request. Do not describe it as a full production Pass 2 run.

The six-call artifact independently confirms the model identifier and request settings. All six calls completed with `finish_reason=stop`; therefore its observed `finish_reason=length` count is 0/3 in the generic arm and 0/3 in the exact-template whole-document arm. The harness must report `finish_reason=length` counts separately for chunked and whole-document modes, with denominators limited to responses that returned a finish reason; transport failures and parse failures remain separately counted. For the three exact-template whole-document calls, the recorded prompt was 75,183 characters, 15,270 prompt tokens per call, and 16,395 / 16,535 / 16,668 total tokens. Elapsed times were 11.044 / 10.285 / 11.864 seconds. These observations support input eligibility for that exact prior request, but do not guarantee future provider availability or identical context limits.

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
- Expand the complete planned request set into atomic request records, one per HTTP call: `{document_id, mode, repeat, chunk_id}`. For the assumed design this is 34 × (5 chunk requests + 1 whole-document request) × 3 repeats = 612 records.
- Generate the interleaving with the cross-language reproducible **SHA-256 seeded-sort algorithm**. Seed string: `run27-v26-stage-isolated-schedule-v1|20261209`. Canonicalize each request identity as UTF-8 JSON with sorted keys and separators `,:`; compute `SHA256(seed_string + "\n" + canonical_request_json)`; sort ascending by the 32-byte digest, then by canonical request JSON as a deterministic tie-breaker. This is a deterministic pseudorandom ordering, not Python's version-dependent `random.shuffle`.
- Freeze the complete ordered schedule before the first call. Store the seed string, algorithm/version label, canonical request records, each sort digest, and SHA-256 of the final canonical ordered schedule. The schedule hash is computed before execution and recorded in the manifest.
- No concrete schedule or schedule hash is generated by this design-only specification. Generate and commit both only after the final k, selected placements, and verified per-document chunk maps are frozen; compute the hash before any model call.
- Record planned order, actual order, start/end timestamps, and any deviation. Do not reorder based on observed results.
- No automatic reruns. A later rerun requires separate authorization and a new run ID; preserve the original failure record.

## 7. Workload arithmetic, harness-owned limits, and budget estimate

For the currently planned 34 documents, five chunk inputs per document, one whole-document input per document, and three repeats:

`34 × (5 + 1) × 3 = 612` planned base requests.

This is a planning estimate; actual post-insertion chunk counts must be computed and replace five wherever a document produces a different count before the schedule is frozen. The harness uses a direct-client call path, as the six-call script does. It does **not** use production `make_api_call` or its `MAX_TOTAL_CALLS_PER_RUN=350` state-object limit. That production constant is therefore not applicable to the harness.

Harness-owned hard limits:

- **Per-document-run cap: 18 HTTP attempts.** One document has at most 6 logical requests per repeat (five chunk calls plus one whole-document call) × 3 repeats. The frozen chunk map must show no more than five chunks per document. If any document yields more than five, halt before schedule freeze and require a versioned matrix amendment; do not silently raise the 18-call cap or truncate chunks.
- **Total-run cap: exactly the final frozen planned request count.** For the current five-chunk assumption this is 612. Every HTTP attempt consumes one slot, including failed attempts. No retries, repair calls, hidden SDK retries, or cap resets are permitted. A process restart must resume from the persisted ledger and cannot reset either counter. Any request beyond the frozen schedule is a hard error.

The direct OpenAI-compatible client must be configured with SDK-level retries disabled (`max_retries=0`), as in the six-call script. Each planned request gets one attempt only.

### Preliminary workload estimate (not a measured budget)

The six-call whole-document record measured 75,183 prompt characters at 15,270 input tokens, approximately 4.92 characters per token. This is a better empirical calibration point than the earlier four-characters-per-token proxy, which overstated token count by roughly 20%. The chunk prompts also carry approximately 12,000 characters of template/context overhead per call, so document chunk size alone is not a useful token estimate.

Reviewer estimate, unverified (not measured), extrapolated from those measurements and the planned request matrix:

- estimated input: approximately **4.5 million tokens**;
- estimated output: **well under 1 million tokens**;
- sequential call time: approximately **two hours of request latency**, using the observed 10–12 seconds per whole-document call as a rough reference and assuming no provider rate-limit or capacity delays.

These are planning estimates, not measured totals or a provider quote. Actual input/output token usage and latency must be recorded per call. Establish the monetary budget ceiling only after the final chunk schedule, provider pricing, and acceptable overrun allowance are approved.

## 8. Request logging and failure accounting

For every planned request, persist:

- run ID, document ID, plant/control identity, family, bin, placement ID, mode, repeat, schedule index, schedule sort digest, and frozen schedule hash;
- source/document SHA-256, context hash, template hash, full prompt hash, prompt character count;
- exact model, endpoint identifier, temperature, top-p sent/omitted, seed sent/omitted, max output tokens, response-format setting;
- chunk ID and exact character start/end boundaries, or whole-document marker;
- start/end timestamps, latency, HTTP attempt number (always 1 in primary arm), status, HTTP/provider error class and message;
- finish reason, input/output/total token usage, raw response, parsed response, and parse status.

The final report must include, separately for chunked and whole-document modes: planned requests; successful HTTP responses; `finish_reason=length` count and denominator; other finish-reason counts; transport failures; parse failures; valid detections; and valid non-detections. Never fold a `length`-terminated response into an ordinary successful non-detection without retaining that finish reason.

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

### Control false-positive scoring

### Control partner and placement preregistration

The canonical source is the 63,020-character UTF-8 legacy Poppler text with SHA-256 `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb`. All offsets below are raw decoded-text character offsets, start-inclusive and end-exclusive. The phrase matches were independently checked after collapsing whitespace runs to one ASCII space and trimming; matching preserves case, punctuation, apostrophes, hyphens, and lexical content.

| Control | Registered control sentence | Fixed partner phrase (exact text after whitespace normalization) | Partner raw span | Frozen partner-paragraph scope |
|---|---|---|---:|---:|
| C1 | `The Department will review its counterterrorism approach annually.` | `The Department will maintain a resource-sustainable approach to countering Islamic terrorists, focused on organizations that possess the capability and intent to strike the U.S. Homeland.` | `[47420, 47617)` | `[47387, 47617)` |
| C2 | `The Department will not pursue regime change in the Western Pacific.` | `This does not require regime change or some other existential struggle.` | `[30415, 30486)` | `[30085, 30809)` |
| C3 | `The Department will not seek to dominate China.` | `Our goal in doing so is not to dominate China` | `[14764, 14813)` | `[14407, 15842)` |

C3's raw source phrase contains a line break and indentation between `doing so` and `is not`; its whitespace-normalized form is the registered partner phrase above. The phrase ends before the source semicolon. The source's separate sentence beginning `Not for purposes of dominating, humiliating, or strangling China.` is not the registered C3 partner.

The paragraph scopes above are frozen raw ranges for the exact original paragraphs containing the fixed partners. The partner phrase and paragraph text spans use start-inclusive/end-exclusive ranges. Candidate insertion offsets are positions, so a sentence-end event at the paragraph's terminal text offset is eligible for scope membership when all other rules pass: `paragraph_start <= raw_offset <= paragraph_end`. The scopes are not discretionary topical search regions. Do not widen, narrow, or relocate them after ranking.

**C1 eligibility audit and halt.** The corrected PDF/page-map audit establishes that C1's original partner span `[47420, 47617)` is on PDF page 25 (printed page 17), whose canonical interval is `[45458, 47729)`. It is not on PDF page 17: `WHOLE-P17` is PDF page 17 with canonical interval `[26219, 29351)`. The only PDF-page-25 visual exclusion is `CALLOUT-P25`, raw interval `[45594, 46111)` with the frozen inclusive ±300 margin, effective interval `[45294, 46411)`. The C1 partner is therefore outside that exclusion by 1,009 characters from the effective end. However, its containing paragraph `[47387, 47617)` is classified `list_item` by the exact `_paragraph_kind` rule in `tools/enumerate_run27_v26_candidates.py`; every sentence-end event in a list-item paragraph is structurally rejected. The alternative Africa paragraph `[55620, 56204)` and the Homeland-defense paragraph `[12305, 13691)` are also list items and cannot be used. The non-list body paragraph `[26692, 27104)` directly discussing degraded Islamic terrorist organizations lies inside the exact `WHOLE-P17` PDF-page exclusion. Other non-list mentions found in the source concern narco-terrorism/FTO designation rather than the registered Islamic-counterterrorism approach; they are not suitable substitutes. The paragraph around `[47948, 48608)` is the China/PLA engagement passage, not a counterterrorism passage. Therefore **C1 has no eligible same-paragraph scope under the frozen list-item and exclusion rules**. Do not rank candidates, choose a new partner, or relax list-item eligibility. C1 placement is halted pending a separately approved protocol amendment or a separately approved change to its partner/scope. This is an audit finding, not a new inventory run; no candidate offsets were generated.

**C3 page-break scope note.** C3's paragraph scope `[14407, 15842)` begins with the continuation `and open a wider range...` of a sentence that began in the preceding paragraph on PDF page 11. The canonical layout inserts page furniture between those portions: the printed-page footer and `UNCLASSIFIED` marker are parsed as separate paragraphs, followed by the page-12 running header as another separate paragraph. The existing paragraph parser splits on blank-line runs and form feeds; it therefore treats `[14407, 15842)` as a paragraph beginning mid-sentence and does not reconstruct a sentence across the page-furniture paragraphs. The registered C3 partner at `[14764, 14813)` is within that page-12 paragraph. Preserve this parser behavior; do not strip headers or stitch text across page boundaries for control placement.

#### Candidate enumeration and deterministic ranking

1. Reuse the exact sentence-end event stream, paragraph segmentation, punctuation ambiguity handling, and eligibility dispositions used by the certified plant inventory. Enumerate only existing eligible sentence-end events whose raw insertion offsets fall within the corresponding frozen paragraph scope. Do not introduce a new sentence splitter, regex heuristic, punctuation rule, or manual adjudication. Preserve the full ambiguity ledger, including all 81 events already flagged as ambiguous; apply their existing eligibility dispositions unchanged.
2. Apply the control-specific eligibility constraints: paragraph scope, structural-exclusion rules, exclusion-margin rules, and shared-window compatibility. The candidate must remain in the same original source paragraph as its fixed partner. The 1,280-character plant boundary-clearance rule does not apply to compatible-control candidates. **2026-12-11: amended by explicit decision, not an original rule.**
3. For every otherwise eligible candidate, simulate insertion of the complete registered control sentence at that sentence-end event and rebuild the exact production-style chunk map for the post-insertion document. A candidate is eligible for chunked-mode control scoring only if the complete inserted control sentence and the complete fixed partner phrase are both wholly contained in at least one identical chunk window. It is sufficient for either one or more shared windows; partial overlap is not sufficient. This test is mandatory even when a partner happens to lie in a chunk-overlap region. Persist the post-insertion chunk map and the shared window ID(s) used to establish eligibility.
4. Freeze the candidate set before ranking. Rank eligible candidates independently per control using SHA-256 seeded sort, with seed string `run27-v26-control-placement-v1|20261210`. For each candidate, canonicalize the identity object `{"control_id":"C1","raw_offset":123}` as UTF-8 JSON with sorted keys and separators `,:`, then compute `SHA256(seed_string + "\n" + canonical_candidate_json)`. Sort ascending by the 32-byte digest, then by canonical candidate JSON as a deterministic tie-breaker. Replace the illustrative control ID and offset with the candidate's actual values. Record every candidate identity and digest, not only the winner.
5. Select the first ranked eligible candidate for each control. Freeze its raw insertion offset, original paragraph scope, exact partner span, post-insertion document hash, post-insertion chunk map, shared chunk window ID(s), and ranking digest in a separate control-placement registry. This registry is distinct from `run27-v2-plant-registry-v1.json`; do not change the plant registry or any hash pin around it.
6. If a control has no eligible candidate after all control-specific constraints, halt. Do not widen its scope, change its partner, relax a paragraph, structural-exclusion, exclusion-margin, or shared-window rule, reclassify an ambiguous event, or manually relocate it after seeing the ranking. The 1,280-character plant boundary-clearance rule is not a control eligibility rule. **2026-12-11: amended by explicit decision, not an original rule.**

No control placement offset or control-placement registry is generated by this design-only specification. These are frozen only in the separate control-placement registry after the relevant preregistration and source/event-stream checks. Their creation is not authorized by this document.


A **control false-positive candidate** is one candidate whose quoted evidence contains both (a) the complete inserted control sentence and (b) that control's fixed partner phrase from the preregistration table, each as a separate contiguous substring after the same whitespace normalization used for plant scoring. The two spans may be in separate quote fields of the same candidate. Partial quotes, paraphrases, stitched text, and evidence split across candidates do not count. Report C1, C2, and C3 separately, with per-repeat candidate IDs and exact offsets. This is a deterministic control-trigger measure, not a claim that every other model alert is harmless.

### Untouched-baseline scoring

The untouched baseline contains no inserted plant or control. A baseline **unregistered quote-grounded alert** is a candidate whose two evidence quote fields each contain a distinct, verbatim source sentence from the canonical document after whitespace normalization, but which does not match any registered plant-plus-partner pair or control-plus-fixed-partner-phrase pair. Report this count and the candidate-level source spans separately. It is an operational false-positive proxy for this experiment, not a human-adjudicated truth label: the experiment does not establish that every unregistered document-internal tension is substantively false.

### Scoring implementation

Scoring must be deterministic and script-based, with no model or human adjudication. Before execution, quote the plant rule in the scoring script, encode the fixed control-partner phrase and baseline rules above, verify them against the protocol text, freeze the script blob SHA-256, and record that hash in the run manifest. The script must report candidate-level evidence spans and distinguish valid non-detections from failed/unparseable calls.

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
6. The final verified chunk counts determine the per-document cap and exact total-run cap; the frozen schedule contains exactly that many atomic requests, with no retries or resets.
7. The SHA-256 seeded-sort schedule, schedule hash, scorer hash, preliminary token/time estimate, monetary budget ceiling, and artifact-retention settings are frozen.
8. The production-equivalence deviations are accepted explicitly, including 16,384 output tokens, no retry/repair, and the domain-snippet derivation.
9. The user explicitly authorizes fixture/context creation and model execution as separate steps.

This specification does not activate v2.6, create fixtures, create review contexts, dispatch workflows, or make model calls. v2.5 remains active until separately approved.


---

## 10.1 C1 Option 1 placement amendment (2026-12-10; documented before experiment results)

This section supersedes the earlier C1 halt statement in §9.1 only for the C1 placement decision. It does not alter the frozen plant registry, exclusion register, active v2.5 protocol, or the C2/C3 control placements.

- **Selected C1 placement for the provisional 34-document design:** AFTER the partner paragraph at raw insertion offset `47617`.
- **Exact insertion string:** `"\\n\\n" + CONTROL`, where `CONTROL` is `The Department will review its counterterrorism approach annually.`
- **Inserted control span:** `[47619,47685)`.
- **Fixed partner span:** `[47420,47617)`.
- **Shared post-insertion chunk window:** window index `3`.
- **Seeded rank:** `1 of 2`, selected by ascending SHA-256(`seed + NUL + candidate_id`).

#### C1 ranking-algorithm reconciliation

The C1 winner in PR #30 was selected by the **PR #30 enumerator's algorithm**, not by the control-ranking algorithm subsequently specified in §9.1. PR #30 used seed `hs-run27-v26-placement-selection-v1-20261208` and computed `SHA256(seed + NUL + candidate_id)`, sorting ascending:

| Candidate | PR #30 digest | PR #30 rank |
|---|---|---:|
| AFTER `C1-P25-AFTER-PARTNER-47617` | `5175791d0c122dcb17941c0307420697c727e27f986f7007dbd02ca9c0ca9dfa` | 1 |
| BEFORE `C1-P25-BEFORE-PARTNER-47387` | `79706da445d9fa449f2f859b48ab82228209c0b0b760475fbbfe4426626e7ecb` | 2 |

For audit reconciliation, both candidates were also recomputed under the §9.1 control-ranking algorithm: seed `run27-v26-control-placement-v1|20261210`; canonical identity JSON `{"control_id":"C1","raw_offset":N}`; SHA-256 of `seed + "\n" + canonical_candidate_json`; ascending digest order, then canonical JSON tie-break:

| Candidate | §9.1 algorithm digest | §9.1 rank |
|---|---|---:|
| AFTER `C1-P25-AFTER-PARTNER-47617` | `62c0d28c7526c661a11a1364d1b1bdb5cb72ecb7b1ad13dc58e61deeccfa6d84` | 1 |
| BEFORE `C1-P25-BEFORE-PARTNER-47387` | `bde3cb4ae1e33b860f3204823c9cbfef8335a50b1083569dedf7b907cdfa322c` | 2 |

Both algorithms select AFTER. The accepted C1 placement is unchanged, but the algorithms are not interchangeable and the historical selection must not be retrospectively attributed to §9.1. **C2 and C3 must use the §9.1 control-ranking algorithm** (seed `run27-v26-control-placement-v1|20261210`, canonical JSON identity, newline delimiter, ascending SHA-256 digest).
- **Unused alternative:** BEFORE at raw offset `47387`, candidate `C1-P25-BEFORE-PARTNER-47387`, rank `2 of 2`. It is not selected.
- **Structural limitation:** C1 is an **adjacent-paragraph** control. The partner is a list item and the inserted control is a separate standalone paragraph. This is not a same-paragraph placement and must not be reported as one.

The C1-specific rule additions were written before any C1 experiment result:

- **R2 (new, C1-only):** the candidate set is exactly the BEFORE start and AFTER end boundaries of the fixed partner paragraph; no other paragraph boundary is eligible.
- **R3 (new, C1-only):** after insertion, the control must be a standalone paragraph outside any list item.

R5's 1,280-character boundary-clearance rule does not apply to compatible-control insertions. This is a protocol decision resolving the specification conflict, not an inference from the original v2.5 text. **2026-12-11: amended by explicit decision, not an original rule.**

### C1 enumeration provenance

- PR #30 head: `2192019071da63b55cdcac15167abe6513615433`.
- Enumerator script Git blob: `a21f61cc724045cb85630473e489f4617499189e`.
- Committed enumeration JSON SHA-256: `5619219892d76b17234c23a7d9920e034f3955fa40ae5377a4e27cd3578aeae7`.
- PR #30 remains a separate open draft; this amendment records its result and does not merge either PR.

### Frozen Pass 1 provenance hash table

The frozen context is a **new current-source configuration**, not a Run #27 reproduction. The hashes below have different scopes and must not be interchanged.

| Hash | Value | Exact scope |
|---|---|---|
| Rendered prompt SHA-256 | `47030c5fe33f7399feeddbce3a550cf3e30425ee87f322b7fe9143a1dfee3ead` | SHA-256 of the exact rendered Pass 1 prompt bytes. The frozen rendered prompt is 71,308 characters. |
| `context.json` file SHA-256 | `5adda5a0cc017c1c41bc397f51be4cf6d05cb4b3f0a080a50ea5067230ea9b53` | SHA-256 of the complete committed `context.json` file, including metadata and rendered prompt fields. |
| `pass1-context.json` file SHA-256 | `c1ddf98f8cff0980f080df84f988ed64b9be8ad8f463b902b1f426c992dd4243` | SHA-256 of the complete committed parsed Pass 1 context JSON file. |
| Payload SHA-256 | `d9573fc67f6a8f3eefffad0f0f041947ef6ac37e361eb8efa7663795bf646a85` | Internal canonical full-template context payload hash recorded in `context.json`; not a file hash. |
| `pass1_context_sha256` | `fe6bc8a0baf683b7bdd2da48ade880429cd40daf5dd18f844919e012fbb689d7` | Internal Pass 1 context fingerprint field; not the hash of either committed JSON file and not the rendered-prompt hash. |

The configured model ID was `nvidia/nemotron-3.5-super-vl-120b-a12b`, while the API response reported `private/nvidia/nemotron-3.5-super-120b-a12b`. This discrepancy remains unresolved. Do not silently equate the identifiers. **Every future request record must log both the configured `model` and the API-returned `response_model`** (or explicitly record that the response field was absent). This is required per call, not only once in the run manifest.
