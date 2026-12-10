# HorizonSeed

HorizonSeed is an experimental policy-text analysis system combining LLM
discovery with deterministic numeric, relation, evidence and signal gates.
It proposes contradictions, delivery risks and external critiques. Its current
independently adjudicated raw-document result is poor: **0 TP, 6 FN, 4 FP**.
It is not production-ready.

> **Latest engineering update (2026-12-05):** the review branch now includes a
> bounded reliability and evaluation-integrity repair. The selected public
> offline regression suite passes **322 tests** on Ubuntu / CPython 3.12.16.
> This verifies the tested failure-handling paths with stubbed model responses;
> it does **not** establish live-provider performance, raw-document recall,
> semantic accuracy or production readiness. See the
> [engineering field note](docs/field-notes/fail-closed-evaluation-and-honest-metrics.md)
> and [validation record](docs/VALIDATION.md).

This is a curated source derivative prepared for GitHub review. It has a fresh
history and excludes the private development history, source documents and raw
evaluation evidence. It is not a historical release snapshot.

## Start here

The useful engineering story is a measured failure followed by localized,
regression-tested repairs, not a successful document-understanding benchmark.
For a short technical review:

- Read the evaluation below before interpreting test counts or replay scores.
- Read the [latest reliability field note](docs/field-notes/fail-closed-evaluation-and-honest-metrics.md)
  for the failure modes, repair decisions and validation boundaries.
- Inspect [numeric-role parsing](numeric_roles.py),
  [typed relation gates](relation_first_gate.py) and
  [signal evidence contracts](signal_proposals.py) for the deterministic checks.
- Inspect [discovery tracing](discovery_trace.py),
  [state isolation](state_store.py) and
  [benchmark deadlines](benchmark_deadline.py) for diagnosis and run control.
- Run the selected offline tests, then compare the
  [synthetic scorer examples](examples/README.md) with the
  [validation limits](docs/VALIDATION.md).

These are implemented mechanisms with selected regression coverage. They do
not establish recovered recall, general semantic accuracy or deployment readiness.

## What the evidence says

The available evidence is mixed. Historical replay results, raw-document
evaluation, later offline repairs and the NDS live-pipeline runs measure
different things. They should not be collapsed into a single accuracy claim.

| Evaluation | Scope | Recorded result |
| --- | --- | --- |
| V4.2.1 | Replay of saved predictions against 80 abstracted claim-pair cases | TP 24, FN 0, FP 0, TN 56; precision/recall/F1 1.0 |
| V4.3-R1 | Independently adjudicated raw-document evaluation; 3/3 cases completed | **TP 0, FN 6, FP 4; precision 0.0, recall 0.0, F1 0.0** |
| V4.3-R2 attempt (2026-10-02) | All 26 API attempts returned HTTP 403; no usable model responses | **Not semantically evaluable; no valid recall result** |
| NDS Run #26 | Live analysis of the National Defense Strategy PDF; 47 candidate cards | 2 final findings: one part-whole false positive and one weak burden-sharing hypothesis |
| NDS Run #27 | Same canonical extracted-text source; 41 candidate cards | **0 final findings**; this is an observed output, not proof that the document contains no contradictions |

V4.2.1 measures claim-pair replay, **not real-document recall** and not a fresh
evaluation of this engine. Its historical producing source revision remains
unverified. The R1 cases completed operationally; their semantic result must
not be explained away as an infrastructure failure.

The NDS runs are engineering observations, not a scored benchmark. The two
Run #26 findings were not established as true positives; Run #27's zero
findings do not establish a true-negative result or reliable absence detection.
The runs also differed in application revision and pipeline execution, so the
difference between their outputs is not, by itself, a controlled measure of
model or system improvement. Both used the same canonical legacy Poppler text
extracted from the NDS PDF; that text has known layout limitations, including
caption interleaving. The results do not establish performance on arbitrary
policy documents.

Phase 3A/B subsequently reproduced and repaired four demonstrated R1
false-positive construction paths **offline**, with nearby valid numeric,
delivery-risk and external-critique fixtures surviving. The repairs reject
non-quantity numbers and overlapping/duplicate source assertions, retain
category scope, and make invalid signal evidence terminal. Optional discovery
tracing records more of the candidate and decision path. These are regression
results, not evidence of improved live-document precision.

Later canonical development localized candidates for all six R1 misses. Those
candidates survived offline pipeline tests with stubbed model responses while
the four saved FP paths remained rejected. That later recall work is not part of
this public source derivative and does not establish live recall improvement.

**R2 was attempted on 2026-10-02, but all 26 calls failed with HTTP 403.** Every
case ended before discovery with no Pass-1 results. Its generated
`0 TP / 6 FN / 0 FP` score is not a valid semantic result. Live recovery of
the six misses remains unverified. A subsequent private canonical repair makes
runtime validity fail closed before scoring; it is not included in this public
source. Its initial bounded endpoint preflight stopped after one HTTP 403
response. After credential replacement, a fresh synthetic preflight returned
usable HTTP 200 responses from both configured models. The private
deterministic suite recorded **401 passed, zero failed** after two stale
wording assertions were corrected; no production thresholds changed. This is
endpoint-access and offline regression evidence, not a live recall result. No
fresh live evaluation has run. The public synthetic tests do not reproduce the
private corpus replay.

A later, separately authorized Pass 1 capture successfully extracted and froze
a new context using the current source configuration. It is a new
configuration, not a reproduction of Run #27's original context. It involved
one model request and no Pass 2 calls. It is provenance and extraction evidence
only, not a new NDS benchmark result or evidence of finding accuracy.

[Evaluation methodology](docs/EVALUATION.md), [aggregate metrics](docs/aggregate_metrics.json)
and [validation record](docs/VALIDATION.md) separate these claims and their limits.

## Reliability and evaluation-integrity repair

The current review branch addresses a different class of failure: execution
errors must not masquerade as semantic negatives, and incomplete runs must not
enter semantic benchmark denominators as if they completed normally.

- Pass 1 extraction failures, malformed responses and empty unusable output are
  recorded as execution failures.
- Pass 2 provider and parse failures are retained. Salvaged leading objects are
  usable but the case is marked partial because the response tail may contain
  missed findings.
- Judge transport/parse failures are separated from scores and excluded from
  calibration as genuine zero-score observations.
- Scenario output is checked against its declared structure; failed generation
  is shown as unavailable rather than silently disappearing.
- The evaluator excludes failed, partial, timed-out, dry-run, missing and
  unknown-status records from semantic metrics. An empty evaluable set produces
  null metrics, not a misleading zero.
- Quote presence is not described as source grounding. Grounding remains
  unmeasured by this evaluator.
- Targeted evaluation separates raw discovery from survival through structural
  guards. It does not label proposal-layer recall as semantic or evidence recall.
- Corrupt evidence ledgers are preserved and reported rather than silently
  reset; in-process concurrent appends are serialized.
- The interface surfaces execution warnings so “no finding” is not inferred
  from a failed stage.

The selected public CI run passed **322 tests** in 6.20 seconds on Ubuntu /
CPython 3.12.16 at commit
`299a92725a5d83643b062a2fb9bb6e692701fa53`. This is offline regression
evidence, not a live NVIDIA-provider run or a fresh raw-document benchmark.
The PR is still a draft and has not changed `main`.

## Implemented system

The Streamlit application extracts document elements, proposes findings through
LLM and numeric/lexical/entity/signal paths, checks typed claim relationships and
source evidence, then judges, scores, deduplicates and finalizes cards. Evidence
records, isolated benchmark state, subprocess deadlines and optional discovery
traces support diagnosis. These mechanisms do not establish semantic correctness.

The flat module layout is retained to minimize publication-only code changes.
Core engine modules, prompts, model identifiers, thresholds and signal lexicon
are preserved from the selected private source bytes. Portable evaluation paths
and selected test fixtures are documented in [CHANGES](docs/CHANGES.md).

## Development disclosure

HorizonSeed was developed with extensive AI assistance, including coding agents
used to generate, modify, debug and test substantial portions of the code. The
project owner directed the problem formulation, architecture, evaluation design,
experimental protocol, debugging priorities, adjudication process, validation
and iteration. That account does not imply manual authorship of every line or
a measured human-versus-AI authorship percentage. This derivative and its release
documentation were also prepared with a coding agent. Review this repository as
an AI-assisted engineering and evaluation project, not evidence that every line
was written manually.

## Local setup and offline checks

Use a separate Python environment. The verification platform, exact observed
dependencies and limits are recorded in [VALIDATION](docs/VALIDATION.md).
Requirements list actual direct imports; they are not a locked environment or a
promise of compatibility with future versions or other platforms.

```console
python -m venv .venv
```

Activate that environment using your shell's normal command, then:

```console
python -m pip install -r requirements-test.txt
python tools/run_offline_tests.py
```

The wrapper blocks ordinary Python socket connections, strips provider keys
from test subprocesses, disables optional embedding downloads, and runs only
the selected public tests. It is not an operating-system network sandbox.
Tests use stubs for model responses. See [synthetic examples](examples/README.md)
for a small scorer demonstration that requires no model or source corpus.

Full archived replay and R1 rescoring require private, independently obtained,
hash-verified inputs; those checks cannot be reproduced from this tree alone.
The retained archive/prospective threshold files are historical policies, not
claims that this candidate meets their semantic targets.

## Live application and data

`python -m streamlit run app.py` starts the application. Analysis requires a
valid `NVIDIA_API_KEY` supplied locally, provider access and network connectivity.
The client uses the OpenAI Python SDK with the configured NVIDIA-compatible
endpoint. Provider availability, live analysis and costs have not been verified
for this candidate. Do not paste credentials into source, chat or command-line
arguments. Use a short-lived secret in a protected environment or secret store,
and revoke it after the test.

PDF ingestion optionally needs PyMuPDF. Semantic deduplication optionally needs
sentence-transformers and the configured `all-MiniLM-L6-v2` model; its weights
are unpinned and initialization may download them. Neither optional feature is
part of the verified offline environment. Review optional dependency/model terms
before installing them. Failure to initialize embeddings changes the available
deduplication path.

Live analysis sends text and evidence to the configured provider. Runtime memory,
ledgers, calibration and traces can retain document contents. See
[SECURITY](SECURITY.md) before handling data and [configuration](docs/CONFIGURATION.md)
for external evaluation inputs.

## Provenance and license

[The file manifest](provenance/manifest.json) records source identities,
derivative hashes and transformation notes. Hashes establish byte identity,
not correctness, ownership or historical producer identity. Source-registry
guidance is in [PROVENANCE](docs/PROVENANCE.md).

## License and permitted use

**Source available for evaluation.** No project-wide license is granted, and
this repository does not authorize reuse, modification, redistribution or
incorporation of the code into another product. It is not open source. Any
broader use requires a separate written license from the relevant rights
holders. Third-party dependencies and assets remain subject to their own terms.
See the [license decision](LICENSE_DECISION.md).
