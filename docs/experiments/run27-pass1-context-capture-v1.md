# Run 27 new Pass 1 context capture

## Scope and freeze rule

This workflow performs one new Pass 1 extraction over the pinned canonical legacy-Poppler text. It is **not** a reproduction of Run #27. The configuration is read from app.py at commit 58431f346eba8d23f6d990a365ccd4e223bdaf82. Runtime checks fail closed if the source commit, source blobs, or canonical-text hash differ.

The first complete Pass 1 result is frozen, then a separate deterministic, keyless workflow step builds the full-template context from that saved Pass 1 output. The frozen `context.json` is the full-template payload, not merely the Pass 1 extraction fields. The Pass 1-only aggregate is retained separately as `pass1-context.json`. No Pass 2 model call, red-team analysis, review-context generation, fixture generation, scoring, or downstream pipeline stage is called.

The first complete extraction is frozen whether it comes from the whole-document request or the chunked fallback. Run #27's four Pass 1 response records could be consistent with a failed/empty whole-document attempt followed by three chunk responses, but that is unproven. If the new whole-document request succeeds, the new context will be based on one response and will be structurally different. The manifest records the actual path. Neither outcome is labelled a Run #27 reproduction.

A failed attempt retains raw attempt diagnostics in a separately named 30-day artifact. Retry approval is required only if a previous run actually started the Pass 1 extraction step and did not complete it. A run that fails during preflight or source validation before the extraction step starts does not require retry approval. A previous successful Pass 1 step blocks reruns even if later deterministic context construction, artifact upload, or commit fails. Once the frozen-context branch exists, the workflow refuses to replace it, even when retry approval is set.

## Declared settings

| Setting | Value | Source / treatment |
|---|---|---|
| Source commit | 58431f346eba8d23f6d990a365ccd4e223bdaf82 | Pinned checkout |
| app.py Git blob | 7851f7aaf1b30899ecbed1bca40a9abf50891752 | Runtime-verified |
| contradiction_logic.py Git blob | 45e0bc9ac5e3e0595f359ad326292c8b37622b0d | Runtime-verified |
| gates.py Git blob | 5068da23713baad1308d789401fbe81b7660671a | Runtime-verified for whole-document response cleanup |
| Comparison script Git blob | 898a48ae24b5b2d263587f00195a93a08263c3a1 | Runtime-verified |
| Canonical text SHA-256 | 42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb | Runtime-verified |
| Model | nvidia/nemotron-3.5-super-vl-120b-a12b | DEFAULT_EXTRACTION_MODEL |
| Temperature | 0.3 | TEMPERATURE_PASS1 |
| Whole-document maximum output tokens | 8192 | PASS1_WHOLE_DOC_MAX_TOKENS |
| Chunked-fallback maximum output tokens | 6144 | MAX_TOKENS_STANDARD |
| Prompt | PASS1_PROMPT | Extracted from pinned app.py; prompt SHA recorded |
| JSON mode | Enabled | run_pass1 call to make_api_call |
| Thinking control | chat_template_kwargs.enable_thinking=false | run_pass1 call arguments |
| Whole-document model | nvidia/nemotron-3.5-super-vl-120b-a12b | WHOLE_DOC_EXTRACTION_MODEL; eligible for this 63,020-character source |
| UI chunk-size default | 25000 characters | min(25000, max_allowed) at the actual app call site |
| Chunk overlap | 0.1 | CHUNK_OVERLAP in pinned contradiction_logic.py |
| Workers | 1 | Parallel Pass 1 slider and run_pass1 call-site default |
| Whole-document outer retries | 0 | One whole-document attempt; make_api_call handles its internal retries |
| Chunked-fallback outer retries | 1 retry after initial attempt | Two extraction attempts maximum per fallback chunk |
| Inner API retries | 4 attempts maximum per make_api_call | make_api_call default |
| Fallback chunk count | 3 | Source chunker with 25,000 size and 10% overlap |
| API client package | openai==1.109.1; httpx==0.28.1 | Pinned in workflow |
| API client retries | 0 | get_client |
| Request timeout | 120 seconds; connect timeout 30 seconds | get_client |
| RPM limit | 40 | NVIDIA_RPM_LIMIT |
| Total API-attempt ceiling | 350 | MAX_TOTAL_CALLS_PER_RUN |
| top_p / seed | Omitted | Provider default / no seed parameter in source call |

The actual app call site passes the UI value max_chars and WHOLE_DOC_EXTRACTION_MODEL into run_pass1; relying only on the function signature defaults would be wrong. The current UI default resolves to 25,000 characters, the whole-document model is the same 120B model as DEFAULT_EXTRACTION_MODEL, and the canonical text fits its 900,000-character context budget with the 800-character safety margin. The workflow therefore attempts one whole-document Pass 1 request first, with an 8,192-token output cap. If that returns a non-empty parsed extraction, it is the complete Pass 1 context and chunking is skipped. If the request fails or returns an empty/invalid extraction, the runner follows the source's chunked fallback with 25,000-character chunks, 10% overlap, and one worker. That fallback yields three chunks starting at 0, 22,500, and 45,000; the last is 18,020 characters. The fallback uses the 6,144-token standard output cap. Actual mode and ranges are recorded in the manifest.

## Context aggregation and replay

The pinned tools/run_run27_six_call_comparison.py file contains its Pass 1 aggregation inline in main(); it does not define a single named context-extraction function. It does define the unique(dst, vals) helper used by that aggregation. The capture runner AST-loads and calls that exact helper from the pinned script, preserving deterministic chunk-order merging and the existing truncation/fallback-instrument behavior. The pinned comparison-script blob is checked at runtime so the source basis cannot silently drift.

The full-template context is built in a separate workflow step after Pass 1, with no NVIDIA key and no model call. It uses the exact production detect_domain_hints function and DOMAIN_KEYWORDS from the pinned contradiction_logic.py, applied to the complete untruncated Pass 1 domain-detection fields. It then applies the production domain-snippet mapping and the pinned app.py ADVERSARIAL_PROMPT_TEMPLATE_REDTEAM. The resulting context.json contains the domain key, detector output, domain snippet, template SHA-256, all template inputs, rendered prompt, rendered-prompt SHA-256, and a canonical payload SHA-256. The manifest records those hashes. This is deterministic prompt-context construction only; it does not invoke the red-team detector.

For the whole-document attempt and every fallback chunk attempt, the runner saves the raw response (or failure), parsed result (or parse failure), prompt hash, stage, chunk index/range, finish reason, usage, and inner retry details. If fallback is used, successful chunk responses are aggregated in ascending chunk-index order. The Pass 1 extraction step reparses its saved raw responses through the same whole-document or chunked path and verifies the Pass 1 aggregate hash. The separate keyless context-build step repeats that replay from disk, verifies it against pass1-context.json, and only then constructs context.json. It hashes the complete template payload and the rendered prompt independently.

## Outputs

A complete run writes:

- raw-responses.json
- parsed-responses.json
- parsed-responses-final.json
- pass1-context.json (Pass 1-only aggregate)
- pass1-stage.json (extraction-stage marker and replay hash)
- context.json (full-template context payload)
- attempt-log.json
- manifest.json
- declared-settings.json
- SHA256SUMS

On success, these files are committed only to the dedicated branch artifacts/run27-pass1-context-frozen under docs/experiments/pass1-contexts/run27-current-source-one-worker/, and a success artifact is uploaded with 30-day retention. The workflow's only push ref is refs/heads/artifacts/run27-pass1-context-frozen; it does not push main or any other branch. If the push is rejected, the workflow reports the success artifact name and keeps the completed context in the 30-day run artifact. Failed runs upload a separately named failure artifact with 30-day retention. No failed or partial result is labelled a frozen context.

## Secret and workflow boundary

NVIDIA_API_KEY is exposed only to the **Run the single-worker Pass 1 extraction** step. The source-validation step and the separate **Build full-template context from saved Pass 1 output** step have no NVIDIA key. The latter runs only deterministic local parsing, domain detection, and prompt rendering. The commit job receives only the GitHub token, and upload steps receive no NVIDIA key. No step after the Pass 1 extraction makes a model call. The workflow has only workflow_dispatch; no automatic dispatch or model execution is configured.

GitHub requires a workflow_dispatch workflow to exist on the repository's default branch before it can be manually dispatched. This PR targets main; no run can be dispatched from this unmerged PR. After the user reviews and merges it, the workflow will be available for manual dispatch.

## Keyless recovery after successful Pass 1

A successful Pass 1 extraction is a one-shot event. If the later **Build full-template context from saved Pass 1 output** step fails, the workflow intentionally blocks another extraction, even when `retry_approved=true`. Do not dispatch the workflow again to recover this condition: that would either be blocked by the success guard or risk violating the one-extraction freeze rule.

Recover the already-saved response data from the failed run's 30-day artifact named `run27-pass1-context-failure-<run_id>`. The extraction step writes its raw and parsed response records and `pass1-context.json` before the separate template-build step runs. Preserve the downloaded artifact unchanged and record its run ID and archive SHA-256 before working on a copy.

Perform recovery offline, with no NVIDIA key and no network/API access:

1. Download the failure artifact from the original workflow run and extract it into a local recovery directory. Verify the artifact's recorded file hashes against `SHA256SUMS`; do not edit or regenerate the saved response files.
2. Check out the exact workflow/runner revision used by that run (the workflow run's `github.sha`) and check out the pinned source commit `58431f346eba8d23f6d990a365ccd4e223bdaf82` in a separate source directory. Do not substitute the current `main` runner or a newer source revision.
3. In an offline environment, with `NVIDIA_API_KEY` unset, run the existing keyless builder against the preserved artifact directory:
   
   ```bash
   env -u NVIDIA_API_KEY python tools/run27_pass1_context_capture.py \
     --source-root source \
     --output-dir recovery-artifact \
     --build-template-context
   ```

4. The builder must replay the saved Pass 1 responses, verify the replay against the saved `pass1-context.json`, and then produce the deterministic full-template `context.json` and updated hashes. It must not make model/API calls. If replay verification or any source/hash check fails, stop and preserve the original artifact; do not manually construct or patch the context.
5. Retain both the untouched original artifact and the recovered output, with their hashes and provenance recorded. Review the recovered manifest and `SHA256SUMS` before any later repository commit. Recovery does not authorize Pass 2, fixture generation, review-context generation, scoring, or experiment execution.

This is a manual, keyless recovery procedure for the already-completed extraction, not a second Pass 1 run. If the artifact is unavailable, incomplete, or fails replay, halt and return for a separate decision. Do not request another extraction as an automatic fallback.

