# Run #27 v2.6 budget worksheet (draft, arithmetic only)

**Status:** draft worksheet; no ceiling selected. This is not an authorization to create fixtures, freeze a schedule, dispatch a workflow, or make model calls.  
**Model/configuration under discussion:** `nvidia/nemotron-3.5-super-vl-120b-a12b`; configured model and response-reported model must be logged separately on every request.

## 1. Frozen prompt overhead and character counts

Source document length: **63,020 characters** (canonical legacy Poppler text).

The frozen Pass 1 `context.json` contains the exact rendered prompt. Its rendered prompt is **71,308 characters**. Using the requested convention that the canonical document is the document-text component:

`template+context overhead = 71,308 - 63,020 = 8,288 characters per call`.

This is a measured length from the frozen rendered prompt, not a 4-characters-per-token proxy. It is being used as the requested common overhead convention for both call types; it does not assert that the Pass 1 prompt and the future red-team prompt have identical wording.

For the unmodified canonical document, the frozen geometry gives starts at 0, 14,720, 29,440, 44,160, and 58,880, with a 16,000-character cap and 1,280 overlap. The resulting five chunk text lengths are 16,000, 16,000, 16,000, 16,000, and 4,140.

| Call type | Document characters | Overhead characters | Prompt characters |
|---|---:|---:|---:|
| Chunk 0 | 16,000 | 8,288 | 24,288 |
| Chunk 1 | 16,000 | 8,288 | 24,288 |
| Chunk 2 | 16,000 | 8,288 | 24,288 |
| Chunk 3 | 16,000 | 8,288 | 24,288 |
| Chunk 4 | 4,140 | 8,288 | 12,428 |
| Whole document | 63,020 | 8,288 | 71,308 |

These are the **unmodified-source reference lengths**, not the final 34 post-insertion chunk maps. Every modified document must have its own recomputed map. No frozen seeded placement preview or 30 plant offsets had been generated in the prior audit record. C1 now has its Option 1 offset from PR #30, but C2 and C3 control offsets have not been generated. Consequently, the requested 34-document set is not yet fully instantiated, and exact post-insertion maps for the 30 plants plus C2/C3 do not exist to calculate from. The modified-document per-chunk character lengths are **not computed**. Do not substitute these baseline lengths for the required 34 maps.

## 2. Measured characters-per-token calibration

Source: six-call comparison artifact `horizonseed-run27-six-call-comparison-47665098336`, artifact ID `15993653732`, SHA-256 `3f3d06a2fdc17c7e855f4b2cb879d79ed4aa317f44bda1b072090decb62c2f52`.

The six observed ratios are computed from each call's recorded `prompt_chars / usage.prompt_tokens`:

| Arm / repeat | Prompt characters | Input tokens | Characters per token |
|---|---:|---:|---:|
| Generic / 1 | 64,546 | 12,895 | 5.0055 |
| Generic / 2 | 64,546 | 12,895 | 5.0055 |
| Generic / 3 | 64,546 | 12,895 | 5.0055 |
| Exact-template / 1 | 75,183 | 15,270 | 4.9236 |
| Exact-template / 2 | 75,183 | 15,270 | 4.9236 |
| Exact-template / 3 | 75,183 | 15,270 | 4.9236 |

- Six-call arithmetic mean: **4.96454 characters/token**.
- Sample standard deviation: **0.04488 characters/token**.
- Observed range: **4.92358–5.00551 characters/token**.
- The two prompt families form two distinct clusters. The range and sample SD describe these six observations; they are not a confidence interval and do not establish a tokenizer-independent conversion constant.

All token projections below use the six-call mean, **4.96454 characters/token**, and round aggregate input tokens upward.

## 3. Request counts and output-token scenarios

The planned document count remains 34: 30 provisional plant documents, three controls, and one untouched baseline. Each document has five chunk requests plus one whole-document request, subject to the required post-insertion verification that no document exceeds five chunks.

The spec explicitly prohibits retries, repair requests, hidden SDK retries, and cap resets. Thus the retry allowance is **zero additional requests**. Every failed HTTP attempt still consumes its scheduled request slot; there is no retry multiplier.

| Repeats (k) | Base requests | Retry allowance | Total scheduled requests | Expected output tokens* | Worst-case output tokens (16,384 cap) |
|---:|---:|---:|---:|---:|---:|
| 1 | 204 | 0 | 204 | 226,440 | 3,342,336 |
| 2 | 408 | 0 | 408 | 452,880 | 6,684,672 |
| 3 | 612 | 0 | 612 | 679,320 | 10,027,008 |
| 5 | 1,020 | 0 | 1,020 | 1,132,200 | 16,711,680 |

*Expected output is an **assumption only**: 1,110 output tokens per request, using the observed Pass 1 completion as a sanity point. It is not a measured red-team output distribution and is not a forecast. The worst case applies the full 16,384-token request cap to every request.

## 4. Input-token arithmetic: reference floor, not final total

For the unmodified source, total prompt characters across five chunk calls and one whole-document call are:

`(24,288 × 4) + 12,428 + 71,308 = 180,888 characters per document-repeat`.

At the six-call mean ratio this is **36,436 input tokens per document-repeat** (rounded upward). Multiplying by 34 documents and k repeats gives this baseline-source reference:

| Repeats (k) | Input tokens at unmodified-source reference lengths |
|---:|---:|
| 1 | 1,238,824 |
| 2 | 2,477,648 |
| 3 | 3,716,472 |
| 5 | 6,194,120 |

These are **not the final experiment input-token totals**. They omit the additional characters inserted into the 33 modified documents and do not replace the 34 post-insertion chunk maps. The exact totals require a generated and frozen seeded placement preview, exact insertion strings and offsets for every plant/control, C2/C3 control offsets, and a deterministic post-insertion chunk-map calculation for each document. The final worksheet must sum the measured prompt characters from those maps and divide by the same measured six-call ratio. Until those prerequisites exist and are independently reproduced, the table above is only a baseline reference floor.

## 5. Endpoint pricing, credits, and rate limit

Retrieval date: **2026-12-10**.

NVIDIA's official model page lists a **free prototype endpoint** for `nvidia/nemotron-3.5-super-vl-120b-a12b` at `https://build.nvidia.com/nvidia/nemotron-3.5-super-vl-120b-a12b/deploy`. The official page does not publish a numeric free-credit allotment, a per-token price for this prototype endpoint, or an RPM limit. No authoritative NVIDIA price/credit figure for this exact prototype endpoint was found; therefore monetary cost and remaining credits are **not computable from published terms**.

The frozen Pass 1 manifest records `rpm_limit: 40`. This is the application's declared local request-rate setting, **not evidence that NVIDIA guarantees 40 RPM**. At that configured rate, the rate-limit-only minimum elapsed time is:

| Repeats (k) | Requests | 40 RPM rate-limit floor |
|---:|---:|---:|
| 1 | 204 | 5.10 minutes |
| 2 | 408 | 10.20 minutes |
| 3 | 612 | 15.30 minutes |
| 5 | 1,020 | 25.50 minutes |

These are theoretical rate-limit floors only. The six-call artifact observed 9.359–19.639 seconds per request across its two prompt families; actual sequential wall-clock time will be longer than the RPM floor and cannot be reliably projected for the new chunk prompts from six observations. NVIDIA's public prototype page does not state a provider RPM limit.

NVIDIA's page also lists paid partner deployments, but those are separate providers and their rates are not used here as the price of the NVIDIA prototype endpoint.

## 6. What remains unknown / not certified

1. No frozen 30-placement seeded preview or plant offsets had been generated in the prior audit record; C2/C3 control offsets also remain ungenerated. Consequently the 34-document set is not yet fully instantiated, and exact per-chunk prompt character counts and final aggregate input tokens remain uncomputed.
2. Whether all 34 post-insertion documents retain exactly five chunks must be verified. The harness specification says to halt and amend the matrix if any document exceeds five.
3. Actual red-team output-token distribution is unknown. 1,110/request is an explicit assumption only; 16,384/request is the requested worst-case cap.
4. NVIDIA's public prototype terms do not disclose a numeric credit allotment, per-token price, or provider RPM limit for this endpoint. The 40 RPM figure is the local app setting only.
5. The configured model ID versus API response-reported `response_model` discrepancy remains unresolved. Both values must be recorded on every request.
6. A reliable wall-clock forecast is unknown. The 40 RPM table is only the local rate-limit floor; actual request latency and provider throttling/capacity are unknown.

No k, budget ceiling, or experimental schedule is selected by this worksheet. Those decisions remain with Vineet after review.
