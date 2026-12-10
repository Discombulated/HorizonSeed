# Run 27 Pass 1 context capture: offline recovery

This procedure recovers the deterministic full-template context from already-saved Pass 1 outputs. It does **not** call NVIDIA, repeat Pass 1, or authorize another extraction run.

## When to use it

Use this path only when the Pass 1 extraction step completed and its raw/parsed outputs and `pass1-stage.json` were saved, but the later `--build-template-context` step failed or did not finish. The workflow's failure artifact is named `run27-pass1-context-failure-<run_id>`. Download and extract that artifact without editing its files.

A failure before Pass 1 completes is different: there may be no complete, replayable Pass 1 record. Do not treat a partial response set as a frozen context, and do not rerun extraction unless a separate explicit retry authorization is granted.

## Offline recovery

1. Preserve the downloaded failure artifact unchanged. Record the originating Actions run ID and the artifact name.
2. Check out the exact workflow/runner commit used by that run. Do not substitute the current branch head if it differs.
3. Check out the pinned source commit `58431f346eba8d23f6d990a365ccd4e223bdaf82` into a separate `source/` directory. The runner independently verifies the source commit, source blob pins, and canonical-text hash.
4. Install the pinned, non-secret runtime dependencies: `openai==1.109.1` and `httpx==0.28.1`. No API key is needed for this command.
5. Run the context builder against the extracted artifact directory:

```bash
python tools/run27_pass1_context_capture.py \
  --source-root source \
  --output-dir pass1-output \
  --build-template-context
```

The command re-parses the saved raw responses using the pinned source parser, verifies that replay reproduces the saved Pass 1 context hash, rebuilds the production domain detection and full-template payload, and writes `context.json`, `manifest.json`, and `SHA256SUMS`. It makes no model/API call.

6. Verify the command exits successfully and inspect the resulting manifest and checksums. Preserve the original failure artifact as well as the recovered output. Record that this is an offline recovery from the original run, not a new extraction and not a Run #27 reproduction.

## If the failure was in commit-context

If the full-template step succeeded but the GitHub commit job failed, use the successful workflow artifact `run27-pass1-context-success-<run_id>` or the `run27-pass1-context-commit-failure-<run_id>` diagnostic artifact. The complete context should already be present; do not run Pass 1 again. If rebuilding is necessary, use the same offline command above. Do not overwrite an existing frozen-context branch or destination. Any subsequent repository write must be reviewed and performed as a separate, explicitly authorized recovery action.

## Stop conditions

Stop and preserve evidence if any required file is missing, the replayed Pass 1 hash differs, source pins do not match, or the command cannot complete. Do not repair, edit, or manually reconstruct model responses. Do not set `retry_approved=true` merely to get past a guard: that input requires separate explicit authorization for a new extraction attempt.

The first complete context remains the frozen context. Offline rebuilding is a deterministic post-processing recovery, not a rerun.
