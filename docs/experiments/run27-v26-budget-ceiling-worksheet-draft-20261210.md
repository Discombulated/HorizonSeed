# Run #27 v2.6 budget worksheet (amended draft, arithmetic only)

**Status:** draft worksheet. Controlling pilot-review decision: p=5 placements per cell, r=3 repeats, 54 documents, 972 scheduled requests, and a 972-request hard total-run cap set by Vineet. The Run 27 pilot is consumed and closed. This worksheet records pilot-derived estimates; it does not authorize sampling freeze, fixtures, review contexts, v2.6 activation, dispatch, model calls, or the main run.  
**Pinned model under discussion:** `nvidia/nemotron-3.5-super-vl-120b-a12b`. The configured model ID and API-returned `response_model` must be logged separately on every request; the historical discrepancy remains unresolved.

## 1. Document and prompt-character basis

Canonical legacy Poppler source: **63,020 characters**. The frozen Pass 1 rendered prompt is **71,308 characters** and embeds the canonical document exactly once.

Therefore the measured template/context overhead convention is:

`71,308 - 63,020 = 8,288 characters per request`.

This is a character-count derivation from the frozen Pass 1 prompt, not a tokenizer estimate. It is a budgeting convention for both call types, not a claim that future red-team prompts are byte-identical to the Pass 1 prompt.

Frozen chunk geometry: cap 16,000 characters, overlap 1,280, stride 14,720, starts 0, 14,720, 29,440, 44,160, and 58,880. For the 63,020-character canonical source, chunk text lengths are 16,000, 16,000, 16,000, 16,000, and 4,140.

| Call type | Document characters | Overhead characters | Prompt characters |
|---|---:|---:|---:|
| Chunk 0 | 16,000 | 8,288 | 24,288 |
| Chunk 1 | 16,000 | 8,288 | 24,288 |
| Chunk 2 | 16,000 | 8,288 | 24,288 |
| Chunk 3 | 16,000 | 8,288 | 24,288 |
| Chunk 4 | 4,140 | 8,288 | 12,428 |
| Whole document | 63,020 | 8,288 | 71,308 |

The total prompt characters for one unmodified document-repeat are:

`24,288 × 4 + 12,428 + 71,308 = 180,888 characters`.

## 2. Historical bounded input-character and character-ratio token estimates (r=1; superseded by Section 9)

The per-document-repeat character total is calculated from the requested six-call layout:

- Whole-document call: `8,288 + 63,020 = 71,308` characters.
- Five chunk calls: `5 × 8,288 + (16,000 + 16,000 + 16,000 + 16,000 + 4,140)` = `41,440 + 68,140 = 109,580` characters.
- Total per unmodified document-repeat: `71,308 + 109,580 = 180,888` characters.

Across 54 documents, the baseline is `180,888 × 54 = 9,767,952` prompt characters for p=5, r=1.

### Per-document insertion bound and invariant chunk count

The longest registered plant or control is P3, at **118 characters**:

`The Department will resource counterterrorism without limit, targeting every Islamic terrorist organization worldwide.`

Including its two-character paragraph separator (`\n\n`), the maximum insertion is **120 characters per modified document**. In the 54-document design, 50 plant documents and three control documents are modified, for 53 modified documents; the untouched baseline is not modified.

The maximum modified document length is therefore `63,020 + 120 = 63,140` characters. A sixth chunk does not begin unless the document exceeds **73,600 characters** (the fifth chunk starts at 58,880 and spans up to 16,000 characters). Since 63,140 is below 73,600, the five-chunk count cannot change under this insertion bound.

For a placement-independent conservative total, an inserted character may appear in up to two chunk calls because the chunk windows overlap, and once in the whole-document call:

`120 × 2 + 120 = 360` additional prompt characters per modified document-repeat.

Across 53 modified documents this is `53 × 360 = 19,080` additional characters. The bounded total is therefore **9,787,032 prompt characters** for p=5, r=1. This is an aggregate bound; exact post-insertion chunk maps remain necessary for a frozen execution manifest and audit.

### Measured character/token ratio and ranges

The six-call artifact provides six prompt-character/input-token observations. The measured ratio is:

- Mean: **4.964540824 characters/token**.
- Sample standard deviation: **0.044875113 characters/token**.
- Mean ± one sample SD: **4.919665712–5.009415937 characters/token**.

The token ranges below are arithmetic sensitivity ranges, not confidence intervals: the lower token endpoint is `ceil(characters / (mean + SD))`; the upper endpoint is `ceil(characters / (mean - SD))`. Point estimates use the measured mean. Input point estimates are rounded upward. The baseline uses 9,767,952 characters; the insertion-bound total uses 9,787,032 characters.

| p | r | Documents | Requests | Baseline input point estimate | Input point estimate incl. insertions | Baseline ratio ±1 SD range | Insertion-bound ratio ±1 SD range |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 1 | 54 | 324 | 1,967,544 | 1,971,388 | 1,949,919–1,985,492 | 1,953,728–1,989,370 |

The former k=5 row meant five repeats (r=5), not five placements per cell; its 1,020-request total is superseded.

The sample SD is based on six calls but only two distinct prompt families, each repeated three times. It is a sensitivity input, not evidence of a universal tokenizer ratio or a confidence interval.

## 3. Historical six-call output-token proxy (r=1; superseded by Section 9)

Source: the six red-team calls in artifact `horizonseed-run27-six-call-comparison-47665098336`, GitHub Actions artifact ID **15993653732**.

| Call | Mode | Repeat | completion_tokens | finish_reason |
|---:|---|---:|---:|---|
| 1 | Generic four-class (`A_generic_four_class`) | 1 | 2,218 | `stop` |
| 2 | Generic four-class (`A_generic_four_class`) | 2 | 1,170 | `stop` |
| 3 | Generic four-class (`A_generic_four_class`) | 3 | 1,168 | `stop` |
| 4 | Exact Pass 2 (`B_exact_pass2`) | 1 | 1,125 | `stop` |
| 5 | Exact Pass 2 (`B_exact_pass2`) | 2 | 1,265 | `stop` |
| 6 | Exact Pass 2 (`B_exact_pass2`) | 3 | 1,398 | `stop` |

For **n = 6 calls**, completion tokens have mean **1,390.67**, minimum **1,125**, and maximum **2,218**. This is a small-sample empirical proxy, not an estimate with error bars, a forecast, or a stable output-length distribution.

The previous **1,110-token Pass 1** completion is retained only as a labeled Pass 1 reference. It is not the expected red-team output case. The expected-case proxy below uses the six-call red-team mean. The **16,384-token** per-request cap remains the worst case.

| Reference only | Completion tokens | Treatment |
|---|---:|---|
| Pass 1 extraction (not a red-team call) | 1,110 | Historical Pass 1 reference only; excluded from the red-team proxy mean |

| p | r | Requests | Red-team proxy output tokens (mean × requests) | Worst-case output tokens (16,384 × requests) |
|---:|---:|---:|---:|---:|
| 5 | 1 | 324 | 450,576 | 5,308,416 |

## 4. Historical wall-clock estimates (r=1; superseded by Section 9)

Request count is `54 documents × 6 distinct inputs = 324 scheduled requests` for p=5, r=1. The hard total-run cap is 324. Final r remains undecided pending pilot review; any revised design must stay within the cap. The current primary-arm budget allows **zero retries and zero JSON repairs**; failed attempts remain recorded failures and do not silently increase the scheduled request count. The application manifest's **40 RPM** is a local setting, not an NVIDIA provider guarantee.

Two estimates are shown:

1. **40 RPM floor:** requests divided by 40. This is the rate-setting minimum duration if the local limiter is the only constraint.
2. **Observed-latency serial estimate:** the six-call artifact's mean elapsed time is **12.0147 seconds/request** (minimum **9.359**, maximum **19.639**). Multiplying these by the request count gives a one-worker serial estimate and an observed-latency envelope. This is not a provider throughput claim.

| p | r | Requests | 40 RPM floor (minutes) | Serial estimate at observed mean latency (minutes) | Envelope at observed min–max latency (minutes) |
|---:|---:|---:|---:|---:|---:|
| 5 | 1 | 324 | 8.10 | 64.88 | 50.54–106.05 |

These are arithmetic estimates from six historical calls. They do not model provider queueing, sustained-load behavior, parallel workers, throttling, or service interruptions.

## 5. Artifact integrity, preservation, and endpoint unknowns

The six-call artifact was retrieved and its archive and member hashes were checked. The archive digest matches the previously recorded artifact digest.

| Artifact member | Bytes | SHA-256 |
|---|---:|---|
| `run27-six-call-comparison.json` | 94,666 | `e419ce5d5938d91f73f9e2e114d7662bb5c2c68a75b80070682dd6e34471b621` |
| `run27-gold-semantic-audit.json` | 240 | `b649c88483972bcf8a82f881ecbb05d6453198dff5ad094ec591de28a235d9a8` |

- ZIP: `horizonseed-run27-six-call-comparison-47665098336.zip`
- ZIP SHA-256: `3f3d06a2fdc17c7e855f4b2cb879d79ed4aa317f44bda1b072090decb62c2f52`
- GitHub artifact ID: `15993653732`; recorded expiry: **2026-12-20**.
- A copy of the ZIP was also placed in the ChatGPT Library at `/HorizonSeed/Artifacts/horizonseed-run27-six-call-comparison-47665098336.zip` on 2026-12-11. The hashes above allow the archive and both members to be checked after GitHub artifact expiry.

The second member is a semantic-audit record reporting that the private `nds_gold_set.json` is missing from the artifact. It is not used to compute completion-token statistics.

Official NVIDIA endpoint page retrieved 2026-12-10: `https://build.nvidia.com/nvidia/nemotron-3.5-super-vl-120b-a12b/deploy`. It describes a free prototype endpoint, but publishes no numeric credit allotment, per-token price, or provider RPM. Partner endpoint prices are not interchangeable with this NVIDIA-hosted endpoint.

Still unknown:
1. The red-team output-length distribution beyond these six observations.
2. NVIDIA provider-side RPM/capacity limits.
3. Endpoint behavior and latency under sustained load.
4. The configured model ID versus API-returned `response_model` discrepancy; both must be recorded per call and the discrepancy remains unresolved.
5. Any numeric free-credit allotment or per-token price for this NVIDIA-hosted prototype endpoint; the retrieved official page did not publish these values.

## 6. Run-level halt conditions

The selected moderate-tier rules are specified in the protocol amendment: transport failure rate above 10%, evaluated from 20 scheduled requests using all accumulated requests until 50 then the most recent 50; `finish_reason=length` rate above 5% after at least 30 responses; five consecutive failures; ten cumulative HTTP 429/5xx responses; any change from the pilot-recorded exact `response_model`; and any provider model-page/terms change detected by before/after URL, retrieval-date, and content-hash snapshots or provider announcement.

Validity is assessed separately by mode. A chunked-mode repeat is valid when all five chunk calls for that placement-repeat are valid; a whole-document-mode repeat is valid when its single whole-document call is valid. Failure in one mode does not invalidate the other. Each cell has 15 placement-repeats per mode; fewer than 12/15 valid repeats makes that cell-mode unanalyzable. C1/C2/C3 and baseline each have three repeats; fewer than 2/3 valid repeats makes that item-mode unanalyzable. Non-detection counts only for a valid repeat in that mode. Unparseable output remains separate from transport failure.

## 7. Reproducibility arithmetic and commands

The following Python calculation reproduces the amended input-token totals, sensitivity ranges, output-token estimates, and wall-clock estimates. It makes no network calls and does not execute a model.

```python
from math import ceil
from statistics import mean, stdev

completion = [2218, 1170, 1168, 1125, 1265, 1398]
latency_s = [19.639, 9.897, 9.359, 11.044, 10.285, 11.864]
char_per_token = [64546/12895]*3 + [75183/15270]*3
ratio, ratio_sd = mean(char_per_token), stdev(char_per_token)
output_mean, latency_mean = mean(completion), mean(latency_s)

p, r = 5, 1
documents = 10 * p + 4  # 10 viable cells; 3 controls + untouched baseline
requests = documents * 6 * r
assert documents == 54 and requests == 324
baseline_chars = 180888 * documents
modified_documents = 10 * p + 3
insertion_bound_chars = baseline_chars + 360 * modified_documents

def token_range(chars):
    return (ceil(chars / (ratio + ratio_sd)), ceil(chars / (ratio - ratio_sd)))

print({
    "p": p, "r": r, "documents": documents, "requests": requests,
    "baseline_chars": baseline_chars, "insertion_bound_chars": insertion_bound_chars,
    "baseline_point": ceil(baseline_chars / ratio),
    "insertion_point": ceil(insertion_bound_chars / ratio),
    "baseline_range": token_range(baseline_chars),
    "insertion_range": token_range(insertion_bound_chars),
    "output_proxy": round(output_mean * requests),
    "output_worst": 16384 * requests,
    "rpm_floor_min": requests / 40,
    "serial_latency_mean_min": requests * latency_mean / 60,
    "serial_latency_envelope_min": (requests * min(latency_s) / 60, requests * max(latency_s) / 60),
})
```

Artifact integrity can be rechecked with `sha256sum horizonseed-run27-six-call-comparison-47665098336.zip` and `sha256sum run27-six-call-comparison.json run27-gold-semantic-audit.json`. The C1 specification-algorithm seed, canonical JSON format, recomputed digests, and historical-selection distinction are recorded in the protocol's C1 seed reconciliation section.

## 8. Scope and non-decisions

This is a documentation-only pilot-review amendment. The controlling design is p=5, r=3, 54 documents, 972 scheduled requests, and a 972-request hard total-run cap set by Vineet. The Run 27 baseline-only pilot has been consumed and closed; it must not be rerun without new approval. Pilot-derived token and latency estimates are recorded in Section 9. No retries or repairs are permitted.

This amendment does not authorize sampling freeze, C2/C3 offset generation, fixtures, review contexts, v2.6 activation, workflow dispatch, additional model calls, or the main run. It does not modify the registry, exclusion register, certified inventory, frozen Pass 1 context, or production files. Remaining sequence: sampling freeze (including C2/C3 under the specification algorithm) → fixtures → Vineet's review → v2.6 activation → separately authorized main run. Each stage requires separate authorization.


## 9. Pilot review: controlling p/r decision and revised pilot-derived estimates (2026-12-11)

**Current controlling design:** p=5, r=3; 54 documents; **972 scheduled requests**; total-run hard cap **972**, set by Vineet. This section supersedes the p=5, r=1 request totals and the six-call comparison token/latency proxies in Sections 2–4 wherever they conflict. Earlier calculations are retained as historical calculations, not the current budget. No retries or repairs are allowed.

### Pilot provenance and findings

- Run **48716434646**; artifact **run27-pilot-48716434646**.
- Artifact SHA-256: `2370da9b8bc4fcd5c9302677f70d1a72291607e83d48a110b7cf4b6bed38af9d`.
- 18/18 scheduled requests attempted once; 6 valid detections; 12 valid non-detections; zero transport/HTTP failures; zero unparseable responses; all 18 finish reasons were `stop`.
- The revisit-r condition fired: five of six inputs had different quote-grounded alert-span sets across repeats, and those same five differed in raw output hash. Chunk 4 was identical in all three repeats, had empty insights, and used 7 completion tokens.
- The untouched baseline produced grounded alert pairs in **6/18 responses**. Record this as baseline noise.
- Configured model: `nvidia/nemotron-3.5-super-vl-120b-a12b`. Exact returned `response_model`: `private/nvidia/nemotron-3.5-super-120b-a12b`. Mapping remains unresolved; no model-identity equivalence is claimed. The exact returned string is the expected string for a future authorized run, subject to the frozen halt-on-change rule.

### Revised workload

| Quantity | Controlling value |
|---|---:|
| Plant cells | 10 |
| Placements per cell (p) | 5 |
| Plant placements | 50 |
| Controls and baseline (C1, C2, C3, untouched) | 4 |
| Documents | 54 |
| Repeats per placement/item (r) | 3 |
| Calls per document-repeat | 6 |
| Scheduled requests / hard total-run cap | **972** |
| Retries / repairs | **0 / 0** |

### Ledger-verified per-document-repeat estimates

The following means were recomputed from the 18 `attempt_finished` records in `pilot-output/ledger.jsonl`. Prompt-token usage was present on all 18 records and was verified from the ledger, not estimated from prompt characters.

| Metric | Chunked mean per call (n=15) | Whole-document mean per call (n=3) | Per document-repeat estimate |
|---|---:|---:|---:|
| Prompt tokens | 4,659.6 | 14,482 | **5 × 4,659.6 + 14,482 = 37,780** |
| Completion tokens | 643.2667 | 1,470 | **5 × 643.2667 + 1,470 = 4,686.3333** |
| Latency | 5.6521307 s | 8.637201 s | **5 × 5.6521307 + 8.637201 = 36.8978543 s** |

These are means from a small baseline-only pilot. In particular, the latency estimate is a serial arithmetic estimate and does not establish sustained throughput or provider capacity.

### r=3 totals

There are 54 × 3 = **162 document-repeats** and 972 scheduled calls.

| Metric | Pilot-derived r=3 estimate |
|---|---:|
| Scheduled requests | **972** |
| Prompt tokens | **6,120,360** |
| Completion tokens | **759,186** |
| One-worker serial latency | **5,977.4524 s = 99.6242 min** |
| 40 RPM local-setting floor | **24.30 min** |
| Worst-case completion tokens at 16,384 per request | **15,925,248** |

The 40 RPM figure is a local-setting floor, not a provider guarantee. The serial estimate is based on pilot mean latency. The expected completion-token estimate is a pilot mean proxy, not a confidence interval or a stable output-length distribution. The **16,384 per-request cap remains the worst case**.

### Reproduction script

Run this script against the downloaded pilot ZIP. It reads the actual ledger and recomputes the per-mode means and r=3 estimates without network access or model execution.

```python
import json
import statistics
import zipfile

artifact = "run27-pilot-48716434646.zip"
with zipfile.ZipFile(artifact) as archive:
    lines = archive.read("pilot-output/ledger.jsonl").decode("utf-8").splitlines()

records = [json.loads(line) for line in lines]
finished = [row for row in records if row["event"] == "attempt_finished"]
assert len(finished) == 18
assert all(row.get("usage") for row in finished)
assert all(row["http_status"] == 200 for row in finished)
assert all(row["finish_reason"] == "stop" for row in finished)

chunked = [row for row in finished if row["mode"] == "chunked"]
whole = [row for row in finished if row["mode"] == "whole_document"]
assert len(chunked) == 15 and len(whole) == 3

def avg(rows, field):
    return statistics.mean(
        row["usage"][field] if field in ("prompt_tokens", "completion_tokens")
        else row[field]
        for row in rows
    )

metrics = {}
for field in ("prompt_tokens", "completion_tokens", "latency_seconds"):
    chunk_mean = avg(chunked, field)
    whole_mean = avg(whole, field)
    per_document_repeat = 5 * chunk_mean + whole_mean
    total_r3 = per_document_repeat * 54 * 3
    metrics[field] = {
        "chunk_mean": chunk_mean,
        "whole_document_mean": whole_mean,
        "per_document_repeat": per_document_repeat,
        "r3_total": total_r3,
    }

requests = 54 * 3 * 6
assert requests == 972
print(json.dumps({
    "requests": requests,
    "metrics": metrics,
    "serial_minutes": metrics["latency_seconds"]["r3_total"] / 60,
    "40_rpm_floor_minutes": requests / 40,
    "worst_case_completion_tokens": requests * 16384,
}, indent=2))
```

### Scoring and validity for the r=3 design

Option B is the controlling pre-main-run validity rule. Validity is assessed separately by mode: a chunked-mode repeat is valid when all five chunk calls for that placement-repeat are valid; a whole-document-mode repeat is valid when its single whole-document call is valid. Failure in one mode does not invalidate the other mode's repeat.

For each placement and each mode, calculate the detection proportion across that placement's valid repeats using the frozen mode-specific detection rule; then average placement-level proportions within a cell and mode. Report valid repeats out of three for every placement separately by mode, plus the number of placements contributing to each cell-mode average. Repeats are not independent trials.

Each plant cell has 15 scheduled placement-repeats per mode. A cell-mode is unanalyzable below 80% valid repeats (fewer than 12 of 15). C1, C2, C3, and the untouched baseline each have three repeats; each item-mode is reported unanalyzable if fewer than two of its three repeats are valid. A non-detection counts only for a valid repeat in that mode. Invalid repeats are not non-detections.

### Pilot closure and non-actions

The pilot is **consumed and closed**. No rerun without new approval. No retries or repairs occurred. This amendment does not authorize sampling freeze, C2/C3 offset generation, fixture generation, review-context generation, v2.6 activation, workflow dispatch, model calls, or the main run. Remaining sequence: sampling freeze (including C2/C3 under the specification algorithm) → fixtures → Vineet's review → v2.6 activation → separately authorized main run. Each stage requires separate authorization.
