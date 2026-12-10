# Run 27 new Pass 1 context capture

## Scope and freeze rule

This workflow performs one new Pass 1 extraction over the pinned canonical legacy-Poppler text. It is **not** a reproduction of Run #27. The configuration is read from app.py at commit 58431f346eba8d23f6d990a365ccd4e223bdaf82. Runtime checks fail closed if the source commit, source blobs, or canonical-text hash differ.

The first complete Pass 1 result is the frozen context. No Pass 2, red-team analysis, review-context generation, fixture generation, scoring, or downstream pipeline stage is called. A failed attempt retains raw attempt diagnostics in a separately named 30-day artifact. A later attempt is blocked unless the manual workflow dispatch explicitly sets retry_approved=true. Once the frozen-context branch exists, the workflow refuses to replace it, even when retry approval is set. A prior successful Pass 1 step also blocks reruns even if a later artifact or commit step failed.

## Declared settings

| Setting | Value | Source / treatment |
|---|---|---|
| Source commit | 58431f346eba8d23f6d990a365ccd4e223bdaf82 | Pinned checkout |
| app.py Git blob | 7851f7aaf1b30899ecbed1bca40a9abf50891752 | Runtime-verified |
| contradiction_logic.py Git blob | 45e0bc9ac5e3e0595f359ad326292c8b37622b0d | Runtime-verified |
| Comparison script Git blob | 898a48ae24b5b2d263587f00195a93a08263c3a1 | Runtime-verified |
| Canonical text SHA-256 | 42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb | Runtime-verified |
| Model | nvidia/nemotron-3.5-super-vl-120b-a12b | DEFAULT_EXTRACTION_MODEL |
| Temperature | 0.3 | TEMPERATURE_PASS1 |
| Maximum output tokens | 6144 | MAX_TOKENS_STANDARD |
| Prompt | PASS1_PROMPT | Extracted from pinned app.py; prompt SHA recorded |
| JSON mode | Enabled | run_pass1 call to make_api_call |
| Thinking control | chat_template_kwargs.enable_thinking=false | run_pass1 call arguments |
| Chunk size | 35000 characters | run_pass1 default max_chars |
| Chunk overlap | 0.1 | CHUNK_OVERLAP in pinned contradiction_logic.py |
| Workers | 1 | run_pass1 default and session default; explicitly sequential |
| Whole-document model | None | run_pass1 default; whole-document path disabled |
| Outer retries | 1 retry after initial attempt | Two extraction attempts maximum per chunk |
| Inner API retries | 4 attempts maximum per make_api_call | make_api_call default |
| API client retries | 0 | get_client |
| Request timeout | 120 seconds; connect timeout 30 seconds | get_client |
| RPM limit | 40 | NVIDIA_RPM_LIMIT |
| Total API-attempt ceiling | 350 | MAX_TOTAL_CALLS_PER_RUN |
| top_p / seed | Omitted | Provider default / no seed parameter in source call |

The model context budget is 900,000 characters and the prompt safety margin is 800. The effective chunk size is therefore 35,000 characters. With the canonical 63,020-character text and 10% overlap, the source chunker produces **three** sequential chunks starting at offsets 0, 31,500, and 63,000. The third chunk is only 20 characters long. This is an existing consequence of range(0, len(text), step) in the pinned source chunker; the capture runner preserves it rather than silently changing source behavior. Actual chunk ranges are recorded in the manifest.

## Context aggregation and replay

The pinned tools/run_run27_six_call_comparison.py file contains its full Pass 1 context assembly inline in main(); it does not define a single named context-extraction function. It does define the unique(dst, vals) helper used by that assembly. The capture runner AST-loads and calls that exact helper from the pinned script, and factors the surrounding ordered merge, truncation, fallback-instrument, and fixed-domain-snippet steps into build_context. The pinned comparison-script blob is checked at runtime so the source basis cannot silently drift.

For every chunk attempt, the runner saves the raw response, parsed result (or parse failure), prompt hash, chunk index/range, finish reason, usage, and inner retry details. It then aggregates successful chunk responses in ascending chunk-index order. Before declaring completion, it reparses the saved raw responses and rebuilds the context; the replayed parsed responses and context hash must exactly match the live aggregation.

## Outputs

A complete run writes:

- raw-responses.json
- parsed-responses.json
- parsed-responses-final.json
- context.json
- attempt-log.json
- manifest.json
- declared-settings.json
- SHA256SUMS

On success, these files are committed to the dedicated branch artifacts/run27-pass1-context-frozen under docs/experiments/pass1-contexts/run27-current-source-one-worker/, and a success artifact is uploaded with 30-day retention. Failed runs upload a separately named failure artifact with 30-day retention. No failed or partial result is labelled a frozen context.

## Secret and workflow boundary

NVIDIA_API_KEY is exposed only to the **Run the single-worker Pass 1 extraction** step. The source-validation step has no NVIDIA key. The commit job receives only the GitHub token, and upload steps receive no NVIDIA key. No step after Pass 1 makes a model call. The workflow has only workflow_dispatch; no automatic dispatch or model execution is configured.

GitHub requires a workflow_dispatch workflow to exist on the repository's default branch before it can be manually dispatched. This PR targets main; no run can be dispatched from this unmerged PR. After the user reviews and merges it, the workflow will be available for manual dispatch.
