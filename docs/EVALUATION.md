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
The phase neither attempted nor established recovery of the six false negatives.
There is no R2/live rerun or updated semantic score.

Historical repair verification recorded 209 focused passes and a broader
324-passed/2-failed run. Both failures were stale `5% tolerance` explanation
expectations; the saved pre-change and current gate returned the same 4% rejection.
A two-assertion correction is verified locally and reserved for the next
maintenance commit, with no threshold change. This baseline retains the stale expectations. Current public test counts describe a different, selected suite.

Canonical corpora, gold excerpts, archived predictions and raw traces remain
private. Aggregate facts and source hashes appear in `aggregate_metrics.json`;
hashes support identity but are not a substitute for access to the evidence.
Public examples contain invented text and manually authored scorer inputs.
Their output is a software demonstration and must never be presented as live
model accuracy or as recovery of an R1 miss.
