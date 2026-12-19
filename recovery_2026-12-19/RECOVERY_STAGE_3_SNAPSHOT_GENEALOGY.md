# HorizonSeed Recovery Stage 3 — Snapshot Genealogy (2026-12-19)

Line 1 (worst number): 0/238 snapshots has independent real-document precision/recall; at the final snapshot v236 precision is undefined (0/0, abstention) and real-document precision/recall/fidelity are NOT EVALUABLE (progress282/PROGRESS282_REPORT.md). Genealogy therefore shows lineage, not validated improvement.
Line 2 (false claims corrected): (a) The 238 snapshots are NOT duplicates of each other — all 238 content manifests are distinct, 0 identical pairs; duplication is at file level, not snapshot level. (b) Change volume is not progress: 548/1007 = 54.4% (Wilson 95% CI 51.3–57.5%, n=1007, in-sample census of local tree) of changed-file instances are version-stamp-only edits. (c) The live engine is not ahead of the snapshots — horizonseed_engine/ (44 files) is byte-identical to progress282/engine_snapshot_v236_candidate. (d) Embedded MANIFEST.sha256 files are not stale: 238/238 verify against snapshot contents (decision_d under its horizonseed_engine/ prefix convention).

## Method and scope
- Read-only. SHA-256 of every file in all 238 `engine_snapshot*` directories under `~/workspace/projects/HorizonSeed` (9,852 files incl. 238 MANIFEST.sha256; 244,539,173 bytes; __pycache__ excluded, none present in snapshots). No tests run, no model calls, nothing modified except this report and its JSON summary.
- Content manifest hash = SHA-256 over sorted `relpath\0file-sha256` lines for code files (MANIFEST.sha256 excluded). Embedded-manifest hash = SHA-256 of the MANIFEST.sha256 file itself; this is the hash quoted in progress reports (verified: v20 05113a32…, v21 76c5f5a1…, v6 b3bb7266…).
- Order: 3 unversioned snapshots by directory mtime (2026-12-17: decision_d 17:04, validation_v5 17:57, progress37 19:23 IST), then v2–v236 by version number (235 snapshots, no gaps). Ordering of the 3 unversioned is an inference from mtime/parent context, not a recorded sequence.
- Stamp-only = changed file identical after normalising `*_VERSION = …` lines. Classification (progress/refactor/experimental/rejected) only where a report states it; size/test counts were not used as improvement evidence. GitHub main 6450d520 (early 19-file engine) and local HEAD d92f7c0 are parent-supplied context, not re-fetched in Stage 3; backup verified outside workspace per parent context.

## Counts and rates (all in-sample census of the local tree; Wilson 95% CI shown per reporting rule)
- Distinct snapshot manifests: 238/238 = 100.0% (Wilson 95% CI 98.4–100.0%, n=238, in-sample census of local tree); identical pairs 0.
- Embedded MANIFEST.sha256 verified: 238/238 = 100.0% (Wilson 95% CI 98.4–100.0%, n=238, in-sample census of local tree) (237 exact path convention; decision_d 21/21 under horizonseed_engine/ prefix).
- Code files across snapshots: 9,614; unique contents 1,051; redundant copies 8563/9614 = 89.1% (Wilson 95% CI 88.4–89.7%, n=9614, in-sample census of local tree).
- Successive transitions: 237; changed-file instances 1,007, of which stamp-only 548/1007 = 54.4% (Wilson 95% CI 51.3–57.5%, n=1007, in-sample census of local tree), substantive 459; all-stamp transitions 0 (every transition has ≥1 substantive change). Median churn 5 files/transition (range 1–58; 58 is the validation_v5→progress37 layout flattening, 22/36 contents byte-identical across the rename).
- Snapshots with ≥1 report in parent dir: 229/238 = 96.2% (Wilson 95% CI 93.0–98.0%, n=238, in-sample census of local tree); the 9 without are v9–v12, v14–v16, v18, v20 (progress55–58, 60–62, 64, 66).
- Module additions after flattening: 9 transitions, 0 module removals ever after flattening — monotonic accretion from 36 code files (progress37) to 44 (v236). No snapshot ever deleted a module; rejected snapshots (v3/v5/v6/v20 for freeze) were superseded forward, never reverted to.

## Milestones
| Snapshot | Code files | Embedded manifest SHA-256 | Content manifest SHA-256 | Class | Associated report | Limitations / evidence |
|---|---:|---|---|---|---|---|
| decision_d/engine_snapshot_frozen_2026-12-17 | 21 | 3e16b62d4b65cd57… | d3d9d74e3e8294d2… | frozen baseline | decision_d/FREEZE_RECORD.md; OWNER_REVIEW_26_FINDINGS.md | Protocol frozen pre-population; owner unblinded review: 0/26 genuine contradictions, ~0% precision (single reader, not analyst review). 21 code files nested under horizonseed_engine/. |
| validation_v5/engine_snapshot | 22 | d5e8b5ac20c194ea… | 4a5acf0030c0c06d… | experimental (prepared, unsigned, not run) | validation_v5/FREEZE_RECORD.md | Freeze record prepared 2026-12-17 awaiting owner signature G0; not signed, not run. Adds incompatibility.py vs Decision D (22 code files). |
| progress37/engine_snapshot | 36 | 3a32c82c1f3850e9… | 0cabf26ab1abb176… | experimental candidate (pre-v2) | progress37/ (35 prep/protocol docs; no single snapshot report) | Layout flattening + reasoning/ package + adversarial_verification, hypothesis_generation, integrated_pipeline: 22/36 files byte-identical to validation_v5, 14 genuinely new contents. P37/G2 lineage; independent precision NOT EVALUABLE. |
| progress37/engine_snapshot_v2_candidate | 36 | 4c524561ab79c07a… | b55f116ef2c906e9… | experimental candidate | progress37/ (same doc set) | Largest substantive transition in genealogy: 17 modules changed vs progress37/engine_snapshot, no additions/removals. |
| progress48/engine_snapshot_v3_candidate | 37 | 8eb66df6e7be5248… | 7055a01144ecc7d8… | experimental — rejected for freeze | progress48/PROGRESS48_EVIDENCE_BRIDGE.md; ADVERSARIAL_REVIEW_PROGRESS48_2026-12-18.md | Adds evidence_bridge.py. Adversarial review: DO NOT FREEZE YET — defects could manufacture VIOLATED/survival verdicts. |
| progress50/engine_snapshot_v4_candidate | 37 | fedd98d1d676991a… | 56425d120e84718a… | progress (P0 remediation, unfrozen) | progress50/PROGRESS50_P0_REMEDIATION.md | Fabricated structural verdicts prevented per report; 'Do not freeze on this report alone.' |
| progress52/engine_snapshot_v5_candidate | 38 | 4fcad91d4491988a… | 46256777d88d7d92… | experimental — rejected for freeze | progress52/PROGRESS52_ENGINEERING_REPORT.md; ADVERSARIAL_REVIEW_V5_2026-12-18.md | Adds formal.py. Review verdict DO NOT FREEZE: four classes still manufacture proven_violated verdicts outside test set. |
| progress53/engine_snapshot_v6_candidate | 38 | b3bb7266fba78e3c… | 8584cc68603f7155… | rejected | progress53/ADVERSARIAL_SELF_REVIEW_V6_2026-12-18.md | Verdict DO NOT FREEZE v6; preserved as reviewed-and-rejected, not frozen. |
| progress53_semantic/engine_snapshot_v8_candidate | 39 | 838a95b6e6f1abd5… | 0eb812e41b21bf08… | experimental (semantic discovery) | progress53_semantic/PROGRESS53_TECHNICAL_REPORT.md | Adds discovery.py (v7 was fix pass on rejected v6). Independent review DO NOT FREEZE per report. |
| progress66/engine_snapshot_v20_candidate | 40 | 05113a32021f6a82… | 328c0f61683c50ee… | experimental — rejected for freeze | progress67/PROGRESS67_REPORT.md (no report in progress66/) | Adds analyst_queue.py. Lineage note in Progress 67 report: v20 -> independent adversarial review DO NOT FREEZE -> v21. |
| progress143/engine_snapshot_v97_candidate | 41 | 8785ce1bafb7586e… | 0fa8ac4de470827c… | refactor (direction change) | progress143/PROGRESS143_REPORT.md | Adds semantics.py; single authoritative semantics, 'stop rule-adding' per v92 review. semantics.py then changes in every subsequent snapshot (140 contents / 140 snapshots). |
| progress265/engine_snapshot_v219_candidate | 42 | 1b453961d728e05b… | 09bfadd1d50efffe… | progress (unfrozen) | progress265/PROGRESS265_DEADLINE_REPORT.md | Adds clearance.py; positive-clearance architecture. Verdict: honest ceiling, not satisfied for freeze. |
| progress279/engine_snapshot_v233_candidate | 43 | fddfcb5d6d0e38b4… | cc19a56650284fb9… | progress (pivot, unfrozen) | progress279/PROGRESS279_REPORT.md | Adds fidelity_gate.py. Synthetic unseen-style set precision 1.000/recall 0.958 (n=35, author-labelled, in-sample style coverage only); real-document precision/recall NOT EVALUABLE. |
| progress282/engine_snapshot_v236_candidate | 44 | b722dff2eb992ab6… | 6c39c1e1169a0ac5… | progress (current live engine, unfrozen) | progress282/PROGRESS282_REPORT.md | Adds proof_eligibility.py; unified eligibility. Byte-identical to live horizonseed_engine/ (44 files). Not frozen/production-ready; proven precision undefined 0/0 on varied phrasing, recall 0 there; real-document metrics NOT EVALUABLE. |

## Eras (by module addition; boundaries are structural, not quality claims)
| Era | Snapshots | Code files | Defining addition |
|---|---|---:|---|
| Decision D / V5 nested layout | decision_d, validation_v5 (2) | 21–22 | incompatibility.py in validation_v5 |
| Flattened + reasoning/ | progress37 snapshot, v2 (2) | 36 | reasoning/ (10 files), adversarial_verification, hypothesis_generation, integrated_pipeline |
| Evidence bridge | v3–v4 (2) | 37 | evidence_bridge.py |
| Formal | v5–v7 (3) | 38 | formal.py |
| Discovery | v8–v19 (12) | 39 | discovery.py |
| Analyst queue | v20–v96 (77) | 40 | analyst_queue.py |
| Semantics | v97–v218 (122) | 41 | semantics.py |
| Clearance | v219–v232 (14) | 42 | clearance.py |
| Fidelity gate | v233–v235 (3) | 43 | fidelity_gate.py |
| Proof eligibility = live | v236 (1) | 44 | proof_eligibility.py |

## Module churn (distinct contents / snapshots present; stamp-only share where material)
| Module | Distinct contents | Present in | First | Last |
|---|---:|---:|---|---|
| formal.py | 213 | 232 | progress52/engine_snapshot_v5_candidate | progress282/engine_snapshot_v236_candidate |
| discovery.py | 211 | 229 | progress53_semantic/engine_snapshot_v8_candidate | progress282/engine_snapshot_v236_candidate |
| evidence_bridge.py | 210 | 234 | progress48/engine_snapshot_v3_candidate | progress282/engine_snapshot_v236_candidate |
| analyst_queue.py | 193 | 217 | progress66/engine_snapshot_v20_candidate | progress282/engine_snapshot_v236_candidate |
| semantics.py | 140 | 140 | progress143/engine_snapshot_v97_candidate | progress282/engine_snapshot_v236_candidate |
| __init__.py | 8 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| clearance.py | 8 | 18 | progress265/engine_snapshot_v219_candidate | progress282/engine_snapshot_v236_candidate |
| fidelity_gate.py | 4 | 4 | progress279/engine_snapshot_v233_candidate | progress282/engine_snapshot_v236_candidate |
| reasoning/graph_analysis.py | 3 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| adversarial_verification.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| claims.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| cli.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| hypothesis_generation.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| ingestion.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| integrated_pipeline.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| pairing.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| pipeline.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| records.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| reasoning/causal.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| reasoning/constraints.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| reasoning/counterfactual.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| reasoning/graph.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| reasoning/kernel.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| reasoning/resources.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| reasoning/temporal.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| reasoning/types.py | 2 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| __main__.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| auth.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| extraction.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| feasibility.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| incompatibility.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| model_client.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| model_extraction.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| pathway.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| pdf.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| precedent.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| registries.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| report.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| server.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| validator.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| verification.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| reasoning/__init__.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| reasoning/logical.py | 1 | 236 | progress37/engine_snapshot | progress282/engine_snapshot_v236_candidate |
| proof_eligibility.py | 1 | 1 | progress282/engine_snapshot_v236_candidate | progress282/engine_snapshot_v236_candidate |

Stamp-only instances by module: evidence_bridge.py 140, formal.py 135, analyst_queue.py 134, semantics.py 123, discovery.py 15, fidelity_gate.py 1. The five high-churn modules are exactly the stamp carriers; e.g. semantics.py has 140 distinct contents in 140 snapshots but 123 of its changes are stamp-only. 28 module paths never changed content at all (incl. auth, model_client, server, validator, verification, reasoning/logical). The 22 horizonseed_engine/-prefixed paths exist only in the first 2 snapshots (layout, not deletion).

## Full transition table (successive distinct snapshots; all 238 are distinct)
| # | From → To | Changed modules | New | Removed |
|---:|---|---|---|---|
| 1 | decision_d/engine_snapshot_frozen_2026-12-17 → validation_v5/engine_snapshot | horizonseed_engine/claims.py, horizonseed_engine/cli.py, horizonseed_engine/extraction.py, horizonseed_engine/feasibility.py, horizonseed_engine/ingestion.py, horizonseed_engine/pipeline.py, horizonseed_engine/records.py, horizonseed_engine/validator.py, horizonseed_engine/verification.py | horizonseed_engine/incompatibility.py | — |
| 2 | validation_v5/engine_snapshot → progress37/engine_snapshot | — | __init__.py, __main__.py, adversarial_verification.py, auth.py, claims.py, cli.py, extraction.py, feasibility.py, hypothesis_generation.py, incompatibility.py, ingestion.py, integrated_pipeline.py, model_client.py, model_extraction.py, pairing.py, pathway.py, pdf.py, pipeline.py, precedent.py, reasoning/__init__.py, reasoning/causal.py, reasoning/constraints.py, reasoning/counterfactual.py, reasoning/graph.py, reasoning/graph_analysis.py, reasoning/kernel.py, reasoning/logical.py, reasoning/resources.py, reasoning/temporal.py, reasoning/types.py, records.py, registries.py, report.py, server.py, validator.py, verification.py | horizonseed_engine/__init__.py, horizonseed_engine/__main__.py, horizonseed_engine/auth.py, horizonseed_engine/claims.py, horizonseed_engine/cli.py, horizonseed_engine/extraction.py, horizonseed_engine/feasibility.py, horizonseed_engine/incompatibility.py, horizonseed_engine/ingestion.py, horizonseed_engine/model_client.py, horizonseed_engine/model_extraction.py, horizonseed_engine/pairing.py, horizonseed_engine/pathway.py, horizonseed_engine/pdf.py, horizonseed_engine/pipeline.py, horizonseed_engine/precedent.py, horizonseed_engine/records.py, horizonseed_engine/registries.py, horizonseed_engine/report.py, horizonseed_engine/server.py, horizonseed_engine/validator.py, horizonseed_engine/verification.py |
| 3 | progress37/engine_snapshot → progress37/engine_snapshot_v2_candidate | __init__.py, adversarial_verification.py, cli.py, hypothesis_generation.py, ingestion.py, integrated_pipeline.py, pairing.py, pipeline.py, reasoning/causal.py, reasoning/constraints.py, reasoning/counterfactual.py, reasoning/graph.py, reasoning/graph_analysis.py, reasoning/kernel.py, reasoning/resources.py, reasoning/temporal.py, records.py | — | — |
| 4 | progress37/engine_snapshot_v2_candidate → progress48/engine_snapshot_v3_candidate | — | evidence_bridge.py | — |
| 5 | progress48/engine_snapshot_v3_candidate → progress50/engine_snapshot_v4_candidate | __init__.py, evidence_bridge.py | — | — |
| 6 | progress50/engine_snapshot_v4_candidate → progress52/engine_snapshot_v5_candidate | __init__.py, evidence_bridge.py | formal.py | — |
| 7 | progress52/engine_snapshot_v5_candidate → progress53/engine_snapshot_v6_candidate | evidence_bridge.py, formal.py | — | — |
| 8 | progress53/engine_snapshot_v6_candidate → progress54/engine_snapshot_v7_candidate | evidence_bridge.py, formal.py | — | — |
| 9 | progress54/engine_snapshot_v7_candidate → progress53_semantic/engine_snapshot_v8_candidate | __init__.py | discovery.py | — |
| 10 | progress53_semantic/engine_snapshot_v8_candidate → progress55/engine_snapshot_v9_candidate | discovery.py, evidence_bridge.py, formal.py | — | — |
| 11 | progress55/engine_snapshot_v9_candidate → progress56/engine_snapshot_v10_candidate | discovery.py, evidence_bridge.py, formal.py | — | — |
| 12 | progress56/engine_snapshot_v10_candidate → progress57/engine_snapshot_v11_candidate | discovery.py, evidence_bridge.py, formal.py | — | — |
| 13 | progress57/engine_snapshot_v11_candidate → progress58/engine_snapshot_v12_candidate | discovery.py, evidence_bridge.py, formal.py | — | — |
| 14 | progress58/engine_snapshot_v12_candidate → progress59/engine_snapshot_v13_candidate | discovery.py, evidence_bridge.py, formal.py | — | — |
| 15 | progress59/engine_snapshot_v13_candidate → progress60/engine_snapshot_v14_candidate | discovery.py, evidence_bridge.py, formal.py | — | — |
| 16 | progress60/engine_snapshot_v14_candidate → progress61/engine_snapshot_v15_candidate | discovery.py, evidence_bridge.py, formal.py | — | — |
| 17 | progress61/engine_snapshot_v15_candidate → progress62/engine_snapshot_v16_candidate | discovery.py, evidence_bridge.py, formal.py | — | — |
| 18 | progress62/engine_snapshot_v16_candidate → progress63/engine_snapshot_v17_candidate | discovery.py, evidence_bridge.py, formal.py | — | — |
| 19 | progress63/engine_snapshot_v17_candidate → progress64/engine_snapshot_v18_candidate | discovery.py, evidence_bridge.py, formal.py | — | — |
| 20 | progress64/engine_snapshot_v18_candidate → progress65/engine_snapshot_v19_candidate | discovery.py, evidence_bridge.py, formal.py | — | — |
| 21 | progress65/engine_snapshot_v19_candidate → progress66/engine_snapshot_v20_candidate | __init__.py, discovery.py, evidence_bridge.py, formal.py, reasoning/graph_analysis.py, reasoning/types.py | analyst_queue.py | — |
| 22 | progress66/engine_snapshot_v20_candidate → progress67/engine_snapshot_v21_candidate | analyst_queue.py, claims.py, discovery.py, evidence_bridge.py | — | — |
| 23 | progress67/engine_snapshot_v21_candidate → progress68/engine_snapshot_v22_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 24 | progress68/engine_snapshot_v22_candidate → progress69/engine_snapshot_v23_candidate | analyst_queue.py, discovery.py, formal.py | — | — |
| 25 | progress69/engine_snapshot_v23_candidate → progress70/engine_snapshot_v24_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 26 | progress70/engine_snapshot_v24_candidate → progress71/engine_snapshot_v25_candidate | analyst_queue.py, discovery.py, formal.py | — | — |
| 27 | progress71/engine_snapshot_v25_candidate → progress72/engine_snapshot_v26_candidate | analyst_queue.py, discovery.py, formal.py | — | — |
| 28 | progress72/engine_snapshot_v26_candidate → progress73/engine_snapshot_v27_candidate | analyst_queue.py, discovery.py, formal.py | — | — |
| 29 | progress73/engine_snapshot_v27_candidate → progress74/engine_snapshot_v28_candidate | analyst_queue.py, formal.py | — | — |
| 30 | progress74/engine_snapshot_v28_candidate → progress75/engine_snapshot_v29_candidate | analyst_queue.py, formal.py | — | — |
| 31 | progress75/engine_snapshot_v29_candidate → progress76/engine_snapshot_v30_candidate | analyst_queue.py, formal.py | — | — |
| 32 | progress76/engine_snapshot_v30_candidate → progress77/engine_snapshot_v31_candidate | analyst_queue.py, formal.py | — | — |
| 33 | progress77/engine_snapshot_v31_candidate → progress78/engine_snapshot_v32_candidate | analyst_queue.py, formal.py | — | — |
| 34 | progress78/engine_snapshot_v32_candidate → progress79/engine_snapshot_v33_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 35 | progress79/engine_snapshot_v33_candidate → progress80/engine_snapshot_v34_candidate | discovery.py, evidence_bridge.py, formal.py | — | — |
| 36 | progress80/engine_snapshot_v34_candidate → progress81/engine_snapshot_v35_candidate | discovery.py, formal.py | — | — |
| 37 | progress81/engine_snapshot_v35_candidate → progress82/engine_snapshot_v36_candidate | discovery.py, formal.py | — | — |
| 38 | progress82/engine_snapshot_v36_candidate → progress83/engine_snapshot_v37_candidate | evidence_bridge.py | — | — |
| 39 | progress83/engine_snapshot_v37_candidate → progress84/engine_snapshot_v38_candidate | discovery.py, evidence_bridge.py | — | — |
| 40 | progress84/engine_snapshot_v38_candidate → progress85/engine_snapshot_v39_candidate | discovery.py, evidence_bridge.py | — | — |
| 41 | progress85/engine_snapshot_v39_candidate → progress86/engine_snapshot_v40_candidate | discovery.py, evidence_bridge.py, formal.py | — | — |
| 42 | progress86/engine_snapshot_v40_candidate → progress87/engine_snapshot_v41_candidate | discovery.py | — | — |
| 43 | progress87/engine_snapshot_v41_candidate → progress88/engine_snapshot_v42_candidate | analyst_queue.py, discovery.py | — | — |
| 44 | progress88/engine_snapshot_v42_candidate → progress89/engine_snapshot_v43_candidate | discovery.py, evidence_bridge.py | — | — |
| 45 | progress89/engine_snapshot_v43_candidate → progress90/engine_snapshot_v44_candidate | discovery.py | — | — |
| 46 | progress90/engine_snapshot_v44_candidate → progress91/engine_snapshot_v45_candidate | evidence_bridge.py, formal.py | — | — |
| 47 | progress91/engine_snapshot_v45_candidate → progress92/engine_snapshot_v46_candidate | analyst_queue.py, discovery.py | — | — |
| 48 | progress92/engine_snapshot_v46_candidate → progress93/engine_snapshot_v47_candidate | evidence_bridge.py | — | — |
| 49 | progress93/engine_snapshot_v47_candidate → progress94/engine_snapshot_v48_candidate | discovery.py, evidence_bridge.py | — | — |
| 50 | progress94/engine_snapshot_v48_candidate → progress95/engine_snapshot_v49_candidate | discovery.py | — | — |
| 51 | progress95/engine_snapshot_v49_candidate → progress96/engine_snapshot_v50_candidate | formal.py | — | — |
| 52 | progress96/engine_snapshot_v50_candidate → progress97/engine_snapshot_v51_candidate | evidence_bridge.py | — | — |
| 53 | progress97/engine_snapshot_v51_candidate → progress98/engine_snapshot_v52_candidate | formal.py | — | — |
| 54 | progress98/engine_snapshot_v52_candidate → progress99/engine_snapshot_v53_candidate | formal.py | — | — |
| 55 | progress99/engine_snapshot_v53_candidate → progress100/engine_snapshot_v54_candidate | analyst_queue.py | — | — |
| 56 | progress100/engine_snapshot_v54_candidate → progress101/engine_snapshot_v55_candidate | evidence_bridge.py | — | — |
| 57 | progress101/engine_snapshot_v55_candidate → progress102/engine_snapshot_v56_candidate | evidence_bridge.py | — | — |
| 58 | progress102/engine_snapshot_v56_candidate → progress103/engine_snapshot_v57_candidate | evidence_bridge.py | — | — |
| 59 | progress103/engine_snapshot_v57_candidate → progress104/engine_snapshot_v58_candidate | formal.py | — | — |
| 60 | progress104/engine_snapshot_v58_candidate → progress105/engine_snapshot_v59_candidate | formal.py | — | — |
| 61 | progress105/engine_snapshot_v59_candidate → progress106/engine_snapshot_v60_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 62 | progress106/engine_snapshot_v60_candidate → progress107/engine_snapshot_v61_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 63 | progress107/engine_snapshot_v61_candidate → progress108/engine_snapshot_v62_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 64 | progress108/engine_snapshot_v62_candidate → progress109/engine_snapshot_v63_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 65 | progress109/engine_snapshot_v63_candidate → progress110/engine_snapshot_v64_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 66 | progress110/engine_snapshot_v64_candidate → progress111/engine_snapshot_v65_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 67 | progress111/engine_snapshot_v65_candidate → progress112/engine_snapshot_v66_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 68 | progress112/engine_snapshot_v66_candidate → progress113/engine_snapshot_v67_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 69 | progress113/engine_snapshot_v67_candidate → progress114/engine_snapshot_v68_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 70 | progress114/engine_snapshot_v68_candidate → progress115/engine_snapshot_v69_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 71 | progress115/engine_snapshot_v69_candidate → progress116/engine_snapshot_v70_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 72 | progress116/engine_snapshot_v70_candidate → progress117/engine_snapshot_v71_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 73 | progress117/engine_snapshot_v71_candidate → progress118/engine_snapshot_v72_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 74 | progress118/engine_snapshot_v72_candidate → progress119/engine_snapshot_v73_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 75 | progress119/engine_snapshot_v73_candidate → progress120/engine_snapshot_v74_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 76 | progress120/engine_snapshot_v74_candidate → progress121/engine_snapshot_v75_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 77 | progress121/engine_snapshot_v75_candidate → progress122/engine_snapshot_v76_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 78 | progress122/engine_snapshot_v76_candidate → progress123/engine_snapshot_v77_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 79 | progress123/engine_snapshot_v77_candidate → progress124/engine_snapshot_v78_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 80 | progress124/engine_snapshot_v78_candidate → progress125/engine_snapshot_v79_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 81 | progress125/engine_snapshot_v79_candidate → progress126/engine_snapshot_v80_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 82 | progress126/engine_snapshot_v80_candidate → progress127/engine_snapshot_v81_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 83 | progress127/engine_snapshot_v81_candidate → progress128/engine_snapshot_v82_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 84 | progress128/engine_snapshot_v82_candidate → progress129/engine_snapshot_v83_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 85 | progress129/engine_snapshot_v83_candidate → progress130/engine_snapshot_v84_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 86 | progress130/engine_snapshot_v84_candidate → progress131/engine_snapshot_v85_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 87 | progress131/engine_snapshot_v85_candidate → progress132/engine_snapshot_v86_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 88 | progress132/engine_snapshot_v86_candidate → progress133/engine_snapshot_v87_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 89 | progress133/engine_snapshot_v87_candidate → progress134/engine_snapshot_v88_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 90 | progress134/engine_snapshot_v88_candidate → progress135/engine_snapshot_v89_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 91 | progress135/engine_snapshot_v89_candidate → progress136/engine_snapshot_v90_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 92 | progress136/engine_snapshot_v90_candidate → progress137/engine_snapshot_v91_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 93 | progress137/engine_snapshot_v91_candidate → progress138/engine_snapshot_v92_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 94 | progress138/engine_snapshot_v92_candidate → progress139/engine_snapshot_v93_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 95 | progress139/engine_snapshot_v93_candidate → progress140/engine_snapshot_v94_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 96 | progress140/engine_snapshot_v94_candidate → progress141/engine_snapshot_v95_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 97 | progress141/engine_snapshot_v95_candidate → progress142/engine_snapshot_v96_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | — | — |
| 98 | progress142/engine_snapshot_v96_candidate → progress143/engine_snapshot_v97_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py | semantics.py | — |
| 99 | progress143/engine_snapshot_v97_candidate → progress144/engine_snapshot_v98_candidate | discovery.py, formal.py, semantics.py | — | — |
| 100 | progress144/engine_snapshot_v98_candidate → progress145/engine_snapshot_v99_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 101 | progress145/engine_snapshot_v99_candidate → progress146/engine_snapshot_v100_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 102 | progress146/engine_snapshot_v100_candidate → progress147/engine_snapshot_v101_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 103 | progress147/engine_snapshot_v101_candidate → progress148/engine_snapshot_v102_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 104 | progress148/engine_snapshot_v102_candidate → progress149/engine_snapshot_v103_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 105 | progress149/engine_snapshot_v103_candidate → progress150/engine_snapshot_v104_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 106 | progress150/engine_snapshot_v104_candidate → progress151/engine_snapshot_v105_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 107 | progress151/engine_snapshot_v105_candidate → progress152/engine_snapshot_v106_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 108 | progress152/engine_snapshot_v106_candidate → progress153/engine_snapshot_v107_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 109 | progress153/engine_snapshot_v107_candidate → progress154/engine_snapshot_v108_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 110 | progress154/engine_snapshot_v108_candidate → progress155/engine_snapshot_v109_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 111 | progress155/engine_snapshot_v109_candidate → progress156/engine_snapshot_v110_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 112 | progress156/engine_snapshot_v110_candidate → progress157/engine_snapshot_v111_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 113 | progress157/engine_snapshot_v111_candidate → progress158/engine_snapshot_v112_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 114 | progress158/engine_snapshot_v112_candidate → progress159/engine_snapshot_v113_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 115 | progress159/engine_snapshot_v113_candidate → progress160/engine_snapshot_v114_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 116 | progress160/engine_snapshot_v114_candidate → progress161/engine_snapshot_v115_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 117 | progress161/engine_snapshot_v115_candidate → progress162/engine_snapshot_v116_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 118 | progress162/engine_snapshot_v116_candidate → progress163/engine_snapshot_v117_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 119 | progress163/engine_snapshot_v117_candidate → progress164/engine_snapshot_v118_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 120 | progress164/engine_snapshot_v118_candidate → progress165/engine_snapshot_v119_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 121 | progress165/engine_snapshot_v119_candidate → progress166/engine_snapshot_v120_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 122 | progress166/engine_snapshot_v120_candidate → progress167/engine_snapshot_v121_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 123 | progress167/engine_snapshot_v121_candidate → progress168/engine_snapshot_v122_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 124 | progress168/engine_snapshot_v122_candidate → progress169/engine_snapshot_v123_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 125 | progress169/engine_snapshot_v123_candidate → progress170/engine_snapshot_v124_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 126 | progress170/engine_snapshot_v124_candidate → progress171/engine_snapshot_v125_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 127 | progress171/engine_snapshot_v125_candidate → progress172/engine_snapshot_v126_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 128 | progress172/engine_snapshot_v126_candidate → progress173/engine_snapshot_v127_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 129 | progress173/engine_snapshot_v127_candidate → progress174/engine_snapshot_v128_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 130 | progress174/engine_snapshot_v128_candidate → progress175/engine_snapshot_v129_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 131 | progress175/engine_snapshot_v129_candidate → progress176/engine_snapshot_v130_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 132 | progress176/engine_snapshot_v130_candidate → progress177/engine_snapshot_v131_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 133 | progress177/engine_snapshot_v131_candidate → progress178/engine_snapshot_v132_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 134 | progress178/engine_snapshot_v132_candidate → progress179/engine_snapshot_v133_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 135 | progress179/engine_snapshot_v133_candidate → progress180/engine_snapshot_v134_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 136 | progress180/engine_snapshot_v134_candidate → progress181/engine_snapshot_v135_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 137 | progress181/engine_snapshot_v135_candidate → progress182/engine_snapshot_v136_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 138 | progress182/engine_snapshot_v136_candidate → progress183/engine_snapshot_v137_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 139 | progress183/engine_snapshot_v137_candidate → progress184/engine_snapshot_v138_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 140 | progress184/engine_snapshot_v138_candidate → progress185/engine_snapshot_v139_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 141 | progress185/engine_snapshot_v139_candidate → progress186/engine_snapshot_v140_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 142 | progress186/engine_snapshot_v140_candidate → progress187/engine_snapshot_v141_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 143 | progress187/engine_snapshot_v141_candidate → progress188/engine_snapshot_v142_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 144 | progress188/engine_snapshot_v142_candidate → progress189/engine_snapshot_v143_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 145 | progress189/engine_snapshot_v143_candidate → progress190/engine_snapshot_v144_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 146 | progress190/engine_snapshot_v144_candidate → progress191/engine_snapshot_v145_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 147 | progress191/engine_snapshot_v145_candidate → progress192/engine_snapshot_v146_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 148 | progress192/engine_snapshot_v146_candidate → progress193/engine_snapshot_v147_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 149 | progress193/engine_snapshot_v147_candidate → progress194/engine_snapshot_v148_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 150 | progress194/engine_snapshot_v148_candidate → progress195/engine_snapshot_v149_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 151 | progress195/engine_snapshot_v149_candidate → progress196/engine_snapshot_v150_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 152 | progress196/engine_snapshot_v150_candidate → progress197/engine_snapshot_v151_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 153 | progress197/engine_snapshot_v151_candidate → progress198/engine_snapshot_v152_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 154 | progress198/engine_snapshot_v152_candidate → progress199/engine_snapshot_v153_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 155 | progress199/engine_snapshot_v153_candidate → progress200/engine_snapshot_v154_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 156 | progress200/engine_snapshot_v154_candidate → progress201/engine_snapshot_v155_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 157 | progress201/engine_snapshot_v155_candidate → progress202/engine_snapshot_v156_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 158 | progress202/engine_snapshot_v156_candidate → progress203/engine_snapshot_v157_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 159 | progress203/engine_snapshot_v157_candidate → progress204/engine_snapshot_v158_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 160 | progress204/engine_snapshot_v158_candidate → progress205/engine_snapshot_v159_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 161 | progress205/engine_snapshot_v159_candidate → progress206/engine_snapshot_v160_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 162 | progress206/engine_snapshot_v160_candidate → progress207/engine_snapshot_v161_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 163 | progress207/engine_snapshot_v161_candidate → progress208/engine_snapshot_v162_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 164 | progress208/engine_snapshot_v162_candidate → progress209/engine_snapshot_v163_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 165 | progress209/engine_snapshot_v163_candidate → progress210/engine_snapshot_v164_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 166 | progress210/engine_snapshot_v164_candidate → progress211/engine_snapshot_v165_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 167 | progress211/engine_snapshot_v165_candidate → progress212/engine_snapshot_v166_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 168 | progress212/engine_snapshot_v166_candidate → progress213/engine_snapshot_v167_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 169 | progress213/engine_snapshot_v167_candidate → progress214/engine_snapshot_v168_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 170 | progress214/engine_snapshot_v168_candidate → progress215/engine_snapshot_v169_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 171 | progress215/engine_snapshot_v169_candidate → progress216/engine_snapshot_v170_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 172 | progress216/engine_snapshot_v170_candidate → progress217/engine_snapshot_v171_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 173 | progress217/engine_snapshot_v171_candidate → progress218/engine_snapshot_v172_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 174 | progress218/engine_snapshot_v172_candidate → progress219/engine_snapshot_v173_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 175 | progress219/engine_snapshot_v173_candidate → progress220/engine_snapshot_v174_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 176 | progress220/engine_snapshot_v174_candidate → progress221/engine_snapshot_v175_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 177 | progress221/engine_snapshot_v175_candidate → progress222/engine_snapshot_v176_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 178 | progress222/engine_snapshot_v176_candidate → progress223/engine_snapshot_v177_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 179 | progress223/engine_snapshot_v177_candidate → progress224/engine_snapshot_v178_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 180 | progress224/engine_snapshot_v178_candidate → progress225/engine_snapshot_v179_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 181 | progress225/engine_snapshot_v179_candidate → progress226/engine_snapshot_v180_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 182 | progress226/engine_snapshot_v180_candidate → progress227/engine_snapshot_v181_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 183 | progress227/engine_snapshot_v181_candidate → progress228/engine_snapshot_v182_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 184 | progress228/engine_snapshot_v182_candidate → progress229/engine_snapshot_v183_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 185 | progress229/engine_snapshot_v183_candidate → progress230/engine_snapshot_v184_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 186 | progress230/engine_snapshot_v184_candidate → progress231/engine_snapshot_v185_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 187 | progress231/engine_snapshot_v185_candidate → progress232/engine_snapshot_v186_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 188 | progress232/engine_snapshot_v186_candidate → progress233/engine_snapshot_v187_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 189 | progress233/engine_snapshot_v187_candidate → progress234/engine_snapshot_v188_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 190 | progress234/engine_snapshot_v188_candidate → progress235/engine_snapshot_v189_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 191 | progress235/engine_snapshot_v189_candidate → progress236/engine_snapshot_v190_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 192 | progress236/engine_snapshot_v190_candidate → progress237/engine_snapshot_v191_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 193 | progress237/engine_snapshot_v191_candidate → progress238/engine_snapshot_v192_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 194 | progress238/engine_snapshot_v192_candidate → progress239/engine_snapshot_v193_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 195 | progress239/engine_snapshot_v193_candidate → progress240/engine_snapshot_v194_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 196 | progress240/engine_snapshot_v194_candidate → progress241/engine_snapshot_v195_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 197 | progress241/engine_snapshot_v195_candidate → progress242/engine_snapshot_v196_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 198 | progress242/engine_snapshot_v196_candidate → progress243/engine_snapshot_v197_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 199 | progress243/engine_snapshot_v197_candidate → progress244/engine_snapshot_v198_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 200 | progress244/engine_snapshot_v198_candidate → progress245/engine_snapshot_v199_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 201 | progress245/engine_snapshot_v199_candidate → progress246/engine_snapshot_v200_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 202 | progress246/engine_snapshot_v200_candidate → progress247/engine_snapshot_v201_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 203 | progress247/engine_snapshot_v201_candidate → progress248/engine_snapshot_v202_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 204 | progress248/engine_snapshot_v202_candidate → progress249/engine_snapshot_v203_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 205 | progress249/engine_snapshot_v203_candidate → progress250/engine_snapshot_v204_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 206 | progress250/engine_snapshot_v204_candidate → progress251/engine_snapshot_v205_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 207 | progress251/engine_snapshot_v205_candidate → progress252/engine_snapshot_v206_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 208 | progress252/engine_snapshot_v206_candidate → progress253/engine_snapshot_v207_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 209 | progress253/engine_snapshot_v207_candidate → progress254/engine_snapshot_v208_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 210 | progress254/engine_snapshot_v208_candidate → progress255/engine_snapshot_v209_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 211 | progress255/engine_snapshot_v209_candidate → progress256/engine_snapshot_v210_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 212 | progress256/engine_snapshot_v210_candidate → progress257/engine_snapshot_v211_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 213 | progress257/engine_snapshot_v211_candidate → progress258/engine_snapshot_v212_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 214 | progress258/engine_snapshot_v212_candidate → progress259/engine_snapshot_v213_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 215 | progress259/engine_snapshot_v213_candidate → progress260/engine_snapshot_v214_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 216 | progress260/engine_snapshot_v214_candidate → progress261/engine_snapshot_v215_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 217 | progress261/engine_snapshot_v215_candidate → progress262/engine_snapshot_v216_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 218 | progress262/engine_snapshot_v216_candidate → progress263/engine_snapshot_v217_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 219 | progress263/engine_snapshot_v217_candidate → progress264/engine_snapshot_v218_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 220 | progress264/engine_snapshot_v218_candidate → progress265/engine_snapshot_v219_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | clearance.py | — |
| 221 | progress265/engine_snapshot_v219_candidate → progress266/engine_snapshot_v220_candidate | analyst_queue.py, clearance.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 222 | progress266/engine_snapshot_v220_candidate → progress267/engine_snapshot_v221_candidate | analyst_queue.py, clearance.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 223 | progress267/engine_snapshot_v221_candidate → progress268/engine_snapshot_v222_candidate | analyst_queue.py, clearance.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 224 | progress268/engine_snapshot_v222_candidate → progress269/engine_snapshot_v223_candidate | analyst_queue.py, clearance.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 225 | progress269/engine_snapshot_v223_candidate → progress270/engine_snapshot_v224_candidate | analyst_queue.py, clearance.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 226 | progress270/engine_snapshot_v224_candidate → progress271/engine_snapshot_v225_candidate | analyst_queue.py, clearance.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 227 | progress271/engine_snapshot_v225_candidate → progress272/engine_snapshot_v226_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 228 | progress272/engine_snapshot_v226_candidate → progress273/engine_snapshot_v227_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 229 | progress273/engine_snapshot_v227_candidate → progress274/engine_snapshot_v228_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 230 | progress274/engine_snapshot_v228_candidate → progress275/engine_snapshot_v229_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 231 | progress275/engine_snapshot_v229_candidate → progress276/engine_snapshot_v230_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 232 | progress276/engine_snapshot_v230_candidate → progress277/engine_snapshot_v231_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 233 | progress277/engine_snapshot_v231_candidate → progress278/engine_snapshot_v232_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | — | — |
| 234 | progress278/engine_snapshot_v232_candidate → progress279/engine_snapshot_v233_candidate | analyst_queue.py, discovery.py, evidence_bridge.py, formal.py, semantics.py | fidelity_gate.py | — |
| 235 | progress279/engine_snapshot_v233_candidate → progress280/engine_snapshot_v234_candidate | analyst_queue.py, clearance.py, discovery.py, evidence_bridge.py, fidelity_gate.py, formal.py, semantics.py | — | — |
| 236 | progress280/engine_snapshot_v234_candidate → progress281/engine_snapshot_v235_candidate | __init__.py, analyst_queue.py, discovery.py, evidence_bridge.py, fidelity_gate.py, formal.py, semantics.py | — | — |
| 237 | progress281/engine_snapshot_v235_candidate → progress282/engine_snapshot_v236_candidate | __init__.py, analyst_queue.py, discovery.py, evidence_bridge.py, fidelity_gate.py, semantics.py | proof_eligibility.py | — |

## Limitations of this genealogy
- Hash lineage proves identity/difference, not correctness, quality, or that a change caused any measured effect; no tests were run in Stage 3 and report test counts were not treated as improvement evidence.
- Regression classification: reports use 'regression' almost exclusively for regression tests added; no snapshot is labelled a regression by its own report in the material scanned, so none is classified regression here. Rejected = explicit DO NOT FREEZE / reviewed-and-rejected verdicts only (v3, v5, v6, v20; v8 review DO NOT FREEZE). The remaining ~220 progress reports also carry DO NOT FREEZE / NOT EVALUABLE / not-satisfied language (220/222 PROGRESS*_REPORT.md scanned contain at least one such marker), so 'unfrozen' applies broadly, not only to milestones.
- Unversioned ordering and the progress37 snapshot's pre-v2 position are inferred (mtime + shared parent); if wrong, only the first 3 transitions change.
- GitHub main early engine (19 files, 6450d520) was not re-fetched or hashed in Stage 3; its relation to decision_d/validation_v5 snapshots is unverified here. Live engine identity to v236 is verified by hash.
- Full per-snapshot hashes, parent reports, module stats and transitions are in RECOVERY_STAGE_3_SNAPSHOT_GENEALOGY.json beside this file.
