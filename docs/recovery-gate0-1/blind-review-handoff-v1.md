# Blind review handoff

Gate 1 remains open. The source selection is pinned in `blind-sample-selection-v1.json`. No engine output has been generated for this sample. Model review and founder adjudication remain pending.

## Source preparation

Download the two original PDFs from the URLs in the selection record and verify their byte lengths and SHA-256 hashes. Check item-specific notices and third-party rights before sharing. The Education report states that information is public domain unless specifically noted. The Interior policy has third-party exceptions. Exclude restricted material from external transmission and record any resulting eligibility issue. Do not replace a source after viewing engine results.

## Model-assisted review

Give Claude each original PDF and its title, publisher, URL and hash, with the instructions in `blind-review-prompt-v1.md`. Keep the selection record, engine output, candidates, prior analyses and reference decisions out of the model conversation. Use an approved account without incurring unapproved charges. Preserve the exact prompt, model name and version as displayed, raw responses, timestamps and hashes. Record an unavailable version as unknown. Retain all batches and page coverage.

## Founder adjudication

Inspect the original pages alongside the model interpretation. For each comparison, record its document and source coordinates, statement IDs, values, units, period, definition, scope, denominator, qualifiers, relationship and expected result. Record the model interpretation, founder decision, rationale, reviewer and timestamp. Mark unresolved cases indeterminate. Use `blind-adjudication-template-v1.json` as a blank record and retain the actual reference and raw responses separately.

Confirm at least two unrelated permitted documents and at least 30 distinct adjudicable comparisons. If the sample is insufficient, record an inconclusive result without claiming a pass. This is model-assisted review with founder adjudication. Record any independent human review separately.

## Lock and evaluation

Hash the completed reference and record its lock time before generating or viewing engine output. Record that the founder had not seen the predictions. Restrict reference access during the run. Freeze and hash the engine output, then score against the locked reference using `intelligence-blind-protocol-v1.md`. Report per-document and pooled denominators, precision, recall, coverage, false-candidate rate, abstentions and workload. Separate text-layer and OCR results, and table and cross-page results. Missing denominators and unresolved review prevent a pass. Preserve failed runs. Any repair after unblinding requires a new protocol version and fresh sample.
