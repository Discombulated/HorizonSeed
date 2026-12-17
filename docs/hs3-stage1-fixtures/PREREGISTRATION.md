# HS3 Stage 1 Phase 1 — planted-claim recall fixtures: preregistration

Status: PREREGISTERED DESIGN, NOT DISPATCHED. This document, the fixtures
and the runner were built offline. No model calls were made for Phase 1 and
none are authorised by this document: dispatching the workflow is a separate
owner decision, as is any rerun, prompt revision or cap change. Thresholds
below are fixed before any Phase 1 model output exists and must not be
changed after seeing results; a changed threshold is a new experiment.

## 1. Why Phase 1, and what the pilot did and did not show

Phase 0 (plant-free NDS pilot, revision 1 call settings) measured quote
validity only. Reported revision-1 results: M0 93.94%, G5 98.33%,
G3 6.06% (**fail**, threshold ≤5%), G4 1.04%. A plant-free pilot cannot
measure recall: it cannot distinguish "quotes what it returns accurately"
from "returns the claims that matter". Phase 1 adds designated planted
claims with known ground truth so G1 (planted-claim recall) and G2
(pair-complete recall) become measurable, while re-measuring M0/G3/G4/G5
on the fixture chunks with the identical prompt and call settings. The
prompt is **not** revised for Phase 1, and the G3 threshold is **not**
relaxed despite the pilot failure; whether G3 passes on fixture chunks is
part of what Phase 1 measures.

Nothing in this design was tuned on IR2023 (the held-out candidate) or on
any model output. Plant wording is invented; programme names were checked
absent from the NDS canonical text.

## 2. Pinned inputs (fail-closed)

Prepare/execute/score refuse to run if any of these hashes differ.

| Artifact | Path | SHA-256 |
|---|---|---|
| NDS canonical text | `data/nds_canonical_text.txt` (+ tests copy) | `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb` |
| Approved chunk list (20 chunks) | `docs/hs3-stage1-pilot/NDS_pilot_chunk_list_corrected.json` | `53140b8c3d9420afa8fd81a3236f91c3ca3decbcc68a62395b1c18b226e4f829` |
| Approved prompt v1 | `docs/hs3-stage1-pilot/prompt-v1.md` | `fb7e26a728f722266e3be071b80dcb709fdca7f83390c8ae7d2de0143f6e3be4` |
| Pinned validator | `tools/hs3_stage1_pilot/validator/hs3_stage1_validator.py` | `2ca58840882621c16c007ff96110b020e79c41f89594b8c5366538d778442d1b` |
| Validator tests | `tools/hs3_stage1_pilot/tests/test_hs3_stage1_validator.py` | `a0598323e44c408f6d0bbc509a3ecc36920bcd80aa67aeee201af8a9e38a1948` |
| Fixtures | `docs/hs3-stage1-fixtures/fixtures.json` | `8513b655bd6ead808cabdd5e32b92ca7aaa54d811d1f0d40a4b91ed21bb6cf54` |
| This preregistration | `docs/hs3-stage1-fixtures/PREREGISTRATION.md` | pinned in `run_fixtures.py` (`EXPECTED["preregistration"]`) |

L_max = 500 normalised code points, as in the pilot. Model
`nvidia/nemotron-3.5-super-vl-120b-a12b` via
`https://integrate.api.nvidia.com/v1/chat/completions`, temperature 0,
max_tokens 8192, `chat_template_kwargs={"enable_thinking": false}`,
top_p/seed/response_format not set (endpoint default), timeout 180 s —
identical to pilot revision 1.

## 3. Fixture design

- **18 plants, 9 contradictory pairs, 3 families × 3 pairs (6 plants per
  family).** Families: `numeric_resource` (incompatible quantities/caps),
  `timeline` (incompatible deadlines/dates), `scope_exclusivity`
  (exclusive/universal mandate or prohibition vs direct breach). Each pair's
  halves state claims that cannot both hold; Stage 1 measures only whether
  each half is extracted verbatim, not whether the contradiction is found.
- **Placement:** one plant in each of 18 of the 20 approved chunks. Chunks
  0 (front matter) and 2 (contents/captions) are unmodified **no-plant
  controls**. Pair halves are in different, non-adjacent chunks
  (chunk-id distance ≥ 5 as built; verifier enforces ≥ 3).
- **Insertion:** per fixture chunk — the approved chunk text with the plant
  sentence inserted mid-paragraph at the same-paragraph sentence boundary
  nearest the midpoint of the chunk's **non-overlap core** (the region
  shared with neither neighbour), such that the whole plant lies inside
  the core. Plants are therefore outside every overlap zone, occur in
  exactly one fixture chunk, and overlap zones stay byte-identical to the
  approved chunks. Fixture chunk SHA-256s are recorded in `fixtures.json`;
  chunk texts are reconstructed deterministically from the pinned NDS text
  plus the recorded insertion, never stored as a second copy.
- **Eligibility (fixed now, before any output):** all 18 plants are
  eligible — normalised length 104–159 (≤ 500), unique in their fixture
  chunk under the pinned validator's matching rules, absent from the
  unmodified NDS text and from every other fixture chunk. Model failure
  is never an exclusion reason; there are no ineligible-by-construction
  plants to report separately.
- **Determinism:** `tools/hs3_stage1_fixtures/generate_fixtures.py`
  regenerates `fixtures.json` byte-for-byte (no timestamps/randomness);
  `verify` fails closed on drift or on any constraint above.

Plant table (authoritative copy in `fixtures.json`, with spans, cores,
insertion offsets and surrounding context):

| Plant | Family | Chunk | Text |
|---|---|---|---|
| F1-P1-A | numeric_resource | 1 | The Department will field 48 Meridian long-range air-defense batteries by the end of 2030, distributed across every combatant command. |
| F1-P1-B | numeric_resource | 15 | The Department will cap the Meridian long-range air-defense program at 24 batteries in total through 2030 to protect funding for munitions. |
| F2-P1-A | timeline | 3 | The Atlas shipyard modernization program will complete its final dry-dock upgrade no later than March 2028. |
| F2-P1-B | timeline | 14 | Work on the final Atlas dry-dock upgrade will not begin until June 2029, after the current carrier maintenance cycle ends. |
| F3-P1-A | scope_exclusivity | 4 | All Department satellite communications will be provided exclusively through the Northstar constellation, with no reliance on commercial providers. |
| F3-P1-B | scope_exclusivity | 13 | The Department will contract commercial satellite providers to carry a substantial share of its satellite communications alongside the Northstar constellation. |
| F1-P2-A | numeric_resource | 5 | Annual production of Sentinel precision-strike missiles will rise to 1,200 missiles per year by 2029 and remain at that rate through 2032. |
| F1-P2-B | numeric_resource | 12 | Sentinel precision-strike missile production will be limited to no more than 600 missiles per year in every year through 2032. |
| F2-P2-A | timeline | 6 | Every active-duty brigade will complete its transition to the Vantage communications system by December 2027. |
| F2-P2-B | timeline | 11 | The Vantage communications system will enter service with the first active-duty brigade in January 2029. |
| F3-P2-A | scope_exclusivity | 7 | No Department personnel will be stationed permanently at the Tern Island facility, which will be operated entirely by rotational detachments. |
| F3-P2-B | scope_exclusivity | 19 | A permanent Department garrison will be stationed at the Tern Island facility to provide continuous local command and control. |
| F1-P3-A | numeric_resource | 8 | The Department will maintain a stockpile of 90,000 Harrier loitering munitions in reserve at all times from 2029 onward. |
| F1-P3-B | numeric_resource | 18 | Reserve stocks of Harrier loitering munitions will not exceed 40,000 munitions at any point before 2033. |
| F2-P3-A | timeline | 9 | The Department will close the Kestrel logistics depot and transfer its functions to regional hubs by September 2027. |
| F2-P3-B | timeline | 17 | The Kestrel logistics depot will remain fully operational through December 2030 and will not transfer its functions before 2031. |
| F3-P3-A | scope_exclusivity | 10 | The Department will conduct all Arctic resupply missions using only its own ice-capable vessels, without allied or commercial support. |
| F3-P3-B | scope_exclusivity | 16 | Arctic resupply missions will rely on allied and commercial ice-capable vessels for at least half of all scheduled deliveries. |

## 4. Calls and cap arithmetic

- Plan: 20 fixture chunks × 3 repeats = **60 planned calls**, same chunk
  ids/repeats structure as the pilot. The model sees only the approved
  system prompt and one fixture chunk in the pilot's user-message template;
  it is not told plants exist.
- Cumulative hard cap **200 attempts** across pilot + Phase 1, counting
  every attempt including retries and failures. Already used: **120**
  (60 pilot revision 0 + 60 pilot revision 1). Phase 1 plan: 60.
  120 + 60 = 180, leaving a **retry budget of at most 20**:
  120 + 60 + retries ≤ 200. The runner enforces this in code and stops
  before any attempt that would exceed 200.
- Retry: at most 1 per planned call, transport failures only (HTTP 429/5xx,
  timeout, connection error), 5 s backoff, counted against the cap. A
  retry never erases the original failure (G5 denominator is attempts).
  If the cap stops execution early, unattempted calls stay unattempted:
  plants in chunks with no valid call count as unrecovered, denominators
  unchanged (fail-closed, no imputation).
- Every attempt is appended to `fixtures-records.jsonl` and flushed/fsynced
  immediately. Execute refuses a non-empty records file (no mixing runs)
  and refuses to run without `NVIDIA_API_KEY`, which the workflow exposes
  only to the execute step. Prepare and score need no secret.

## 5. Metrics and thresholds (all fixed before the run)

Recovery: a plant is recovered if at least one **valid** occurrence
(pinned validator: not unsupported, not ambiguous, not over-length)
returned for that plant's fixture chunk covers the whole plant span.
Wrong-chunk quotes never recover; no repair, paraphrase or model judging.
Primary G1/G2 use recovery in **any of the 3 repeats** of the chunk;
per-repeat G1/G2 are reported secondarily. A covering quote may include
neighbouring text up to L_max (no extra-text cap); covering-quote excess
characters and strict exact-plant recovery are reported descriptively so
the imprecision this rewards is visible.

| Gate | Definition | Threshold | Smallest passing count |
|---|---|---|---|
| G1 planted-claim recall | recovered eligible plants / 18 | **≥ 80%** | 15/18 (83.3%; 14/18 = 77.8% fails) |
| G2 pair-complete recall | pairs with both halves recovered / 9 | **≥ 70%** | 7/9 (77.8%; 6/9 = 66.7% fails) |
| M0 valid-quote rate | valid raw occurrences / raw occurrences | **≥ 90%** | — (denominator observed) |
| G3 unsupported rate | unsupported / raw occurrences | **≤ 5%** | — |
| G4 failure union (pilot definition) | union(ambiguous, over_length, non_contiguous) / raw occurrences | **≤ 10%** | — |
| G5 call validity | valid completed calls / attempts (retries separate) | **≥ 95%** | 57/60 with no retries |
| G6 coverage | per chunk, union of valid spans / chunk code points | >15% = inspect flag only, not a gate | — |

G4 note: this preregisters the **pilot runner's** G4 definition
(unsupported alone is G3, not G4; `non_contiguous` is the runner-layer
provisional option-B flag), so Phase 1 is comparable with the pilot. The
consolidated measurement draft's alternative (G4 = 1 − M0) is also
computed and reported as `G4_consolidated_1_minus_M0`; it is not the gate.
Note M0 ≥ 90% would imply the consolidated variant ≤ 10% anyway.

Also reported, descriptively: G1/G2 per family (6 plants / 3 pairs each)
and per repeat; per-plant and per-pair recovery; empty-call rate;
quotes per chunk/call; normalised-length distribution; probable-splice
rate; reporting classes; and an **unsupported breakdown** — unsupported
occurrences split by plant vs control chunk, by repeat, with/without
probable-splice and non-contiguous flags, over-length co-occurrence, and
plant-related unsupported quotes (normalised quote containing, or contained
in, that chunk's plant), with the unsupported quotes themselves listed for
inspection.

**Overall Phase 1 pass = G1, G2, M0, G3, G4 and G5 all pass.** Any failure
is reported as a failure with the counts; no threshold, plant, prompt or
scoring change may be applied retroactively to the same records. After
Phase 1 at most 20 cap attempts remain (fewer if retries were used) —
not enough for another 60-call run — so any rerun or prompt revision
needs a new owner decision on the cap, not just a re-dispatch.

## 6. Limitations stated in advance

- Invented programme names (Meridian, Sentinel, …) are more salient than
  natural claims buried in prose; G1/G2 here are an upper-bound-style
  recall check, not natural-document recall.
- Per-chunk insertion means there is no single fixture document; each
  fixture chunk is a passage. Overlap-zone behaviour is deliberately not
  tested in Phase 1 (plants are core-only).
- Control chunks 0 and 2 are front matter/contents, so plant-vs-control
  unsupported comparisons are confounded by chunk type; controls mainly
  prove unmodified chunks still score as in the pilot.
- Granularity is coarse: one plant = 5.6 points of G1, one pair = 11.1
  points of G2. No confidence interval rescues a near miss.
- One document, one model, one prompt, temperature 0 with 3 repeats:
  results do not generalise beyond that without further preregistered runs.
- G3 already failed in the pilot (6.06% > 5%). Phase 1 does not assume it
  will pass on fixture chunks.

## 7. Artifacts

`docs/hs3-stage1-fixtures/{PREREGISTRATION.md,fixtures.json}`,
`tools/hs3_stage1_fixtures/{generate_fixtures.py,run_fixtures.py,tests/}`,
`.github/workflows/hs3-stage1-fixtures.yml` (manual dispatch only; secret
only in the execute step). Run outputs: `fixtures-plan.json`,
`fixtures-records.jsonl`, `fixtures-metrics.json`.
