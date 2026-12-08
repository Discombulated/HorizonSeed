# Run 27 v2.6 post-exclusion inventory delta

Final inventory run: 48161561837, commit b073e3557b48fadb9e4901d2035e16dead07416b.
Baseline: 3,252 candidate records / 271 unique boundary events; provisional inventory SHA-256 50504a22c627a9a48eeab9c6ad71982ab7a6b10e2e81f8b72cfa55f197662817.
Final candidate-set SHA-256: 5e5add850fe8f1c32f187f5895bf7df92bf8cc93c0360998cc6010a6e016407b.

| Cell | Considered | Eligible before | Eligible after | Δ eligible | Caption-margin rejections | Geometry failures reclassified | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| P1/same_paragraph | 435 | 11 | 6 | -5 | 64 | 59 | eligible |
| P1/same_chunk | 435 | 67 | 46 | -21 | 64 | 43 | eligible |
| P1/adjacent_chunks | 435 | 114 | 88 | -26 | 64 | 38 | eligible |
| P1/far | 435 | 35 | 32 | -3 | 64 | 61 | eligible |
| P2/same_paragraph | 435 | 8 | 5 | -3 | 64 | 61 | eligible |
| P2/same_chunk | 435 | 108 | 81 | -27 | 64 | 37 | eligible |
| P2/adjacent_chunks | 435 | 100 | 69 | -31 | 64 | 33 | eligible |
| P2/far | 435 | 24 | 21 | -3 | 64 | 61 | eligible |
| P3/same_paragraph | 435 | 0 | 0 | +0 | 64 | 64 | INFEASIBLE |
| P3/same_chunk | 435 | 71 | 64 | -7 | 64 | 57 | eligible |
| P3/adjacent_chunks | 435 | 168 | 111 | -57 | 64 | 7 | eligible |
| P3/far | 435 | 0 | 0 | +0 | 64 | 64 | INFEASIBLE |

Every cell retained 435 considered events. Candidate records remained 3,252 and unique boundary events remained 271. The merged-block exclusion rule reclassified 64 candidate-boundary events per cell. For each cell, the eligible-pass loss and geometry-failure reclassification reconcile exactly; all other rejection-rule counts are unchanged.

P3 same-paragraph and far remain zero and are explicitly **INFEASIBLE**. No thresholds, margins, partners, bins, or structural rules were changed. No fixtures, contexts, or model calls were made.

## Audit limitation

The inventory computation completed successfully. The first post-run comparator then stopped before artifact upload because it incorrectly compared 435 considered punctuation events with 271 candidate-boundary records per cell. This report is reconstructed from the completed Actions job's aggregate JSON log and the pinned baseline. The full candidate-level inventory JSON was not retained as an artifact. No second inventory execution was performed.
