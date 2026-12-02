# When a perfect benchmark score is not evidence of a working system

*HorizonSeed field note · 3 December 2026*

A benchmark can tell you that a system performed well on a test. It cannot, by itself, tell you that the test measured the problem you actually care about.

That distinction became concrete during the development of HorizonSeed, an experimental policy-text analysis system.

## Two evaluations, two very different stories

An earlier replay evaluation (V4.2.1) compared saved predictions against 80 abstracted claim-pair cases. It recorded 24 true positives, no false positives, and no false negatives. On that replay set, precision, recall and F1 were all 1.0.

That result looked excellent. It was also narrower than the product question.

The later V4.3-R1 evaluation used independently adjudicated raw-document cases. Three cases completed. The recorded result was 0 true positives, 6 false negatives and 4 false positives: precision 0.0, recall 0.0 and F1 0.0.

Those results are not contradictory. They measure different things. The replay set tested whether saved predictions matched an abstracted set of claim pairs. The raw-document evaluation tested whether the system could discover and correctly identify findings from documents. Success at the first task did not establish success at the second.

A further V4.3-R2 attempt on 2 October 2026 produced no usable model responses because all 26 API attempts returned HTTP 403. That run is not a semantic evaluation. A failed request cannot be counted as evidence that the model found nothing, or that it found everything.

## The uncomfortable lesson

There are at least three separate questions in an evaluation:

1. **Did the run execute?** Were inputs processed and outputs produced?
2. **Did the system solve the test?** Were findings correct against an independent reference?
3. **Did the test represent the real task?** Does the evaluation resemble the conditions under which someone would rely on the system?

Passing one question does not answer the next.

This is especially important for systems that analyse policy, regulation or strategy. A plausible-sounding contradiction is not necessarily a contradiction. A number appearing in a sentence is not necessarily a target. Two statements that sound inconsistent may apply to different populations, time periods or jurisdictions. And a missing finding may matter more than a beautifully formatted report.

## What we changed, and what we have not proved

The repository records offline, regression-tested repairs to four false-positive construction paths observed in R1. These include rejecting non-quantity numbers, handling overlapping or duplicate source assertions, retaining category scope, and making invalid signal evidence terminal.

Later private development also localized candidates for the six R1 misses and exercised those paths with stubbed model responses. That is useful debugging evidence. It is not proof of improved live recall on real documents.

The attempted R2 run did not produce a valid semantic result. A subsequent endpoint preflight established that configured model endpoints could return HTTP 200 after credential replacement, and the private deterministic suite passed 401 tests. Those facts establish endpoint access and offline regression behaviour, not real-document accuracy. No fresh live recall evaluation has been completed.

The honest status is therefore simple: HorizonSeed remains experimental and is not production-ready.

## A better evaluation habit

For any AI system that makes analytical claims, keep these records separate:

- **Operational validity:** input coverage, failures, timeouts and provider errors.
- **Semantic validity:** independently adjudicated true positives, false positives and false negatives.
- **Task validity:** whether the cases and documents resemble the actual use environment.
- **Reproducibility:** exact source revision, inputs, prompts, model configuration and evaluation procedure.
- **Limitations:** what the test cannot establish.

A single headline score hides too much. A useful benchmark should make it harder, not easier, to overstate what a system can do.

## Why this matters for HorizonSeed

HorizonSeed is intended to investigate where a structured policy document's own commitments, instruments, constraints and delivery mechanisms may fail to fit together. That is a difficult discovery task. It needs evidence that can be inspected, alternatives that can be considered, and uncertainty that is visible.

The first responsibility is not to sound intelligent. It is to be falsifiable.

The repository and evaluation notes are public for technical review:

- [HorizonSeed source repository](https://github.com/Discombulated/HorizonSeed)
- [Evaluation methodology](../docs/EVALUATION.md)
- [Validation record](../docs/VALIDATION.md)

*This note describes recorded project evidence and explicitly separates measured results from hypotheses and unverified improvements. HorizonSeed is an AI-assisted experimental project; it is not presented as a validated commercial product.*
