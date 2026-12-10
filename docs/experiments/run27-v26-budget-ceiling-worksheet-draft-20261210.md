# Run #27 v2.6 budget worksheet (revised draft, arithmetic only)

**Status:** draft worksheet; no ceiling or repeat count selected. This is not authorization to create fixtures, freeze a schedule, dispatch a workflow, or make model calls.  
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

## 2. Bounded input characters and token estimates

The per-document-repeat character total is calculated from the requested six-call layout:

- Whole-document call: `8,288 + 63,020 = 71,308` characters.
- Five chunk calls: `5 × 8,288 + (16,000 + 16,000 + 16,000 + 16,000 + 4,140)` = `41,440 + 68,140 = 109,580` characters.
- Total per unmodified document-repeat: `71,308 + 109,580 = 180,888` characters.

Across 34 documents, the baseline is `180,888 × 34 = 6,150,192` prompt characters per repeat.

### Per-document insertion bound and invariant chunk count

The longest registered plant or control is P3, at **118 characters**:

`The Department will resource counterterrorism without limit, targeting every Islamic terrorist organization worldwide.`

Including its two-character paragraph separator (`\n\n`), the maximum insertion is **120 characters per modified document**. At most 33 of the 34 documents are modified.

The maximum modified document length is therefore `63,020 + 120 = 63,140` characters. A sixth chunk does not begin unless the document exceeds **73,600 characters** (the fifth chunk starts at 58,880 and spans up to 16,000 characters). Since 63,140 is below 73,600, the five-chunk count cannot change under this insertion bound.

For a placement-independent conservative total, an inserted character may appear in up to two chunk calls because the chunk windows overlap, and once in the whole-document call:

`120 × 2 + 120 = 360` additional prompt characters per modified document-repeat.

Across 33 modified documents this is `33 × 360 = 11,880` additional characters per repeat. The bounded total is therefore **6,162,072 prompt characters per repeat**. This is an aggregate bound; exact post-insertion chunk maps remain necessary for a frozen execution manifest and audit.

### Measured character/token ratio and ranges

The six-call artifact provides six prompt-character/input-token observations. The measured ratio is:

- Mean: **4.964540824 characters/token**.
- Sample standard deviation: **0.044875113 characters/token**.
- Mean ± one sample SD: **4.919665712–5.009415937 characters/token**.

The token ranges below are arithmetic sensitivity ranges, not confidence intervals: the lower token endpoint is `ceil(characters / (mean + SD))`; the upper endpoint is `ceil(characters / (mean - SD))`. Point estimates use the measured mean. Input point estimates are rounded upward. The baseline columns use the unmodified 6,150,192-character total; the insertion-bound columns use 6,162,072 characters.

| k | Requests | Baseline input point estimate | Input point estimate incl. insertions | Baseline ratio ±1 SD range | Insertion-bound ratio ±1 SD range |
|---:|---:|---:|---:|---:|---:|
| 1 | 204 | 1,238,824 | 1,241,217 | 1,227,726–1,250,124 | 1,230,097–1,252,539 |
| 2 | 408 | 2,477,648 | 2,482,434 | 2,455,452–2,500,248 | 2,460,195–2,505,078 |
| 3 | 612 | 3,716,472 | 3,723,651 | 3,683,179–3,750,372 | 3,690,293–3,757,617 |
| 5 | 1,020 | 6,194,120 | 6,206,085 | 6,138,631–6,250,620 | 6,150,489–6,262,694 |

The sample SD is based on six calls but only two distinct prompt families, each repeated three times. It is a sensitivity input, not evidence of a universal tokenizer ratio or a confidence interval.

## 3. Output-token proxy from six red-team calls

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

| k | Requests | Red-team proxy output tokens (mean × requests) | Worst-case output tokens (16,384 × requests) |
|---:|---:|---:|---:|
| 1 | 204 | 283,696 | 3,342,336 |
| 2 | 408 | 567,392 | 6,684,672 |
| 3 | 612 | 851,088 | 10,027,008 |
| 5 | 1,020 | 1,418,480 | 16,711,680 |

## 4. Wall-clock estimates

Request count is `34 documents × 6 calls × k`. The current primary-arm budget allows **zero retries and zero JSON repairs**; failed attempts remain recorded failures and do not silently increase the scheduled request count. The application manifest's **40 RPM** is a local setting, not an NVIDIA provider guarantee.

Two estimates are shown:

1. **40 RPM floor:** requests divided by 40. This is the rate-setting minimum duration if the local limiter is the only constraint.
2. **Observed-latency serial estimate:** the six-call artifact's mean elapsed time is **12.0147 seconds/request** (minimum **9.359**, maximum **19.639**). Multiplying these by the request count gives a one-worker serial estimate and an observed-latency envelope. This is not a provider throughput claim.

| k | Requests | 40 RPM floor (minutes) | Serial estimate at observed mean latency (minutes) | Envelope at observed min–max latency (minutes) |
|---:|---:|---:|---:|---:|
| 1 | 204 | 5.10 | 40.85 | 31.82–66.77 |
| 2 | 408 | 10.20 | 81.70 | 63.64–133.55 |
| 3 | 612 | 15.30 | 122.55 | 95.46–200.32 |
| 5 | 1,020 | 25.50 | 204.25 | 159.10–333.86 |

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

The current draft does not set numeric halt thresholds. The following are candidate parameters for Vineet to choose and freeze before any future run. Blank thresholds are intentional; this worksheet does not recommend values.

| Parameter | Candidate trigger | Threshold selected by Vineet |
|---|---|---|
| `transport_failure_rate` | Transport/provider failures divided by scheduled requests | **________** |
| `finish_reason_length_rate` | Responses with `finish_reason=length` divided by completed responses | **________** |
| `consecutive_failure_count` | Consecutive failed scheduled requests | **________** |
| `http_429_5xx_count` | Observed HTTP 429 or 5xx responses | **________** |
| `response_model_change` | API-returned `response_model` changes from the recorded expected value | **________** |
| `endpoint_terms_change` | Published endpoint terms change during the run | **________** |

These are unselected candidate triggers, not active thresholds. No default action, retry, endpoint switch, or resume behavior is implied by a blank. A future run specification must define the selected threshold, denominator/measurement rule, and resulting action before execution.

## 7. Reproducibility arithmetic and commands

The following Python calculation reproduces the token totals, sensitivity ranges, output totals, and wall-clock estimates from the recorded inputs. It makes no network calls and does not execute a model.

```python
from math import ceil
from statistics import mean, stdev

completion = [2218, 1170, 1168, 1125, 1265, 1398]
latency_s = [19.639, 9.897, 9.359, 11.044, 10.285, 11.864]
char_per_token = [64546/12895]*3 + [75183/15270]*3

ratio = mean(char_per_token)
ratio_sd = stdev(char_per_token)
output_mean = mean(completion)
latency_mean = mean(latency_s)

for k in (1, 2, 3, 5):
    requests = 34 * 6 * k
    baseline_chars = 180888 * 34 * k
    insertion_bound_chars = (180888 * 34 + 11880) * k
    def token_range(chars):
        return (ceil(chars / (ratio + ratio_sd)),
                ceil(chars / (ratio - ratio_sd)))
    print({
        "k": k,
        "requests": requests,
        "baseline_point": ceil(baseline_chars / ratio),
        "insertion_point": ceil(insertion_bound_chars / ratio),
        "baseline_range": token_range(baseline_chars),
        "insertion_range": token_range(insertion_bound_chars),
        "output_proxy": round(output_mean * requests),
        "output_worst": 16384 * requests,
        "rpm_floor_min": requests / 40,
        "serial_latency_mean_min": requests * latency_mean / 60,
        "serial_latency_envelope_min": (
            requests * min(latency_s) / 60,
            requests * max(latency_s) / 60,
        ),
    })
```

Artifact integrity can be rechecked after extraction with:

```sh
sha256sum horizonseed-run27-six-call-comparison-47665098336.zip
sha256sum run27-six-call-comparison.json run27-gold-semantic-audit.json
```

The spec-algorithm C1 digests can be independently recomputed with:

```python
import hashlib, json
seed = "run27-v26-control-placement-v1|20261210"
for offset in (47387, 47617):
    candidate = json.dumps(
        {"control_id": "C1", "raw_offset": offset},
        separators=(",", ":"),
    )
    digest = hashlib.sha256((seed + "\n" + candidate).encode()).hexdigest()
    print(offset, candidate, digest)
```

## 8. Scope and non-decisions

This is a documentation and arithmetic amendment only. It does not select k, a budget ceiling, a sampling schedule, or a failure threshold. It does not freeze sampling, authorize fixtures or review contexts, activate v2.6, modify the plant registry or exclusion register, dispatch a workflow, or make model calls.
