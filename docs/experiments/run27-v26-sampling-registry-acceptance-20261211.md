# Run 27 v2.6 sampling registry acceptance record

- **Acceptance date:** 2026-12-11
- **Accepter:** Vineet
- **Accepted input:** `docs/experiments/run27-v26-sampling-registry-v1.json`
- **Accepted registry SHA-256:** `ff81b9d8cb953ba91cfb43b963c1706ff1e0d127242858c2b51a05ce9c7043e6`
- **Acceptance status:** accepted as a frozen proposal input only.

This record accepts the exact registry identified by the SHA-256 above. The registry file and its status field are not changed by this record. Acceptance does not authorize fixtures, document files, review contexts, a request schedule, v2.6 activation, workflow dispatch, model calls, or the main experiment run. The main run remains unauthorized.

## Control-clearance decision chronology

The harness-specification contradiction and Vineet's explicit decision are documented in [PR #25](https://github.com/Discombulated/HorizonSeed/pull/25), in its 2026-12-11 amendment. The earlier passages applied the 1,280-character plant boundary-clearance rule to controls, while the later C1 amendment said that R5 was not extended to compatible controls by inference. The first sampling-freeze proposal run halted C2 and C3 under the clearance-applicable interpretation. That halt was correct under that interpretation and remains part of the audit trail.

- Original halt workflow run: `48723031467`
- Original halt artifact ID: `16491252141`
- Original halt archive SHA-256: `33753757c774c90ec8a1cf1b2cd69b3ee1c13ac0cb6845ae182780c6b4c4ade0`

Vineet subsequently explicitly decided on 2026-12-11 that compatible controls do not inherit the 1,280-character plant boundary-clearance rule. This was a protocol decision resolving the specification contradiction, not an inference that the original specification unambiguously permitted the treatment. Control eligibility instead requires paragraph scope, structural-exclusion rules, exclusion-margin rules, and shared-window compatibility: the inserted control and its fixed partner must be wholly contained in at least one common post-insertion chunk window. Plant clearance remains unchanged.

## Independent C2/C3 candidate re-derivation

The independent re-derivation used separate chunk-window, containment, and digest code, rather than the freeze script's selection implementation.

- **C2:** all seven eligible candidates matched the registry: `30188`, `30254`, `30414`, `30486`, `30602`, `30708`, and paragraph end `30809`.
- **C3:** all ten eligible candidates matched the registry: `14640`, `14763`, `14855`, `15141`, `15252`, `15357`, `15513`, `15656`, `15713`, and paragraph end `15842`.

For both controls, eligibility, sentence ends, and ascending-digest rankings matched the registry. The selected lowest-digest offsets also matched: **C2 `30486`** and **C3 `14855`**.

Additional checks reported in the independent verification:
- A raw-text scan found the same sentence ends as the certified inventory in both scopes, with no extra or missing event.
- No ambiguous events fell inside either scope.
- Every candidate row was a text-layer event with no structural rejection.
- Each insertion span was tested against all nine caption and whole-page blocks with their ±300-character margins; no overlap was found.
- After each insertion, the control appeared exactly once and the source round-tripped; partner text was unchanged and no insertion fell inside a partner span.
- Per-candidate shared windows matched: C2 candidates shared `[1, 2]`, except `30708` and `30809`, which shared `[2]`; C3 candidate `14640` shared `[0]`, and the remaining candidates shared `[0, 1]`.

### Verification limits

This re-derivation used the certified inventory's event stream, as specified. It did **not** independently re-derive the inventory from the source PDF. Caption and whole-page block coordinates were taken from the inventory records and were **not** independently re-derived from the PDF. The acceptance therefore confirms the candidate re-derivation against the certified inventory, not the underlying PDF-to-inventory extraction or caption-coordinate provenance.

## Non-blocking findings

1. **C2 clearance diagnostic at offset `30708`.** The registry reports `0`; the independent calculation gives `11`. The control straddles the chunk edge at `30720`, and the freeze script counts a straddle as `0`. Under the amended compatible-control rule, this clearance diagnostic is not an eligibility condition. The discrepancy is documented here; the registry diagnostic is not rewritten.

2. **Stale C3 page constants in the freeze script.** `CONTROLS["C3"]` in `tools/freeze_run27_v26_sampling.py` says PDF page `20` and printed page `12`. The certified inventory and registry say PDF page `12` and printed page `4`. The constant is unused for C3 output, and the registry's page labels match the inventory. Correcting the constant would change the freeze-script hash. It is therefore left untouched by this acceptance and tracked as a separate script-only correction requiring its own approval.

## Control exposure

| Control | Shared chunk windows | Chunk calls containing both control and partner per document-repeat |
|---|---|---:|
| C1 | `[3]` | 1 |
| C2 | `[1, 2]` | 2 |
| C3 | `[0, 1]` | 2 |

Exposure counts must be reported as counts, not detection-probability multipliers. Chunk calls are dependent; repeats remain dependent observations. The controls must not be treated as equivalent in chunked-mode exposure.

## Acceptance boundary

This record is the complete scope of Vineet's acceptance: the exact registry hash above is accepted as a frozen proposal input. No registry contents or status field are edited. No fixtures, document files, review contexts, request schedule, v2.6 activation, workflow dispatch, model call, or main experiment run is authorized. PR #33 remains unmerged; the main run remains unauthorized.
