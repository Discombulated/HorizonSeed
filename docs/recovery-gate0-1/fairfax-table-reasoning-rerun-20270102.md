# Fairfax source rerun — 2027-01-02

## Result

A fresh offline run was performed against the original Fairfax County Public Library FY2023 performance-measures PDF using the integrated pipeline from recovery-branch code commit `a5bf9fd7406de3fd8b67877db8c743e8dc4a8633`.

The downloaded source is byte-for-byte the same source recorded in the historical run:

- Source URL: https://www.fairfaxcounty.gov/budget/sites/budget/files/assets/documents/fy2023/adopted/pm/52_pm.pdf
- Source size: 161,439 bytes
- Source SHA-256: `472bf3352e975450096fbf5c056dcfda84e9c01d6b7447acd1cd502e347620ca`
- Frozen protocol SHA-256: `e2304e740e33c89c4814713e3f524a4bd86253cd664190c40476fdcba7501568`
- Pipeline: `analyse-integrated`; offline; zero model calls
- New run ID: `80f0a714b00abc37a8e6870b77949de0af8f96ef69c3d208ab06174b7379d287`
- New output SHA-256: `c066dc787c9d1c15aa18e39ca64ef04581ce69e1fd8cffc59052625252ef5eaf`
- Runtime: CPython `3.11.0rc1`; Poppler `22.02.0`

## Before / after

The historical output was generated with CPython 3.11.16 and Poppler 26.09.0. The new run used the versions above, so this is a same-source, same-protocol comparison, but **not a fully controlled runtime comparison**. Extracted-text hashes differ. Do not attribute every output difference exclusively to the code change.

| Measure | Historical run | New run |
|---|---:|---:|
| Table observations | 233 | 233 |
| Geometry matched | 209 / 233 | 209 / 233 |
| Claims | 10 | 10 |
| Graph nodes | 29 | 11 |
| Graph edges | 12 | 3 |
| Kernel checks | 37 | 28 |
| Kernel UNKNOWN | 37 | 28 |
| Table comparisons emitted | 8 | 0 |
| Evaluated table pairs | 9 | 0 |
| Table adversarial comparisons | 9 | 0 |
| Intelligence findings | 8 | 0 |
| Table abstentions | 104 | 113 |
| Discoveries | 0 | 0 |

## What changed and why

The eight historical table findings were all `plan_actual_variance` candidates, not verified contradictions. Inspection of the referenced observations shows that **every one of the eight pairs lacked all four required semantic fields**: institution, definition, denominator, and basis.

The recovery-branch change now treats missing semantic fields as blockers. Those eight comparisons are therefore not emitted, and the nine downstream table-adversarial comparisons disappear because there are no eligible table comparisons to challenge. Nine additional abstentions record the missing-context block.

This is the intended fail-closed behavior: a numerical difference is not promoted into an analyst-facing finding when the engine cannot establish that the compared values share the same meaning and basis.

## Honest assessment

- **Noise reduction on this document:** demonstrated at the candidate-output layer: 8 table variance candidates and 9 downstream table comparisons were reduced to zero.
- **Substantive discovery:** not demonstrated. The run still produced zero discoveries and zero intelligence findings.
- **Precision improvement:** not established. Suppressing candidates is not evidence that the remaining system has higher measured precision.
- **Recall risk:** unresolved. The engine may now abstain on comparisons whose semantic context could be recovered from nearby text, headers, definitions, or footnotes. That context-recovery capability is the next engineering problem.
- **Geometry:** the same 209/233 geometry-match count was observed, but different Poppler versions mean this is not a strict binary-identical extraction comparison.
- **Release:** this is development evidence only. No production or validation claim follows.

## Preserved artifacts

- Raw output: `validation/artifacts/fairfax-table-reasoning-rerun-20270102-output.json`
- Run record: `validation/artifacts/fairfax-table-reasoning-rerun-20270102-run.json`
- Historical output and historical run record were not modified.

The run record reports that Git metadata was unavailable inside the isolated execution environment. The source snapshot used was independently resolved from GitHub to code commit `a5bf9fd7406de3fd8b67877db8c743e8dc4a8633`. The CI run for that code commit passed Python 3.11, Python 3.12, and Docker jobs: https://github.com/Discombulated/HorizonSeed/actions/runs/53193994051
