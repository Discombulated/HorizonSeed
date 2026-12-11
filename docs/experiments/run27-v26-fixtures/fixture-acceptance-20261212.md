# Fixture Acceptance Record

**Date:** 2026-12-12  
**Accepter:** Vineet  
**Status:** ACCEPTED

## 1. Acceptance

Vineet accepts the 54 fixture documents on branch `artifacts/run27-v26-fixtures` at commit `ddff707d2161444d286efcb3782932e72030ccbe`.

The accepted fixture set contains 54 documents: 50 plants, controls C1, C2 and C3, and one baseline. The manifest is `manifest.json`, with SHA-256:

`b3f3b613cc506a5c417cae7eba29b48dc62516fc2443752e5df661036580adf7`

The accepted per-document hashes are the entries in `manifest.json` and `hashes.txt` at that commit. This record does not redefine or replace those hashes.

## 2. Verification record

### Agent verification

The fixture build was checked using the independent JavaScript verification implementation. Two builds from scratch produced identical document hashes. All 54 remote document fetches matched the reconstructed content and expected hashes (54 of 54).

### Independent reference build

Vineet's independent reference build matched all 54 document hashes, with zero mismatches. Its hash table was formatted differently from `hashes.txt`, so the table digests differ: `f618d3279a36f058c38969d958bb20d9265feb91a0aa8edf43025f786ab4395c` for the reference table and `3e72a11ab1c277d3114c98cf2688e1f6592cfe737bb735ff985e6d1c0364f029` for `hashes.txt`. This is a format difference, not a content difference: the 54 per-document hashes match.

### Committed Python verifier

Vineet ran the committed verifier with the following command, from `docs/experiments/run27-v26-fixtures/`, in a full checkout of `artifacts/run27-v26-fixtures` at commit `ddff707d2161444d286efcb3782932e72030ccbe`:

```sh
python3 -I verify_fixtures.py
```

Output:

```json
{"counts": {"baseline": 1, "control": 3, "plant": 50}, "max_characters": 63139, "status": "PASS", "unique_hashes": 54}
```

**Exit status:** 0.

Two tampering negative tests each exited 1 as expected:
- Changing one character in a plant document.
- Replacing C2 with the baseline text.

**Environment requirement:** the checkout must contain pinned production-source commit `58431f3…`, which the verifier reads through `git show`. A shallow checkout that does not contain this commit is not a valid verification environment.

## 3. Long-line limitation

Inserted plant sentences sit mid-line. The `line_length_containing_insertion` medians are P1: 137 characters, P2: 184 characters, and P3: 218 characters; the maximum is 228 characters. Typical body lines are about 92–100 characters. The canonical text has 10 lines over 140 characters out of 1,178.

The controls have these insertion-line lengths: C2 is 165 characters, C3 is 146 characters, and C1 is 66 characters because it is a separate paragraph.

This is a documented limitation, not a reason to alter fixtures, placements or the frozen protocol. Option B (wrapping) is not reopened.

## 4. Pre-registered reporting constraints

- Primary analysis is within-family distance effects only. No cross-family detection comparisons.
- Report `line_length_containing_insertion` descriptively for every placement. Do not use it as a post-hoc exclusion or adjustment rule.
- Report C1 separately from C2 and C3, because its insertion form and chunk exposure differ.

## 5. Boundary

This record authorizes none of the following: Stage 2, review contexts, prompt rendering, a request schedule, v2.6 activation, workflow dispatch, model calls or the main run.

No fixture, hash, manifest, registry, script, test or workflow is changed by this acceptance record. No merge, workflow dispatch, model call, NVIDIA API use, prompt rendering, request scheduling, review-context construction, v2.6 activation or main run is authorized.
