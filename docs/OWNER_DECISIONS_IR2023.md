# Owner decisions — IR2023 freeze / held-out / protocol sign-off

Purpose: put the three open Stage 1 governance decisions in front of the
owner (Vineet) as explicit, signable choices. **Nothing in this document
decides anything by itself.** Until a box is signed and dated by the
owner, the current state below governs and no fixture, model call,
dispatch, or tuning on IR2023 is authorised by this file.

## Current governing state (recorded 2026-12-17; verify before signing)

- **No freeze is approved.** The earlier `FROZEN_CANONICAL` label was
  withdrawn; 600 was a boundary-test value, not a chosen `L_max`.
  The corrected Draft 0.4 registry/normalisation amendment governs as an
  amendment only — it is not the full protocol or a single source
  (Docs artifact rev 44 governs if differing).
- IR2023 canonical text was reproduced (263,452 code points,
  SHA-256 `b9b90538…927cbd83` as recorded; full hash to be re-verified
  against the artifact at signing time — do not sign against a truncated
  hash) and span map v11 was reviewed, but neither is frozen.
- **Held-out designation unresolved.** Prior development use of IR2023 is
  not established either way. Using its contents to tune design,
  validator, prompt, thresholds, or fixtures would contaminate any
  future held-out test.
- **Protocol unsigned.** Pilot parameters were settled for the pilot
  (L_max 500, 200-call hard cap across prompt versions, G3 ≤5%, G4 ≤10%,
  G5 ≥95%, G6 flag-only; cap now 180/200 used, 20 attempts remain), and
  the pilot's G3 gate **failed** on reported rev1 figures. Those pilot
  decisions do not sign the Stage 1 protocol, freeze IR2023, or
  designate it held-out.
- Prompt/chunk approval state is its own record (see `ENGINE_README.md`
  hash provenance); signing below does not silently update any expected
  hash, merge PR #38, or dispatch anything.

## Decision A — Canonical freeze

Freezing means: the exact canonical bytes, span map, registries
(ignorable allowlist {U+0007, U+0008, U+200B} + pinned 25-code-point
White_Space registry), and normalisation rules become immutable inputs;
any change creates a new version and invalidates results computed
against the old one.

- [ ] **A1. Freeze now.** Artifact: __________  Full SHA-256: __________
      Span map version/hash: __________  Registry amendment hash: __________
- [ ] **A2. Do not freeze yet.** Reason / what must happen first: __________
- [ ] **A3. Freeze a different artifact** (name it): __________

Consequence of A1: downstream fixtures/runs may cite the frozen hash;
consequence of A2/A3: no result may be described as computed against a
frozen canonical text.

Owner signature: __________  Date: __________

## Decision B — Held-out designation

Held-out means: IR2023 (or the named document) is reserved for final
evaluation only. Nobody tunes design, validator, prompt, thresholds, or
fixtures on its contents; any prior exposure is declared below so the
strength of the claim is honest.

- [ ] **B1. Designate IR2023 held-out**, with prior-exposure declaration:
      ☐ never used for tuning  ☐ used as follows: __________
- [ ] **B2. IR2023 is a development document** (tuning allowed; it can
      never afterwards be presented as held-out evidence).
- [ ] **B3. Designate a different held-out document**: __________
      (IR2023 then defaults to B2 unless stated otherwise.)
- [ ] **B4. Defer** — IR2023 remains untouched for tuning until decided
      (current state; safest default).

Consequence: B1/B3 make a future held-out claim possible only if the
declaration is accurate; B2 permanently removes that claim for IR2023.

Owner signature: __________  Date: __________

## Decision C — Protocol sign-off

Signing means: the named protocol version (gates G1–G6 definitions,
thresholds, call budget, stop/proceed rules, validator version) is the
approved measurement contract; results are reported against it as
written, including failures (as G3 was).

- [ ] **C1. Sign protocol version:** __________  Hash: __________
      Call budget authorised by this signature: ______ attempts
      (cap arithmetic must fit 180/200 used + this budget ≤ approved cap,
      or a new cap is stated here explicitly: __________)
- [ ] **C2. Sign with amendments** (attach/list): __________
- [ ] **C3. Do not sign yet.** Open items: __________

Signing C does not by itself authorise dispatch, fixtures, or model
calls unless the budget line above says so in so many words; each of
those remains its own gate unless explicitly bundled here.

Owner signature: __________  Date: __________

## Decision D — Local/open-model enablement (separate gate)

The demo engine now contains a disabled-by-default Ollama /
OpenAI-compatible client (`horizonseed_engine/model_client.py`) with
exact model-identity checking and metadata-only identity logging.
`/analyse` remains offline regardless of config. Enabling the client
for explicit caller use, and separately wiring extraction to it, are
owner decisions — not implied by A/B/C above.

- [ ] **D1. Keep disabled** (current state).
- [ ] **D2. Enable for explicit local caller use only**: provider ______,
      exact model id ______, endpoint loopback ☐ / remote (terms +
      retention + consent reviewed: __________) ☐.
- [ ] **D3. Wire into extraction** — requires its own design note
      (validator, budget, failure handling) approved before any call.

Owner signature: __________  Date: __________

## After signing

Record the signed choices (with full hashes) in the governing record,
update `ENGINE_README.md` / `docs/PRODUCTION_READINESS.md` status lines
in the same change, and keep this file as the decision trail. If a
signed choice conflicts with an earlier record, the signed choice wins
and the conflict is noted — records are never silently merged.
