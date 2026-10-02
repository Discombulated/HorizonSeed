# Evaluation scope and limitations

V4.2.1 stores 80 abstracted claim-pair cases and saved predictions: TP 24, FP 0,
FN 0, TN 56 and precision/recall/F1 1.0. The archive contains real-policy negative
controls, controlled synthetic cases and source-anchored mutations. It is not
natural whole-document discovery gold. Replaying those saved predictions does
not run the current engine. Historical source identity, exact CLI configuration
and provider model revisions were not established.

V4.3-R1 completed all three independently adjudicated, scored raw-document cases.
It produced TP 0, FN 6 and FP 4, with precision/recall/F1 all 0.0. Operational
completion and semantic correctness are distinct. A fourth corpus record was a
non-scorable stress document and is not included in the three-case result.

The finding-level scorer uses greedy token-overlap matching against adjudicated
spans, with a 0.5 matching threshold and generated descriptions among its evidence
fields. A match is therefore not proof of strict support by two source claims.
The older case-level scorer reduces each case to a keep/reject decision. Its
non-empty quote metric measures quote presence, not semantic grounding. Both
implementations are retained; their matching rules and thresholds are unchanged.

The gold was described in the saved protocol as independently adjudicated before
pilot-output review. Release preparation checks stored artifact identity and
aggregate arithmetic; it does not constitute new independent adjudication.

Phase 3A/B rejected four known false-positive construction paths in offline
replay: two numeric constructions using non-quantities/overlapping source and
two delivery signals bypassing their class-specific evidence requirements.
Nearby valid fixtures survived. The heuristic role taxonomy is not a perfect
bibliographic parser, and remaining candidates were not newly adjudicated.
That phase neither attempted nor established recovery of the six false negatives.

Later canonical recall repair localized six candidates and preserved their final
survival in offline tests with stubbed model responses, while retaining rejection
of the four saved FP paths. The canonical deterministic suite recorded 369 passes
and the same two pre-existing wording assertion failures. These later source
changes are not yet included in this public derivative.

An authorized R2 was attempted on 2026-10-02. All 26 API attempts returned HTTP
403, with no usable model responses; every case ended at `no_pass1_results`
before signal discovery. The runner incorrectly classified operational completion
as success and generated `0 TP / 6 FN / 0 FP`. That score is not semantically
evaluable and does not test the recall hypothesis. Raw outputs remain preserved
with an explicit invalidity qualification. No live recall improvement has been
established.

Subsequent private canonical runtime checks refuse invalid or partial execution
before scoring and abort on endpoint authorization failures. Their offline suite
recorded 399 passes and the same two pre-existing failures. These checks are not
included in this public derivative. The initial bounded synthetic endpoint
preflight stopped after its first request returned HTTP 403.

The two stale private assertions were subsequently changed from `5% tolerance`
to `4% tolerance`, with production thresholds unchanged; the deterministic suite
then recorded **401 passed, zero failed**. After credential replacement, a fresh
bounded synthetic preflight returned usable HTTP 200 responses from the unchanged
extraction and primary judge models (two requests, no SDK retries). No fresh live
evaluation followed. The preflight establishes only small-request endpoint access
at that time, not full-document runtime feasibility or semantic recall. Another
live evaluation still requires explicit authorization and fresh isolated state.

Historical repair verification recorded 209 focused passes and a broader
324-passed/2-failed run. Both failures were stale `5% tolerance` explanation
expectations; the saved pre-change and current gate returned the same 4% rejection.
The derivative corrects these expectations as separate maintenance, with no
threshold change. Current public test counts describe a different, selected suite.

Canonical corpora, gold excerpts, archived predictions and raw traces remain
private. Aggregate facts and source hashes appear in `aggregate_metrics.json`;
hashes support identity but are not a substitute for access to the evidence.
Public examples contain invented text and manually authored scorer inputs.
Their output is a software demonstration and must never be presented as live
model accuracy or as recovery of an R1 miss.
