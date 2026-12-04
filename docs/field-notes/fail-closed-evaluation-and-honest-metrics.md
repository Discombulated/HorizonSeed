# When a pipeline failure looks like an intelligence finding

*HorizonSeed engineering field note · 5 December 2026*

A policy-analysis system can fail in a particularly dangerous way: it can stop
understanding the document and still return something that looks like a valid
answer.

A provider timeout can become an empty extraction. A malformed model response
can look like “no contradiction found.” A failed judge can become a score of
zero. A partially recovered response can be counted as a complete run. The
benchmark then measures a mixture of model behaviour and software failure,
without telling the reader which is which.

That was the engineering problem behind the latest HorizonSeed reliability
update. The objective was not to improve the model's intelligence by assertion.
It was to make execution state observable, preserve uncertainty, and stop
invalid runs from contaminating semantic evaluation.

## Start with the failure mode, not a new feature

The repair began by tracing how a document moves through the application and
how each stage's result reaches the benchmark:

1. Pass 1 extracts structured elements from document chunks.
2. Pass 2 proposes candidate contradictions and related findings.
3. The judge scores candidate quality and evidence.
4. Scenario generation turns accepted findings into structured failure paths.
5. The benchmark aggregates outcomes into evaluation metrics.

The important question at each boundary was simple: **can this stage distinguish
a valid negative result from an execution failure?**

If the answer was no, a downstream metric could be wrong even when its arithmetic
was perfectly implemented.

## What changed

### 1. Extraction failures are no longer semantic rejections

Provider exceptions and malformed or empty extraction responses are now
retained as failures. If no usable extraction exists, the run is marked as an
execution failure rather than a successful document analysis with zero findings.

This matters because “the system found nothing” and “the system could not read
the document” are different observations. They must not share a benchmark label.

### 2. Partial recovery stays partial

Pass 2 can salvage complete leading JSON objects from a truncated response.
That recovery is useful, but it cannot establish that the missing tail contained
no additional candidates.

The implementation therefore keeps the recovered objects while recording the
parse failure and marking the case partial. The benchmark runner exposes that
status rather than silently treating the case as complete.

### 3. A failed judge is not a zero-quality judgement

A provider or parse failure in the judge path previously risked being confused
with a genuine score of zero. Those outcomes have different meanings:

- A valid zero is a completed judgement that rejected the candidate.
- A failed call is an absence of a judgement.

The repair records terminal judge failures separately and prevents them from
being added to calibration as genuine zero-score examples. A successful fallback
judge clears stale batch-error metadata, so a real zero remains a real zero.

### 4. Scenario generation has an explicit output contract

Scenario generation now validates the required structure: named actors, a
non-empty timing window, a bounded causal chain, and a third-order effect.
Malformed or incomplete output is recorded as unavailable. It is not silently
omitted in a way that makes the finding appear fully specified.

### 5. The interface reports execution warnings

Pass 1, Pass 2, judge, scenario and evidence-ledger failures are surfaced in
run state and the user interface. A failed stage must not be presented as
evidence that a policy document contains no meaningful contradiction.

### 6. The evaluator refuses to turn incomplete runs into negatives

The evaluator now excludes failed, partial, timed-out, dry-run, missing and
unknown-status records from semantic metrics. Missing status defaults to
unknown, not success. If no cases are evaluable, metrics are null rather than
zero.

This is a small-looking rule with a large effect. A zero score says something
about completed predictions. A null score says there is no valid denominator.
Those are not interchangeable.

The evaluator also reports quote presence separately from evidence grounding.
A non-empty quote field does not prove that the quote matches the source
document. Grounding is therefore explicitly unmeasured by this metric.

### 7. Discovery and guard survival are measured at different stages

A candidate can be discovered and then rejected by a structural guard. The
update separates raw discovery recall from guarded proposal precision/recall.
It does not rename proposal-layer metrics as semantic recall or evidence recall.

This avoids claiming that a candidate was never found when it was actually
found and rejected later. It also avoids claiming semantic correctness from a
structural proposal test.

### 8. Evidence-ledger corruption is not silently repaired by destruction

A corrupt ledger now raises an error and is preserved rather than being
silently reset. In-process concurrent appends are serialized. The UI surfaces
ledger failures so an unavailable evidence record is not mistaken for a clean
evidence history.

## How the work was validated

The selected public offline regression suite passed **322 tests** in 6.20
seconds on Ubuntu with CPython 3.12.16 at commit
`299a92725a5d83643b062a2fb9bb6e692701fa53`.

The tests use stubbed model responses. They exercise the failure paths and
regression behaviour described above; they do not call the live NVIDIA
provider. This result is evidence that the selected offline tests pass, not
evidence of live semantic performance.

The repair is intentionally bounded. It does not demonstrate:

- recovery of the six previously missed raw-document findings;
- a fresh independently adjudicated raw-document benchmark;
- end-to-end live NVIDIA-provider performance;
- PDF ingestion or optional embedding behaviour;
- production deployment readiness or independent security certification.

Historical benchmark configurations also remain separate. In particular, a
perfect replay result on saved abstracted claim pairs is not a substitute for
fresh discovery from raw policy documents. See the repository's
[ evaluation methodology ](../EVALUATION.md) and [validation record](../VALIDATION.md).

## Why this matters for HorizonSeed

HorizonSeed is intended to identify where a policy document's own commitments,
instruments, dependencies and constraints become mutually incompatible. That
mission depends on distinguishing a real structural contradiction from a
failure to execute the analysis.

The latest work does not make HorizonSeed smarter by declaration. It makes the
system more honest about what it did, what it could not do, and what the
available evidence can support.

That is a prerequisite for credible intelligence tooling. If the pipeline
cannot tell the difference between “no finding” and “no analysis,” no amount
of confident prose or benchmark formatting will rescue the result.

## Review status

This work is on the draft pull request
[Fail closed on pipeline failures and preserve evaluation integrity](https://github.com/Discombulated/HorizonSeed/pull/1).
It has not been merged into `main`. Live-provider and raw-document validation
remain separate next steps, with credentials supplied only through a protected
secret mechanism and revoked after the authorized run.
