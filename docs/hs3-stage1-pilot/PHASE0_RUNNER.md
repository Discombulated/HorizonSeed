# HS3 Stage 1 pilot runner — Phase 0 handoff (PR #38)

Status: revision 1 fix complete locally, verified offline, **not dispatched**.
Dispatch/merge remain parent/owner decisions.

## Revision 1 (of max 2) — run 50028861944 failure and fix

Run 50028861944: 60/60 HTTP 200, every call `finish_reason=length`,
`reasoning_tokens=4096` exhausting `max_tokens=4096`, `content` null. Cause:
reasoning was on by endpoint default (NVIDIA NIM reference for
`nvidia/nemotron-3.5-super-vl-120b-a12b`: `reasoning_effort` default `high`;
`none` disables; `chat_template_kwargs` optional, "prefer reasoning_effort").
Fix, call settings only — prompt/chunk bytes unchanged:

- Request body now sends `chat_template_kwargs={"enable_thinking": false}`
  (raw-HTTP top-level field; OpenAI SDK spelling is
  `extra_body={"chat_template_kwargs": ...}`). This parameter is proven live
  in this repo for Nemotron-120B (`app.py` judge path: clean JSON ~110
  tokens; Run 27 extraction also used it).
- `reasoning_effort` deliberately **not** sent: `app.py` records
  `"reasoning_effort": "none"` causing `BadRequestError` on this endpoint,
  despite current NVIDIA docs listing it. Proven parameter only; do not add
  the second knob without a test call counting against the cap.
- `max_tokens` 4096 → 8192 headroom if any reasoning leaks.
- Records/metrics now capture `reasoning_tokens`,
  `reasoning_content_chars`, `content_is_null`, finish-length counts.
  Parsing still reads `content` only, strict, no repair; content-null /
  finish-length calls remain invalid for G5.
- Cumulative cap enforced in code: `PRIOR_ATTEMPTS=60`, cap 200, **140
  remain**. A 60-call rerun plus retries must fit in 140; one further
  revision (max 2 total) would have at most 80 minus retries.
- Local verification: 100 tests OK (81 validator + 19 runner, incl. two new
  reasoning-exhaustion regressions); `prepare` OK, plan revision=1,
  prior=60, cap_remaining=140. No model calls made for this fix.

Prepared 2026-12-17 on branch `hs3-stage1-pilot-runner` (local checkout; the
remote PR #38 head may differ — verify file-by-file before dispatch, see §3).

## 1. What was fixed

- Approved artifacts copied byte-exact: prompt `fb7e26a7…e3be4`, chunk list
  `53140b8c…f829` (owner-approved in chat 2026-12-17). `EXPECTED` in the runner
  now pins these hashes.
- System-prompt extraction preserves internal spaces/newlines, verifies the
  extracted text starts "You extract claims from", contains no `claimsfrom`,
  rule 4 = 500, rule 5 = every distinct claim.
- `reasoning_mode` workflow input removed entirely. Reasoning is set OFF in
  the runner (revision 1, above); top_p, seed and response_format are not
  set, endpoint default.
- Python pinned to 3.12 in all three workflow jobs.
- Duplicate top-level validator `tools/hs3_stage1_pilot/hs3_stage1_validator.py`
  deleted (byte-identical to the nested pinned copy). Nested validator
  `2ca58840…2d1b` and its tests `a0598323…1948` unchanged.
- prepare: verifies all pinned hashes fail-closed (NDS both copies, prompt,
  chunk list, validator, validator tests), regenerates chunks from the NDS text
  and requires equality with the approved chunks, writes a 60-call plan
  (20 chunks × 3) carrying prompt/chunk/validator hashes, model string and
  call settings.
- execute: fails before any call if `NVIDIA_API_KEY` is unset; cumulative
  hard cap 200 attempts counting retries and the 60 prior attempts; every attempt — success or error — is appended to
  `pilot-records.jsonl` and flushed/fsynced immediately (error records were
  previously missing from the jsonl); retry max 1, transport failures only
  (HTTP 429/5xx, timeout, connection error), 5 s backoff; each record carries
  response_model, http_status, finish_reason, usage, started/finished UTC
  timestamps, attempt index, chunk/prompt hashes and call settings. Refuses to
  append to a non-empty records file (no mixing runs).
- score: reads `pilot-records.jsonl`; pinned validator per raw occurrence plus
  a runner-layer `non_contiguous` flag (validator unmodified). G4 =
  union(ambiguous, over_length, non_contiguous) / raw occurrences, with
  numerator/denominator/rate in `metrics.json` and identical console output.
  Also M0, G3, G5, per-chunk metrics, G6 half-open union coverage (overlaps
  once, >15% = inspect flag only), empty-call rate, quotes/chunk, reporting
  classes, probable-splice rate, overlap-excluded (duplicate-span-removed) M0,
  and the decision band: M0 <80% stop, 80–90% permit prompt revision (max 2),
  ≥90% with G5 ≥95% proceed to fixture approval; ≥90% with G5 <95% = hold.
- `non_contiguous` (provisional, option B): unsupported occurrence with an
  explicit omission marker (`...`, `…`, `[...]`, `[omitted]`), or coverable by
  ≥3 disjoint in-chunk fragments (≥3 words each, ≥80% of quote words covered).
  Independent boolean per occurrence; multi-failure occurrences count once in
  the G4 union. Unsupported alone counts in G3, not G4.
- New runner tests `tools/hs3_stage1_pilot/tests/test_run_pilot.py` (17 tests).
  The pinned `EXPECTED["tests"]` hash refers to the validator tests file only.

## 2. Local verification (2026-12-17, no network, no model calls)

- `prepare`: OK — all hashes verified, chunk regeneration equals approved
  20 chunks, system prompt verified, plan = 60 calls,
  model `nvidia/nemotron-3.5-super-vl-120b-a12b`.
- Validator tests: 81 ran, OK.
- Runner tests: 17 ran, OK (prompt extraction incl. `claimsfrom` regression,
  prepare plan/hashes, missing-key refusal, 429-retry with error record in
  jsonl, 400 not retried, cap counting, non_contiguous marker/fragment cases,
  synthetic score, G6 union, decision bands).
- Simulated score on synthetic records (6 quotes: 1 valid, 1 plain unsupported,
  1 marker splice, 1 fragment splice, 1 over-length, 1 ambiguous; plus an
  empty call, an error record and an unparseable record): M0 1/6, G3 3/6,
  G4 4/6 (non_contiguous 2, over_length 1, ambiguous 1), G5 2/4,
  empty-call rate 1/2, decision "stop (M0 < 80%)" — as hand-counted.
- `execute` with no `NVIDIA_API_KEY`: exits 1 with a clear message, creates
  no records file.

## 3. Files to put on PR #38 (browser upload checklist)

The local branch commit does not contain several required files (they are
untracked locally and may or may not already be on the remote PR). For each
path below: check the PR's Files changed / branch contents; upload or replace
any that are missing or whose SHA-256 differs. Delete
`tools/hs3_stage1_pilot/hs3_stage1_validator.py` on the PR if present
(duplicate of the nested pinned validator). Do **not** upload unrelated local
untracked work (engine/demo/Docker files etc.).

| Path | SHA-256 |
|---|---|
| `.github/workflows/hs3-stage1-pilot.yml` | `e9803e8e2ac497ab13a2718370bb938708c57725d77c26e8a4b93b46d5a7e06f` |
| `docs/hs3-stage1-pilot/prompt-v1.md` | `fb7e26a728f722266e3be071b80dcb709fdca7f83390c8ae7d2de0143f6e3be4` |
| `docs/hs3-stage1-pilot/NDS_pilot_chunk_list_corrected.json` | `53140b8c3d9420afa8fd81a3236f91c3ca3decbcc68a62395b1c18b226e4f829` |
| `docs/hs3-stage1-pilot/PHASE0_RUNNER.md` | (this file) |
| `tools/hs3_stage1_pilot/run_pilot.py` | `7dd01f53171730834a29b8f7b49801690c78a0dba77ff19f04161d3dc3c1d82e` |
| `tools/hs3_stage1_pilot/tests/test_run_pilot.py` | `73fdaed292a1a6575895ba0d4b62af500a41ce57f8cffc7e260f3e423494cadb` |
| `tools/hs3_stage1_pilot/validator/hs3_stage1_validator.py` | `2ca58840882621c16c007ff96110b020e79c41f89594b8c5366538d778442d1b` |
| `tools/hs3_stage1_pilot/tests/test_hs3_stage1_validator.py` | `a0598323e44c408f6d0bbc509a3ecc36920bcd80aa67aeee201af8a9e38a1948` |
| `tools/hs3_stage1_pilot/tests/legacy/hs3_validator_draft04_pre_patch.py` | `33d28695dfeb20b00bb6880acfa1f346b9b4a7b4b0ffa0fddba20d766f9dde7d` |
| `data/nds_canonical_text.txt` | `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb` |
| `tools/hs3_stage1_pilot/data/nds_canonical_text.txt` | `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb` |

The legacy validator file is required by the pinned validator tests but is
itself unpinned (hash above is for upload verification only). The two NDS
copies are both hash-checked by prepare (runner path + validator-tests path).

## 4. Secret check (before any dispatch)

1. Repo → Settings → Secrets and variables → Actions.
2. Confirm a repository secret named exactly `NVIDIA_API_KEY` exists.
   Do not paste its value into chat, the PR, or any file. If it is missing,
   the owner adds it there directly; execute fails closed without it.
3. The secret is exposed only to the execute step. Prepare/score run without it.

## 5. Dispatch steps (only on explicit owner approval)

1. Confirm §3 file hashes on the PR branch and §4 secret presence.
2. Actions tab → "HS3 Stage 1 pilot (manual only)" → Run workflow →
   branch `hs3-stage1-pilot-runner`. There are no inputs to fill.
3. Watch prepare (tests + hash verification + 60-call plan), then execute
   (60 planned calls, retries counted, cap 200), then score.
4. Download artifacts: `pilot-plan`, `pilot-records`
   (`pilot-records.jsonl`), `hs3-stage1-pilot-results` (`metrics.json`).
5. Report M0/G3/G4/G5, G6 flagged chunks and the decision band from
   `metrics.json`. Do not re-dispatch or re-run execute without a new owner
   decision — see blockers.

## 6. Honest blockers / caveats

- **Not authorised yet:** dispatch/model calls still need the owner's explicit
  go. Nothing in this fix changes that.
- **Cap is cumulative and now enforced in code** (`PRIOR_ATTEMPTS=60`).
  Update that constant from each run's records before any further dispatch;
  it is a manual constant, not read from GitHub.
- **Workflow visibility:** if GitHub does not offer "Run workflow" for this
  branch (workflow_dispatch definitions are read from the default branch for
  listing), do not merge PR #38 just to dispatch without an owner decision;
  report it back instead.
- **Remote PR state unverified locally:** no GitHub auth was used; §3 must be
  checked on the PR itself. Local branch HEAD and the remote PR head are known
  to have diverged before.
- **NDS text in-repo:** dispatch requires committing the NDS canonical text
  (two copies, §3). Owner should confirm that is acceptable for this repo.
- **Endpoint defaults:** reasoning explicitly off (revision 1); top_p, seed
  and JSON mode unset (endpoint default); response_model and reasoning
  tokens logged per call. Temperature 0, max_tokens 8192, timeout 180 s.
- **G4 definition:** as implemented here G4 excludes plain unsupported
  (that is G3). This differs from the consolidated measurement draft's
  "G4 = 1 − M0" wording; owner to confirm this is the intended gate before
  dispatch, since thresholds must not change after seeing results.
- **`non_contiguous` is provisional** (option B heuristic in the runner layer);
  fragment-cover false positives/negatives are possible and the flag should be
  inspected against raw quotes after the run.
- Independent validator rerun remains outstanding (separate from this fix).
