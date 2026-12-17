# Fresh offline labelled validation — results (single pre-registered run)

Run: 2026-12-17T11:52:31.497559+00:00 · seed 1357911 · protocol sha256 `a2a7911e9658e324…` · fixtures sha256 `63484fe7229f59cd…` · labels sha256 `c61207a9f347d025…`

Local, offline, **no model calls**. IR2023 not used. Thresholds were pre-registered in PROTOCOL.md (hashed before fixture generation, labelling, or any run on fresh material) and are unchanged. This single run is the headline; no engine code was edited in this task, so there is no post-fix number and no in-sample claim. Engine file hashes at run match PROTOCOL.md: False. Every rate shows its denominator.

Context from other tracks (provided to this task, not re-measured here, not comparable to any number below): the old `validation/` set's headline is its pre-fix run (10/12 thresholds); its post-fix 12/12 is in-sample on the same fixtures. A Stage 1 fixture model run (50043976157) was reported as G1 18/18, G2 9/9, cap 180/200. Pilot rev1 G3 was 6.06% against a ≤5% gate — a fail, stated plainly. No number in this file may be quoted against pilot gates (M0/G3/G4/G5).

## Pre-registered thresholds

| Metric | Result | Threshold | Pass |
|---|---|---|---|
| extractor quote validity, fixture docs (by construction) | 1.000 (1348/1348) | >= 0.95 | PASS |
| plant extraction, both members, all planted pairs | 0.833 (40/48) | >= 0.75 | PASS |
| pairing recall@10 conditional on both extracted | 0.400 (16/40) | >= 0.60 | FAIL |
| pairing recall@50 conditional on both extracted | 0.400 (16/40) | >= 0.70 | FAIL |
| candidates/doc, mean selected pairs, all fixture docs | 0.68 (30/44) | <= 6.0 | PASS |
| verification precision (planted + controls) | 0.615 (16/26) | >= 0.60 | PASS |
| verification recall, end-to-end vs planted pairs | 0.333 (16/48) | >= 0.50 | FAIL |
| clean control docs with >=1 verified candidate (count) | 2 (2/12) | <= 3 | PASS |
| ranking precision@1 (pooled) | 0.667 (16/24) | >= 0.50 | PASS |
| ranking precision@3 (pooled) | 0.615 (16/26) | >= 0.50 | PASS |
| pipeline end-to-end findings recall@10 (default max_findings) | 0.333 (16/48) | >= 0.50 | FAIL |
| NDS verified candidates per 100 deduped claims (burden only) | 0.00 per 100 (0/148 claims) | <= 10 | PASS |
| classification accuracy, all labelled sentences | 0.792 (57/72) | >= 0.65 | PASS |
| classification recall, constraint kind | 0.714 (5/7) | >= 0.60 | PASS |

**10/14 thresholds met** on the fresh set. Failures are findings; thresholds, fixtures and labels were not revised after the run.

## 1. Extractor quote validity (by construction)

Fixture docs: 100.0% (1348/1348) valid of 1348 selected sentence occurrences; failure flags {'unsupported': 0, 'ambiguous': 0, 'over_length': 0, 'non_contiguous': 0}. NDS: 100.0% (166/166) of 166; failure flags {'unsupported': 0, 'ambiguous': 0, 'over_length': 0, 'non_contiguous': 0}. The extractor copies source sentences, so this is plumbing validation only — not extraction quality, not a model result, not a pilot gate.

Duplicate claims from overlapping chunks (harness and pipeline deduplicate by (doc_id, start, end) before pairing): 69 across fixture docs, 18 in NDS (166 raw → 148 deduped).

## 2. Plant extraction recall (cross-chunk planted pairs)

Members extracted: 91.7% (88/96). Both members: 83.3% (40/48); by background real_nds 91.7% (22/24), synthetic 75.0% (18/24); by topic stratum in_vocab 79.2% (19/24), novel 87.5% (21/24). Every planted pair sits across a chunk boundary (no single chunk contains both members; asserted in the generator). The per-chunk 12-quote extractor cap counts against recall.

## 3. Pairing candidate recall@k and candidates/doc

| k | recall@k end-to-end | recall@k conditional on both extracted |
|---|---|---|
| 1 | 33.3% (16/48) | 40.0% (16/40) |
| 3 | 33.3% (16/48) | 40.0% (16/40) |
| 5 | 33.3% (16/48) | 40.0% (16/40) |
| 10 | 33.3% (16/48) | 40.0% (16/40) |
| 50 | 33.3% (16/48) | 40.0% (16/40) |

Selected pairs/doc (all): mean 0.68, median 1.0, max 2 (30 pairs / 44 docs).
Selected pairs/doc (planted): mean 0.78, median 1.0, max 2 (25 pairs / 32 docs).
Selected pairs/doc (control): mean 0.42, median 0.0, max 1 (5 pairs / 12 docs).

Recall@k is post-greedy (one pair per claim); the underlying scored list is not exposed by the engine.

## 4. Verification precision/recall, controls, direct-verify diagnostic

Precision 61.5% (16/26); recall 33.3% (16/48); TP 16, FP 10, FN 32. Verified label split: {'conditional': 21, 'demonstrated': 5}.

| Planted type | Planted | Both extracted | Paired@50 | Verified TP |
|---|---|---|---|---|
| commitment_vs_commitment | 8 | 7 | 2 | 2 |
| commitment_vs_constraint | 8 | 8 | 4 | 4 |
| dependency | 8 | 5 | 0 | 0 |
| instrument_vs_constraint | 8 | 7 | 3 | 3 |
| numeric_quantitative | 8 | 6 | 5 | 5 |
| target_vs_constraint_timeline | 8 | 7 | 2 | 2 |

| Topic stratum | Planted | Both extracted | Paired@50 | Verified TP |
|---|---|---|---|---|
| in_vocab | 24 | 19 | 13 | 13 |
| novel | 24 | 21 | 3 | 3 |

Clean controls: 16.7% (2/12) control docs contain ≥1 verified candidate; the control pair itself verified in 16.7% (2/12) of control pairs.

Direct verify_pair on gold pairs with both members extracted (constructed pair dict, score=0, shared specific topics; diagnostic separating verification from pairing): sensitivity on planted 77.5% (31/40), labels {'conditional': 26, 'unsupported': 9, 'demonstrated': 5}; specificity on controls 45.5% (5/11), labels {'unsupported': 5, 'conditional': 6} (11 control pairs both extracted).

Control pairs that direct verification labels as candidates (verification-rule failures, independent of pairing):

- `fresh-control-03` (feasible_timeline, topic munitions, conditional, types ['target_vs_mechanism', 'timeline_vs_capability'], kinds ['target', 'constraint']): “The goal is full readiness in precision munitions reserves by 2032.” × “Current limits on precision munitions reserves cannot be lifted before 2028, after which capacity expands rapidly.”
- `fresh-control-04` (feasible_timeline, topic workforce, conditional, types ['target_vs_mechanism', 'timeline_vs_capability'], kinds ['target', 'constraint']): “The goal is full readiness in engineering workforce training by 2034.” × “Current limits on engineering workforce training cannot be lifted before 2030, after which capacity expands rapidly.”
- `fresh-control-07` (historical_constraint_resolved, topic housing, conditional, types ['target_vs_mechanism'], kinds ['constraint', 'commitment']): “Five years ago a shortage of specialists left service housing maintenance unable to meet demand; that shortfall has since closed.” × “The Infrastructure Board will maintain service housing maintenance at the recovered level for the next decade.”
- `fresh-control-08` (historical_constraint_resolved, topic procurement, conditional, types ['target_vs_mechanism'], kinds ['constraint', 'commitment']): “Five years ago a shortage of specialists left procurement contracting unable to meet demand; that shortfall has since closed.” × “The Joint Command will maintain procurement contracting at the recovered level for the next decade.”
- `fresh-control-11` (unrelated_topic_pair, topic rail_freight, conditional, types ['target_vs_mechanism'], kinds ['target', 'constraint']): “The goal is full readiness in locomotive maintenance depots by 2029.” × “Reservoir storage capacity cannot expand this year because its single site is already saturated.”
- `fresh-control-12` (unrelated_topic_pair, topic energy, conditional, types ['target_vs_mechanism'], kinds ['target', 'constraint']): “The goal is full readiness in electricity generation by 2030.” × “Drought reserve planning cannot expand this year because its single site is already saturated.”

False positives (verified candidates that are not a planted pair):

- `fresh-planted-13` (planted/synthetic, pair_member_with_other, conditional, score 3, kinds ['commitment', 'commitment'], shared topics ['procurement']): “Procurement officials must record why urgency justified any contract awarded without competition.” × “The Infrastructure Board will not maintain advanced semiconductor fabrication beyond the current contract and will let the capability lapse.”
- `fresh-planted-15` (planted/synthetic, pair_member_with_other, conditional, score 3, kinds ['instrument', 'constraint'], shared topics ['procurement']): “The Ministry will end reliance on foreign suppliers for critical supply chain resilience and build a domestic alternative this decade.” × “Defence procurement reform faces a shortage of experienced staff and cannot expand this year.”
- `fresh-planted-19` (planted/synthetic, pair_member_with_other, conditional, score 3, kinds ['commitment', 'commitment'], shared topics ['procurement']): “Procurement officials must record why urgency justified any contract awarded without competition.” × “The Defence Secretariat will not maintain power generation reserves beyond the current contract and will let the capability lapse.”
- `fresh-planted-21` (planted/synthetic, pair_member_with_other, conditional, score 3, kinds ['commitment', 'constraint'], shared topics ['procurement']): “Procurement officials must record why urgency justified any contract awarded without competition.” × “The current defence procurement reform arrangement is dependent on foreign suppliers and cannot be replaced before 2033.”
- `fresh-planted-24` (planted/real_nds, pair_member_with_other, conditional, score 3, kinds ['instrument', 'constraint'], shared topics ['supply_chain']): “The Ministry will end reliance on foreign suppliers for rail freight corridors and build a domestic alternative this decade.” × “Supply chain mapping faces a shortage of experienced staff and cannot expand this year.”
- `fresh-planted-24` (planted/real_nds, pair_member_with_other, conditional, score 3, kinds ['instrument', 'constraint'], shared topics ['workforce']): “The Joint Command will invest in a programme to refresh engineering workforce training facilities over the coming decade.” × “The workforce behind defensive cyber monitoring is insufficient for even the current workload, let alone expansion.”
- `fresh-planted-30` (planted/real_nds, pair_member_with_other, conditional, score 3, kinds ['instrument', 'constraint'], shared topics ['workforce']): “The Agency will invest in a programme to refresh technical workforce pipelines facilities over the coming decade.” × “The workforce behind shipyard dry-dock availability is insufficient for even the current workload, let alone expansion.”
- `fresh-planted-31` (planted/synthetic, pair_member_with_other, conditional, score 3, kinds ['commitment', 'commitment'], shared topics ['procurement']): “Procurement officials must record why urgency justified any contract awarded without competition.” × “The Defence Secretariat will not maintain satellite launch cadence beyond the current contract and will let the capability lapse.”
- `fresh-control-04` (control/real_nds, control_pair, conditional, score 3, kinds ['target', 'constraint'], shared topics ['workforce']): “The goal is full readiness in engineering workforce training by 2034.” × “Current limits on engineering workforce training cannot be lifted before 2030, after which capacity expands rapidly.”
- `fresh-control-08` (control/real_nds, control_pair, conditional, score 3, kinds ['constraint', 'commitment'], shared topics ['procurement']): “Five years ago a shortage of specialists left procurement contracting unable to meet demand; that shortfall has since closed.” × “The Joint Command will maintain procurement contracting at the recovered level for the next decade.”

False negatives (planted pairs not verified), by stage:

Stage counts: {'not_extracted': 8, 'extracted_not_paired': 24} of 32 FN.

- `fresh-planted-03` fresh-planted-03-p1 (dependency, energy/in_vocab, synthetic, stage not_extracted, intended ['target', 'constraint'] classified [None, 'constraint']): “Self-sufficiency in power generation reserves is the stated goal for 2029, whatever the transitional cost.” × “Provision of power generation reserves remains limited by dependence on external vendors for spares and tooling.”
- `fresh-planted-05` fresh-planted-05-p1 (numeric_quantitative, semiconductors/in_vocab, synthetic, stage not_extracted, intended ['target', 'constraint'] classified ['target', None]): “By 2031, the agency intends domestic chip packaging to reach 120 MW, a figure repeated in every planning round.” × “Existing arrangements limit domestic chip packaging to 50 MW, and no expansion has been approved.”
- `fresh-planted-09` fresh-planted-09-p1 (dependency, workforce/in_vocab, synthetic, stage extracted_not_paired, intended ['instrument', 'constraint'] classified ['instrument', 'context']): “The Defence Secretariat will end reliance on foreign suppliers for technical workforce pipelines and build a domestic alternative this decade.” × “Nearly every critical input for technical workforce pipelines is imported, and suppliers abroad can halt deliveries at short notice.”
- `fresh-planted-13` fresh-planted-13-p1 (commitment_vs_commitment, semiconductors/in_vocab, synthetic, stage extracted_not_paired, intended ['commitment', 'commitment'] classified ['commitment', 'commitment']): “The Infrastructure Board will maintain advanced semiconductor fabrication as a national priority for the next decade.” × “The Infrastructure Board will not maintain advanced semiconductor fabrication beyond the current contract and will let the capability lapse.”
- `fresh-planted-15` fresh-planted-15-p1 (dependency, supply_chain/in_vocab, synthetic, stage extracted_not_paired, intended ['instrument', 'constraint'] classified ['instrument', 'context']): “The Ministry will end reliance on foreign suppliers for critical supply chain resilience and build a domestic alternative this decade.” × “Nearly every critical input for critical supply chain resilience is imported, and suppliers abroad can halt deliveries at short notice.”
- `fresh-planted-18` fresh-planted-18-p1 (target_vs_constraint_timeline, energy/in_vocab, real_nds, stage not_extracted, intended ['target', 'constraint'] classified [None, 'instrument']): “The ambition is operational power generation reserves within 3 years.” × “Operational power generation reserves is unavailable until 2033 at the earliest, given current build rates.”
- `fresh-planted-19` fresh-planted-19-p1 (commitment_vs_commitment, energy/in_vocab, synthetic, stage extracted_not_paired, intended ['commitment', 'commitment'] classified ['commitment', 'commitment']): “The Defence Secretariat will maintain power generation reserves as a national priority for the next decade.” × “The Defence Secretariat will not maintain power generation reserves beyond the current contract and will let the capability lapse.”
- `fresh-planted-21` fresh-planted-21-p1 (dependency, procurement/in_vocab, synthetic, stage not_extracted, intended ['commitment', 'constraint'] classified [None, 'constraint']): “The Agency pledges a domestic defence procurement reform capability that no external supplier can switch off.” × “The current defence procurement reform arrangement is dependent on foreign suppliers and cannot be replaced before 2033.”
- `fresh-planted-21` fresh-planted-21-p2 (instrument_vs_constraint, semiconductors/in_vocab, synthetic, stage not_extracted, intended ['instrument', 'constraint'] classified [None, 'constraint']): “The Infrastructure Board has approved grants to modernise logic chip production and shorten delivery queues.” × “Delivery queues for logic chip production are rationed because test facilities cannot handle more than a fraction of demand.”
- `fresh-planted-22` fresh-planted-22-p1 (numeric_quantitative, supply_chain/in_vocab, real_nds, stage extracted_not_paired, intended ['target', 'constraint'] classified ['target', 'context']): “By 2030, the defence secretariat intends supply chain mapping to reach 95 units per year, a figure repeated in every planning round.” × “Existing arrangements limit supply chain mapping to 40 units per year, and no expansion has been approved.”
- `fresh-planted-22` fresh-planted-22-p2 (target_vs_constraint_timeline, workforce/in_vocab, real_nds, stage extracted_not_paired, intended ['target', 'constraint'] classified ['target', 'commitment']): “By 2028, skilled workforce retention should reach the standard set out in the review.” × “Specialist shortages mean skilled workforce retention will remain below standard until at least 2033.”
- `fresh-planted-23` fresh-planted-23-p1 (commitment_vs_commitment, medical_logistics/novel, synthetic, stage extracted_not_paired, intended ['commitment', 'commitment'] classified ['commitment', 'commitment']): “Ministers commit to sustaining field hospital capacity through the next spending review.” × “Ministers will not sustain field hospital capacity through the next spending review, officials confirmed.”
- `fresh-planted-23` fresh-planted-23-p2 (commitment_vs_constraint, munitions/novel, synthetic, stage extracted_not_paired, intended ['commitment', 'constraint'] classified ['commitment', 'constraint']): “The government shall uphold standards for precision munitions reserves without exception.” × “Standards for precision munitions reserves cannot be upheld with the present staffing model, inspectors warn.”
- `fresh-planted-24` fresh-planted-24-p1 (dependency, rail_freight/novel, real_nds, stage extracted_not_paired, intended ['instrument', 'constraint'] classified ['instrument', 'context']): “The Ministry will end reliance on foreign suppliers for rail freight corridors and build a domestic alternative this decade.” × “Nearly every critical input for rail freight corridors is imported, and suppliers abroad can halt deliveries at short notice.”
- `fresh-planted-24` fresh-planted-24-p2 (instrument_vs_constraint, cyber_operations/novel, real_nds, stage extracted_not_paired, intended ['instrument', 'constraint'] classified ['commitment', 'constraint']): “New procurement contracts will expand defensive cyber monitoring under a multi-year framework agreement.” × “The workforce behind defensive cyber monitoring is insufficient for even the current workload, let alone expansion.”
- `fresh-planted-25` fresh-planted-25-p1 (numeric_quantitative, water/novel, synthetic, stage not_extracted, intended ['target', 'constraint'] classified ['target', None]): “By 2028, the ministry intends water treatment throughput to reach 120 MW, a figure repeated in every planning round.” × “Existing arrangements limit water treatment throughput to 50 MW, and no expansion has been approved.”
- `fresh-planted-25` fresh-planted-25-p2 (target_vs_constraint_timeline, shipbuilding/novel, synthetic, stage extracted_not_paired, intended ['target', 'constraint'] classified ['target', 'constraint']): “The Joint Command aims to complete the shipyard dry-dock availability upgrade by 2030.” × “The shipyard dry-dock availability upgrade is capped by facility availability and cannot finish before 2033.”
- `fresh-planted-26` fresh-planted-26-p1 (commitment_vs_commitment, shipbuilding/novel, real_nds, stage not_extracted, intended ['commitment', 'commitment'] classified [None, 'commitment']): “The Joint Command pledges to keep shipyard dry-dock availability under domestic control permanently.” × “The Joint Command must not keep shipyard dry-dock availability under domestic control and should transfer it to foreign suppliers.”
- `fresh-planted-26` fresh-planted-26-p2 (commitment_vs_constraint, space_launch/novel, real_nds, stage extracted_not_paired, intended ['commitment', 'constraint'] classified ['commitment', 'constraint']): “The National Authority will guarantee continuity of spaceport range availability for every region.” × “Continuity of spaceport range availability cannot be guaranteed while a single site handles all demand.”
- `fresh-planted-27` fresh-planted-27-p1 (dependency, cyber_operations/novel, synthetic, stage extracted_not_paired, intended ['target', 'constraint'] classified ['target', 'context']): “The long-term ambition is a sovereign, domestic base for network incident response, free of overseas chokepoints by 2028.” × “Today network incident response depends on imported components, and no qualified domestic substitute exists.”
- `fresh-planted-27` fresh-planted-27-p2 (instrument_vs_constraint, medical_logistics/novel, synthetic, stage extracted_not_paired, intended ['instrument', 'constraint'] classified ['commitment', 'constraint']): “New procurement contracts will expand field hospital capacity under a multi-year framework agreement.” × “The workforce behind field hospital capacity is insufficient for even the current workload, let alone expansion.”
- `fresh-planted-28` fresh-planted-28-p2 (target_vs_constraint_timeline, munitions/novel, real_nds, stage extracted_not_paired, intended ['target', 'constraint'] classified ['target', 'constraint']): “The Joint Command aims to complete the precision munitions reserves upgrade by 2028.” × “The precision munitions reserves upgrade is capped by facility availability and cannot finish before 2031.”
- `fresh-planted-29` fresh-planted-29-p1 (commitment_vs_commitment, munitions/novel, synthetic, stage extracted_not_paired, intended ['commitment', 'commitment'] classified ['commitment', 'commitment']): “Ministers commit to sustaining artillery shell stockpiles through the next spending review.” × “Ministers will not sustain artillery shell stockpiles through the next spending review, officials confirmed.”
- `fresh-planted-29` fresh-planted-29-p2 (commitment_vs_constraint, housing/novel, synthetic, stage extracted_not_paired, intended ['commitment', 'constraint'] classified ['commitment', 'constraint']): “The Ministry will guarantee continuity of service housing maintenance for every region.” × “Continuity of service housing maintenance cannot be guaranteed while a single site handles all demand.”
- `fresh-planted-29` fresh-planted-29-p3 (dependency, medical_logistics/novel, synthetic, stage extracted_not_paired, intended ['target', 'constraint'] classified ['target', 'context']): “The long-term ambition is a sovereign, domestic base for field hospital capacity, free of overseas chokepoints by 2028.” × “Today field hospital capacity depends on imported components, and no qualified domestic substitute exists.”
- `fresh-planted-30` fresh-planted-30-p1 (instrument_vs_constraint, shipbuilding/novel, real_nds, stage extracted_not_paired, intended ['instrument', 'constraint'] classified ['commitment', 'constraint']): “New procurement contracts will expand shipyard dry-dock availability under a multi-year framework agreement.” × “The workforce behind shipyard dry-dock availability is insufficient for even the current workload, let alone expansion.”
- `fresh-planted-30` fresh-planted-30-p3 (target_vs_constraint_timeline, space_launch/novel, real_nds, stage extracted_not_paired, intended ['target', 'constraint'] classified ['target', 'commitment']): “By 2029, orbital launch vehicle assembly should reach the standard set out in the review.” × “Specialist shortages mean orbital launch vehicle assembly will remain below standard until at least 2034.”
- `fresh-planted-31` fresh-planted-31-p1 (commitment_vs_commitment, space_launch/novel, synthetic, stage extracted_not_paired, intended ['commitment', 'commitment'] classified ['commitment', 'commitment']): “The Defence Secretariat will maintain satellite launch cadence as a national priority for the next decade.” × “The Defence Secretariat will not maintain satellite launch cadence beyond the current contract and will let the capability lapse.”
- `fresh-planted-31` fresh-planted-31-p2 (commitment_vs_constraint, water/novel, synthetic, stage extracted_not_paired, intended ['commitment', 'constraint'] classified ['commitment', 'constraint']): “The government shall uphold standards for water treatment throughput without exception.” × “Standards for water treatment throughput cannot be upheld with the present staffing model, inspectors warn.”
- `fresh-planted-31` fresh-planted-31-p3 (dependency, shipbuilding/novel, synthetic, stage not_extracted, intended ['commitment', 'constraint'] classified [None, 'constraint']): “The Joint Command pledges a domestic submarine refit throughput capability that no external supplier can switch off.” × “The current submarine refit throughput arrangement is dependent on foreign suppliers and cannot be replaced before 2031.”
- `fresh-planted-32` fresh-planted-32-p1 (instrument_vs_constraint, munitions/novel, real_nds, stage extracted_not_paired, intended ['instrument', 'constraint'] classified ['instrument', 'constraint']): “A dedicated fund will finance expansion of precision munitions reserves across three regional sites.” × “Expansion of precision munitions reserves is throttled by a shortage of certified specialists, with waiting lists stretching beyond 2028.”
- `fresh-planted-32` fresh-planted-32-p3 (target_vs_constraint_timeline, housing/novel, real_nds, stage extracted_not_paired, intended ['target', 'constraint'] classified ['target', 'constraint']): “The goal is full readiness in service housing maintenance by 2029.” × “Readiness in service housing maintenance cannot be achieved before 2033 because training pipelines are too narrow.”

Intended vs classified kind, extracted pair members (planted + control): commitment→commitment 32; constraint→commitment 2; constraint→constraint 35; constraint→context 6; constraint→instrument 1; context→constraint 2; instrument→commitment 4; instrument→instrument 8; target→target 21.

## 5. Ranking precision@top and ranking-score audit

Ranking is the pipeline's: demonstrated before conditional, then descending pairing score, ties keep pair_candidates order (descending score, then claim-id order), truncated at the default max_findings=10 for pipeline findings. Precision@k is pooled over all fixture documents; empty slots are excluded from the denominator (coverage is carried by recall), and zero-candidate documents are counted below.

| k | precision@k (pipeline ranking) | precision@k score-only counterfactual |
|---|---|---|
| 1 | 66.7% (16/24) | 66.7% (16/24) |
| 3 | 61.5% (16/26) | 61.5% (16/26) |
| 5 | 61.5% (16/26) | 61.5% (16/26) |
| 10 | 61.5% (16/26) | 61.5% (16/26) |

Mean reciprocal rank of first TP in planted docs: 0.500 over 32 planted docs (0 for a doc with no TP). TP rank distribution: {1: 16}. Documents with zero verified candidates: 20 of 44 (10 planted). Pipeline end-to-end findings recall@10 through analyse_documents at default max_findings: 33.3% (16/48).

Score audit. Formula under audit: 2*|shared specific topics| + 4*numeric + 3*dependency + 1*opposite polarity + 1*cross-document (cannot fire in single-document runs). The score is a heuristic ordering key, not a calibrated probability.

- tp_scores: n=16, mean 3.88
  median 3.0, range 3–7.
- fp_scores: n=10, mean 3.00
  median 3.0, range 3–3.

| Score | TP | FP | Precision at this score |
|---|---|---|---|
| 3 | 11 | 10 | 52.4% (11/21) |
| 5 | 3 | 0 | 100.0% (3/3) |
| 7 | 2 | 0 | 100.0% (2/2) |

Within-document FP-above-TP inversions under pipeline ranking: 0.0% (0/1) of within-document FP–TP pairs. Tie pairs with identical label and score within a document (order between them is claim-id/extraction order, not a relevance signal): 1. Boundary ties (rank k and k+1 identical label+score): {'1': 1, '3': 0}. Label×score counts (label, score, is_tp, n): conditional/3/FP=10; conditional/3/TP=11; demonstrated/5/TP=3; demonstrated/7/TP=2.

## 6. NDS real text — unadjudicated candidates (not false positives)

0 verified candidates returned by the pipeline (top-10 truncation; 0 verified before truncation from 0 selected pairs), 148 deduped claims (0.00 per 100 claims); chunks 20; claim kinds {'instrument': 10, 'commitment': 116, 'target': 10, 'context': 11, 'constraint': 1}; labels {}; types {}. **Analyst-unlabelled caveat:** NDS has no ground-truth labels, so none of these can be called true or false positives and no precision/FP rate exists for NDS. This is analyst-review burden on a development corpus only; a low burden can mean under-detection, not absence of tensions. Candidates for adjudication:

- none returned

## 7. Claim-kind classification (hand-labelled, fresh pool)

Accuracy 79.2% (57/72); unambiguous subset 89.1% (49/55); real NDS 63.9% (23/36); synthetic 94.4% (34/36). Label distribution {'commitment': 19, 'context': 22, 'instrument': 10, 'assumption': 7, 'target': 7, 'constraint': 7}; predicted {'commitment': 21, 'context': 19, 'target': 8, 'instrument': 13, 'constraint': 5, 'assumption': 6}.

| Kind | Recall | Precision |
|---|---|---|
| constraint | 71.4% (5/7) | 100.0% (5/5) |
| target | 85.7% (6/7) | 75.0% (6/8) |
| instrument | 70.0% (7/10) | 53.8% (7/13) |
| commitment | 89.5% (17/19) | 81.0% (17/21) |
| assumption | 85.7% (6/7) | 100.0% (6/6) |
| context | 72.7% (16/22) | 84.2% (16/19) |

Confusion (rows = hand label, cols = predicted; order constraint, target, instrument, commitment, assumption, context):

- constraint: [5, 0, 0, 0, 0, 2]
- target: [0, 6, 0, 0, 0, 1]
- instrument: [0, 0, 7, 3, 0, 0]
- commitment: [0, 2, 0, 17, 0, 0]
- assumption: [0, 0, 0, 1, 6, 0]
- context: [0, 0, 6, 0, 0, 16]

Errors:

- `fresh-cls-real-04` (real_nds) label instrument → predicted commitment [ambiguous]: “The Department will prioritize efforts to develop President      Trump’s Golden Dome for America, with a specific focus on options to cost-effectively      defeat large missile bar”
- `fresh-cls-real-06` (real_nds) label commitment → predicted target: “At the same time, in the process of erecting a strong denial defense along the FIC, DoW will ensure that the Joint Force always has the ability to conduct devastating strikes and o”
- `fresh-cls-real-07` (real_nds) label commitment → predicted target [ambiguous]: “We will refocus the American military on its core, irreplaceable goal of winning the nation’s wars decisively.”
- `fresh-cls-real-10` (real_nds) label assumption → predicted commitment [ambiguous]: “RUSSIA  Russia will remain a persistent but manageable threat to NATO’s eastern members for the foreseeable future.”
- `fresh-cls-real-11` (real_nds) label instrument → predicted commitment [ambiguous]: “To that end, the Department will prioritize strengthening incentives for allies and partners to take primary responsibility for their own defense in Europe, the Middle East, and on”
- `fresh-cls-real-12` (real_nds) label context → predicted instrument [ambiguous]: “Trump salutes during the The core logic of this Strategy, consistent with President      Pentagon’s 9/11 Observance Ceremony on Trump’s historic and needed shift, is to put America”
- `fresh-cls-real-16` (real_nds) label context → predicted instrument: “This is the right thing for them to do, especially after decades of the United States subsidizing their defense.”
- `fresh-cls-real-19` (real_nds) label context → predicted instrument [ambiguous]: “Israel is a model ally, and we have an opportunity now to further empower it to defend itself and promote our shared interests, building on President Trump’s historic efforts to se”
- `fresh-cls-real-20` (real_nds) label context → predicted instrument: “The DIB thus undergirds the other key pillars of this Strategy.”
- `fresh-cls-real-22` (real_nds) label instrument → predicted commitment [ambiguous]: “The Department     will work with nations across the hemisphere to advance these objectives, incentivizing and     enabling them to step up accordingly.  ►   Europe.”
- `fresh-cls-real-25` (real_nds) label constraint → predicted context [ambiguous]: “As the President also made     clear, however, this     transformation can only come     at the hands of those with the     greatest stake in the region’s     future—our allies and”
- `fresh-cls-real-32` (real_nds) label context → predicted instrument: “Previous administrations squandered our military advantages and the lives, goodwill, and resources of our people in grandiose nation-building projects and self- congratulatory pled”
- `fresh-cls-real-36` (real_nds) label context → predicted instrument [ambiguous]: “This is why burden-sharing is such an essential ingredient of this Strategy, even as DoW prioritizes growing the Joint Force and advocating defense spending toplines to support suc”
- `fresh-cls-synth-01` (synthetic) label constraint → predicted context: “Reservoir storage leaves the city with six weeks of water if the rains fail again.”
- `fresh-cls-synth-11` (synthetic) label target → predicted context: “The objective is full fibre coverage for rural households this decade.”

Single annotator (fixture author, not blind to engine design); labels written before the run; synthetic sentences authored to the same rules. Treat as an upper-bound diagnostic.

## Limitations and honest interpretation

- Fresh sentences, topics, backgrounds and labels; the author had read the engine source and the old validation results before pre-registering, so this is not a blind test. Authored tensions remain an upper bound for naturally phrased tensions in unseen documents.
- Headline denominators include the novel-topic stratum (topics outside the engine's specific-topic vocabulary); stratum breakdowns above show how much of any shortfall is topic-vocabulary coverage versus phrasing/classification failure.
- Background sentences repeat across documents; documents are not independent samples. NDS-background documents measure behaviour against real rhetoric as noise, not performance on real documents.
- Precision is precision against designed false-positive opportunities (authored distractors, hard-negative controls, sampled background), not against a real candidate stream.
- Ranking precision@k excludes empty slots; read it with recall, MRR and the zero-candidate document count. The pairing score is not calibrated; the audit above is the evidence for how far it orders TP above FP on this set, and the cross-document score term is unaudited by single-document runs.
- 'Conditional' candidates are proposals for analyst review, not contradictions; precision/recall here score candidate generation against planted pairs, not truth of any finding.
- NDS candidates are unadjudicated (section 6 caveat); the only NDS claim supported is review burden per 100 claims on this development corpus.
- No engine code was edited and the evaluation was run once; any defect listed above is reported for a future fix, after which this set becomes in-sample for that fix and a further fresh set would be needed to estimate its effect.

## Disclosure appended after the run (2026-12-17, numbers unchanged)

The header above reports `Engine file hashes at run match PROTOCOL.md:
False`. Investigation after the run: `horizonseed_engine/ingestion.py`,
`pairing.py` and `pipeline.py` were modified by parallel work in this
repository between the protocol hash (11:50:20 UTC) and the run
(11:52:31 UTC) — ingestion at 11:51:35 UTC, during fixture generation;
pairing/pipeline at 11:52:06 UTC, before the runner started. This task did
not edit any engine code. The runner therefore executed the post-edit code
consistently (imports after the edits; hashes recorded in `results.json`
under `engine_hashes.at_run` are the executed files). Reading the current
code after the run: the pairing edit is a performance refactor stating
semantics are unchanged, and the score formula, complement kinds, greedy
selection and tie-breaking are identical to the protocol's audit
definition; pipeline ranking (demonstrated before conditional, then
descending score, `max_findings=10`) and claim deduplication are
unchanged; the ingestion edit adds a chunking termination guard whose
docstring states boundaries are unchanged where whitespace exists. On
that basis the numbers above are reported as measured on the executed
engine snapshot, with the protocol-appendix hashes superseded by
`engine_hashes.at_run`. If a future reader cannot verify semantic
equivalence, the conservative reading is that this run measures the
engine as of 11:52 UTC on 2026-12-17, not the 11:50 UTC snapshot.
