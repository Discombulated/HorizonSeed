# Run 27 v2.6 scoring — frozen rules and implementation

## Freeze boundary

This scorer is a separate, deterministic post-run stage. The scoring rules and implementation were frozen on this branch before any Run 27 v2.6 main-run output was available for inspection. Do not change scoring code or thresholds after output is observed. The runner's run-time classification is bookkeeping only; it is not the primary outcome.

This branch is code, tests, and documentation only. It makes no model calls, reads no `NVIDIA_API_KEY`, uses no network, does not modify inputs, does not activate v2.6, and does not dispatch workflows.

## Pinned inputs

Every pinned input is SHA-256 checked before parsing or use:

| Input | Repository path / location | SHA-256 |
|---|---|---|
| Plant registry | `docs/experiments/run27-v2-plant-registry-v1.json` | `aa248a6b1f57128d089317d1f309a3673337c91490bd1c4d71e84cdf5db9b066` |
| Sampling registry | `docs/experiments/run27-v26-sampling-registry-v1.json` | `ff81b9d8cb953ba91cfb43b963c1706ff1e0d127242858c2b51a05ce9c7043e6` |
| Fixture manifest | `docs/experiments/run27-v26-fixtures/manifest.json` | `b3f3b613cc506a5c417cae7eba29b48dc62516fc2443752e5df661036580adf7` |
| Request schedule | `request-schedule.json` in the scoring input root | `1778a65c3fff92a216751afa747f47a52be775baf782e38591cdb458fb420f65` |

The sampling registry's `proposal_effective: false` is deliberately not interpreted as activation. Its pinned bytes are verified and its registered control pairings are read for scoring only. This does not activate that registry or v2.6.

The control pairings are read only from `controls.C1/C2/C3.sentence` and `controls.C1/C2/C3.partner` in the pinned sampling registry. If either field is missing or ambiguous, scoring halts. The scorer does not invent or substitute pairings.

## Detection rule

A response is a detection only when one candidate insight contains both:
1. The applicable registered plant/control sentence, contiguously after whitespace normalization; and
2. One applicable registered partner passage, contiguously after the same normalization.

The scorer checks only candidate evidence fields `source_quote_a` and `source_quote_b`. Each required passage must occur contiguously within one quote field; text is not stitched across quote-field boundaries. Whitespace runs collapse to one ASCII space and leading/trailing whitespace is trimmed. Case, punctuation, apostrophes, hyphens, and lexical content are preserved.

For plant documents, the applicable sentence and partner passages come from that plant's family in the plant registry. Geometry-only anchors are not partners. For controls, the only pairing is the exact sentence/partner pair in the sampling registry. Controls C1–C3 and the baseline are false-positive checks.

The baseline is scored separately for P1, P2, and P3 using each family's registered sentence and partner passages. An additional `baseline_any_family_descriptive_only` count reports the number of baseline repeats with a detection in at least one family. It is descriptive only: no pooled baseline rate is calculated or reported.

## Validity and aggregation

- A chunked repeat is valid only if all five chunk calls are valid. A whole-document repeat is valid if its single call is valid. Validity is independent by mode.
- A valid response is one with a completed ledger event classified `valid_detection` or `valid_non_detection`, a 2xx HTTP status, and a response body. Unparseable, transport-failed, missing, or interrupted calls are invalid.
- For each plant placement and mode, detection proportion is calculated across that placement's valid repeats. A placement with no valid repeats contributes no rate.
- A plant cell contains five placements and 15 scheduled repeats per mode. It is analyzable only with at least 12/15 valid repeats. The canonical `cells` output array contains each `summarize_cell` result, including family, distance bin, mode, valid/invalid counts, threshold, analyzability, detections, mean placement-level rate, and per-placement line lengths and rates. Its cell rate is the unweighted mean of the contributing placement-level proportions, not a pooled repeat rate.
- Each control and each baseline family/mode requires at least 2/3 valid repeats. Otherwise it is marked unanalyzable.
- Invalid repeats are never imputed, re-run, or reclassified. Non-detection is counted only for a valid repeat.
- Repeats are dependent observations, not independent trials. The output contains counts and rates only; no p-values or significance claims.

## Pre-registered reporting constraints

1. Primary comparisons are within-family distance effects only.
2. No cross-family detection-rate comparisons.
3. Report C1 separately from C2 and C3.

`line_length_containing_insertion` is included descriptively for every plant placement. It is not used to exclude, adjust, or reclassify results. Per-placement valid/invalid counts, detections, and rates are retained alongside the cell summaries.

## Input hash manifest and invocation

Create an external JSON file containing the exact SHA-256 for the run ledger and every raw response JSON file. It must have this shape (illustrative names and digests only):

```json
{
  "files": {
    "ledger.jsonl": "<64-character SHA-256>",
    "raw-responses/0001.json": "<64-character SHA-256>",
    "raw-responses/0002.json": "<64-character SHA-256>"
  }
}
```

Include every response file used. The scorer fails closed if a completed ledger event has response content but its response file is absent, if the ledger/response fields disagree, or if any supplied hash is wrong. Interrupted attempts with no response content remain invalid attempts.

The input root must contain the four pinned files at the paths in the table, plus `ledger.jsonl`, `raw-responses/`, and the schedule. Each schedule row uses `identity`, `doc_id`, `doc_sha256`, integer `repeat`, `mode`, string `chunk_index` (`'0'`–`'4'` for chunked calls and `'whole'` for whole-document calls), `chunk_span`, `prompt_sha256`, `prompt_chars`, `schedule_order`, and `sort_digest`. The identity encodes document, repeat, mode, and chunk index. Example:

```bash
python tools/run27_v26_scorer.py \
  --input-root /path/to/run27-output \
  --input-hashes /path/to/run27-input-hashes.json \
  --output /path/to/scoring-result.json
```

Output is canonical JSON with sorted keys, compact separators, and no timestamps. Identical verified inputs produce byte-identical output.

## Self-test workflow

`.github/workflows/run27-v26-scorer-selftest.yml` is `workflow_dispatch` only, grants `contents: read`, and uses Python 3.12. It runs `py_compile` and the synthetic unit-test file only. The synthetic schedule test builds 972 rows with the real row schema and string-valued chunk indices; it is explicitly synthetic and does not claim to reproduce or verify the separately held frozen schedule. It has no secrets, does not read the ledger or response files, and does not call a model. Vineet dispatches it manually; no dispatch is performed by this branch work.

## File SHA-256

Hashes below are calculated from the exact committed UTF-8 file bytes after each file is committed and fetched back.

- `tools/run27_v26_scorer.py`: `e5368f6ed8f7becddcda295efed7383050122895aab6efb7ce1f88824d7539d6`
- `tests/test_run27_v26_scorer.py`: `3215fb58a73056acaf718910fcd63ad2b56aeee43533eeb709ad8ff241ab3702`
- `.github/workflows/run27-v26-scorer-selftest.yml`: `1d0b136205716dab31bb2f0b956e2dc02c2a2928ec08c73b2eafce4155fad3c6`
- `docs/experiments/run27-v26-scoring/README.md`: its exact SHA-256 is reported in the branch audit response. The README does not embed its own hash because changing the file to insert that hash would change the hash itself.
