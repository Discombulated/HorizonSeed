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

## 2. Bounded input tokens: placements are not a blocker for this bound

There are 34 documents: 30 provisional plant placements, three controls, and one untouched baseline. At most 33 documents receive one insertion. The longest inserted text plus separators is bounded at **120 characters** (P3 wording is 118 characters before separators).

A modified document is at most **63,140 characters**. The sixth chunk would not begin until the document exceeds **73,600 characters**, so the five-chunk request count is invariant under these insertions. Exact placement offsets and exact chunk maps are still needed for the frozen execution manifest and audit record, but they are not required to bound total input characters.

For a placement-independent conservative input bound, an inserted character may appear in **up to two chunk calls** because adjacent chunk windows overlap by 1,280 characters, and it appears once in the whole-document call. Thus the maximum additional prompt text per modified document-repeat is:

`120 × 2 chunk appearances + 120 whole-document appearance = 360 characters`.

Across 33 modified documents, the maximum increment is `33 × 360 = 11,880 prompt characters per repeat`. This is **0.193%** of the 6,150,192-character unmodified 34-document total. This bound deliberately allows insertion text to fall inside a chunk overlap; it does not assume each insertion is seen by only one chunk call.

### Six-call measured character/token ratio

Source: six-call comparison artifact `horizonseed-run27-six-call-comparison-47665098336`, artifact ID `15993653732`, SHA-256 `3f3d06a2fdc17c7e855f4b2cb879d79ed4aa317f44bda1b072090decb62c2f52`.

| Arm / repeat | Prompt characters | Input tokens | Characters/token |
|---|---:|---:|---:|
| Generic / 1 | 64,546 | 12,895 | 5.005506 |
| Generic / 2 | 64,546 | 12,895 | 5.005506 |
| Generic / 3 | 64,546 | 12,895 | 5.005506 |
| Exact-template / 1 | 75,183 | 15,270 | 4.923576 |
| Exact-template / 2 | 75,183 | 15,270 | 4.923576 |
| Exact-template / 3 | 75,183 | 15,270 | 4.923576 |

- Arithmetic mean: **4.964540824 characters/token**.
- Sample standard deviation: **0.044875113 characters/token**, or **0.904%** of the mean.
- Observed range: **4.923576–5.005506 characters/token**.

There are six calls but only **two distinct prompt-length/token-count observations**, each repeated three times. The sample standard deviation describes the spread between these two prompt families; it is not a confidence interval and does not establish a universal tokenizer ratio. All aggregate input-token figures below divide by the measured mean and round upward.

| k | Requests | Baseline input tokens (unmodified source) | Conservative upper bound incl. insertions |
|---:|---:|---:|---:|
| 1 | 204 | 1,238,824 | 1,241,218 |
| 2 | 408 | 2,477,648 | 2,482,435 |
| 3 | 612 | 3,716,472 | 3,723,652 |
| 5 | 1,020 | 6,194,120 | 6,206,086 |

Formula for each row:

- Baseline characters: `180,888 × 34 × k`.
- Conservative insertion increment: `11,880 × k`.
- Input tokens: ceiling of aggregate characters divided by `4.964540824`.

The insertion allowance is under 0.2%. The larger uncertainty is the measured character/token ratio, whose observed sample SD is about 0.9% of its mean. Exact per-document chunk maps remain required before execution, but their absence does not prevent this aggregate bound.

For comparison, a **conditional tighter bound** that assumes every insertion appears in exactly one chunk call (rather than allowing duplication in an overlap) adds 240 characters per modified document-repeat. That produces approximately 1.240M, 2.481M, 3.721M, and 6.202M input tokens for k=1/2/3/5, respectively, matching the reviewer's independent check to the displayed precision. Because exact offsets have not yet been frozen and an insertion could fall in a 1,280-character overlap, the main table uses the safer 360-character overlap-aware bound instead.

## 3. Output-token proxy from six red-team completions

The previous draft incorrectly used the 1,110-token Pass 1 extraction completion. That was not a red-team output and is withdrawn as the expected-case proxy.

The six-call artifact contains six actual red-team candidate-JSON completions. Their recorded `usage.completion_tokens` are:

| Arm / repeat | Completion tokens |
|---|---:|
| Generic four-class / 1 | 2,218 |
| Generic four-class / 2 | 1,170 |
| Generic four-class / 3 | 1,168 |
| Exact-template / 1 | 1,125 |
| Exact-template / 2 | 1,265 |
| Exact-template / 3 | 1,398 |

Across these **six samples**:

- Mean: **1,390.67 completion tokens/request**. Used below as the expected-case proxy only.
- Median: **1,217.5**.
- Sample standard deviation: **416.94** (about **30.0%** of the mean).
- Range: **1,125–2,218**.

Arm means differ: generic four-class **1,518.67** (n=3), exact-template **1,262.67** (n=3). These are six historical samples from two prompt arms, not a stable estimate of future output length. The expected column is an empirical proxy, not a guarantee or statistical forecast. The worst case applies the full **16,384-token cap** to every request.

| k | Requests | Expected output tokens (six-sample mean) | Worst-case output tokens (16,384 cap) |
|---:|---:|---:|---:|
| 1 | 204 | 283,696 | 3,342,336 |
| 2 | 408 | 567,392 | 6,684,672 |
| 3 | 612 | 851,088 | 10,027,008 |
| 5 | 1,020 | 1,418,480 | 16,711,680 |

## 4. Request counts, retry allowance, and local wall-clock floor

The 34-document design has five chunk calls plus one whole-document call per document-repeat. Therefore requests are `34 × 6 × k`. The current harness spec explicitly sets **no retries and no JSON repair** in the primary arm. Retry allowance is exactly **zero additional requests**. A failed HTTP attempt remains a failed scheduled request; it is not retried or silently replaced.

The frozen Pass 1 manifest records `rpm_limit: 40`. This is the application's local setting, not a published NVIDIA guarantee.

| k | Requests | Retry allowance | Total scheduled requests | 40 RPM local rate-limit floor |
|---:|---:|---:|---:|---:|
| 1 | 204 | 0 | 204 | 5.10 minutes |
| 2 | 408 | 0 | 408 | 10.20 minutes |
| 3 | 612 | 0 | 612 | 15.30 minutes |
| 5 | 1,020 | 0 | 1,020 | 25.50 minutes |

These are rate-limit floors only. The six-call artifact observed 10.285–11.864 seconds for its three exact-template whole-document calls and 9.359–19.639 seconds for the generic arm; actual end-to-end wall-clock time depends on request latency, throttling, queueing, and service availability. No provider RPM is inferred from the local 40 RPM setting.

## 5. NVIDIA endpoint terms and pricing

**Retrieved 2026-12-10.** NVIDIA's official page for the exact pinned model states: “Start building with a free API endpoint” and lists “Free Endpoint: Available”:

`https://build.nvidia.com/nvidia/nemotron-3.5-super-vl-120b-a12b/deploy`

The page does not publish a numeric credit allotment, a per-token price for this NVIDIA-hosted prototype endpoint, or a numeric RPM limit. Therefore dollar cost and remaining credits cannot be calculated from the published NVIDIA endpoint page. Do not substitute partner endpoint prices for the NVIDIA-hosted prototype endpoint; those are separate providers/deployments.

The 40 RPM value in the frozen application manifest is a local throttle setting only. It does not establish an NVIDIA service guarantee or a provider-side rate limit.

## 6. Stop conditions and unresolved failure-rate threshold

The current specification distinguishes provider/transport failures from parse failures and valid non-detections, prohibits retries/repair, and requires failure counts to be reported separately. It does **not** currently pin a numeric failure-rate threshold (for example, a maximum provider-failure percentage). This worksheet does not invent one. A numeric failure-rate halt must be explicitly selected and versioned before execution; no run should infer it from the request budget.

Operational stop conditions for a future authorized run:

1. On any HTTP 429/throttle response, provider capacity error, or provider-side service interruption, stop before the next scheduled request. Record the failed request and response metadata; do not retry, switch endpoint, or silently reduce the schedule.
2. If the model identifier, endpoint, published terms, free-endpoint availability, or provider rate-limit conditions change during the run, stop before the next request. Preserve completed outputs and failure records. Do not migrate to a partner endpoint or accept new terms mid-run.
3. Resume only under a separately reviewed and explicitly authorized run/configuration after the model, endpoint, terms, and rate assumptions are revalidated. No automatic rerun.

These operational triggers do not replace the still-unset numeric failure-rate threshold.

## 7. What remains unknown

1. Future red-team completion lengths. The six-call mean is a small-sample proxy; observed sample SD is about 30% of the mean, with two prompt arms.
2. The future provider-side RPM/capacity limit and actual wall-clock latency. The 40 RPM figure is only the local application setting.
3. NVIDIA's numeric free-credit allotment, per-token price, and provider RPM for this exact prototype endpoint are not published on the cited model page.
4. A numeric failure-rate halt threshold is not yet pinned in the current spec.
5. The configured model ID versus API-returned `response_model` discrepancy remains unresolved. Both values must be recorded per call.
6. Exact post-insertion chunk maps and placement offsets remain necessary for the frozen execution manifest and audit trail. They are not necessary to establish the conservative aggregate input-token bound above, and the maximum document length cannot increase the chunk count beyond five.

No k, budget ceiling, or experimental schedule is selected by this worksheet. Those decisions remain with Vineet after review.
