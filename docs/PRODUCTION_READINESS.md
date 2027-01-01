# HorizonSeed production readiness — phases 2–8 checklist

## Build backend and test dependency

- **Build backend:** `setuptools.build_meta`, declared in `pyproject.toml` with the range requirement `setuptools>=61`. This is a version-range constraint, not a hash-pinned dependency; it does not establish a reproducible or supply-chain-verified build.
- **Test dependency:** the optional `test` extra declares `pytest>=8,<10`; CI currently installs the exact test runner version separately. Neither declaration pins transitive dependencies by hash.

## Limitations first (read before citing anything)

- **Not production-ready as an analysis product.** The HTTP/Docker/CI
  plumbing is production-shaped (phase 7 below); the analysis behind it
  is an offline deterministic sentence selector + heuristic pairing,
  checked only on synthetic planted fixtures. Candidate pairs are
  proposals for analyst review, not findings of contradiction.
- **Fresh validation (2026-12-17): 10/14 pre-registered thresholds met**
  (`validation_fresh/RESULTS.md`, single run). Pairing recall@10
  conditional on both members extracted was **40% (16/40) vs ≥60%
  required (FAIL)**; pairing recall@50 also 40% (FAIL); verification
  recall 33.3% (16/48, FAIL); end-to-end findings recall@10 33.3%
  (FAIL). Verification precision 61.5% (16/26) passed its threshold.
  The set is not blind (author had read engine source/old results) and
  labels are single-annotator, so this is not a real-world estimate —
  but the pairing/verification recall failures are real findings and
  block any recall claim.
- **Stage 1 pilot (phase 0) G3 gate FAILED** (reported rev1 figures are
  in `ENGINE_README.md` limitations; rev1 records are not on this
  machine, so they are reported, not recomputed locally). Never quote
  pilot M0/G5 without the G3 failure.
- **Phase 1 fixture results are reported, not locally verified:**
  G1 18/18 and G2 9/9 were reported for run `50043976157`, but the run
  artifacts are **not verified on this machine**. Per the phase 1
  preregistration, overall pass requires G1, G2, M0, G3, G4 and G5 all
  to pass; G1/G2 alone do not constitute a pass, and the G3 status of
  that run is not established here.
- **Model-call cap: 198/200 used** (Stage 4 evidence reconciliation, section 10a).
  2 attempts remain (rev1 ended at 120/200; 120 is not the current
  total). This audit made **no model calls**. Any further
  call needs explicit owner approval as its own gate; nothing in this
  checklist authorises one.
- **No model call is made by this service.** `extract_nvidia` raises;
  the optional local/open-model client (`model_client.py`, Ollama /
  OpenAI-compatible) is disabled by default and never invoked by the
  server or pipeline. That is deliberate until the terms/identity
  blockers below clear and the owner signs the enablement gate.
- **IR2023 held-out status is unresolved.** Do not tune design,
  validator, prompt, thresholds or fixtures on it; doing so would
  contaminate any future held-out test.
- **Docker build verified in GitHub Actions, not locally.** The
  [GitHub Actions run 53039662108](https://github.com/Discombulated/HorizonSeed/actions/runs/53039662108) passed its Docker build, non-root container
  smoke, and compose-stack PDF smoke on commit
  `24a15b4232bc738bddcea34e439827feeec1ef1f`. The resulting CI image
  ID was `sha256:466ac7c7f856d92adb271027418ad17d06bae9944804113504075c33ef3f54d3`.
  The base-image `RepoDigests` field was empty, so no base digest can be
  claimed or pinned from this run.

Status key: ✅ done and verified · ⚠️ done but unverified/partial ·
⛔ blocked · ❓ scope not defined in this repo.

- **Successor validation:** v2 13/14 (control-docs FAIL), v3 12/14
  (pairing recall FAIL), v4 14/14 (`validation_v4/RESULTS.md`) with
  severe caveats: same template families as v3, new subjects only,
  synthetic classification pool, author not blind, single annotator.
  Not a real-world accuracy estimate; analysis remains not
  production-ready without analyst-labelled real-document evaluation.

## Cross-cutting blockers (apply to every phase below)

- ⛔ **G3 unsupported-quote failure** from the pilot is unexplained at
  gate level: triage categories exist (`records.py`), but no approved
  fix (prompt revision or otherwise) has been run and re-measured.
  Any phase claiming extraction quality inherits this blocker.
- ⛔ **NVIDIA/provider terms not cleared** for this service: data
  use/retention, training, redistribution, commercial/client-document
  use, and rate/usage limits have not been approved for sending client
  documents to a provider. The pilot's approvals do not transfer.
- ⛔ **Model identity mismatch:** records name both a "Nemotron 120B"
  class model and the exact endpoint string
  `nvidia/nemotron-3.5-super-vl-120b-a12b` (a vision-language variant).
  Any future integration must pin the exact model ID, record the
  identity the endpoint returns on every call, and stop on mismatch.
- ⛔ **IR2023 held-out designation unresolved** (see limitations).
- ⛔ **Provenance gaps:** rev1 pilot records and phase 1 run
  `50043976157` artifacts are not verified locally. Numbers depending
  on them are "reported", never "measured here".
- ⚠️ **Validator divergence:** this engine's validator is a
  reimplementation (provisional `non_contiguous` option B), not the
  pilot's pinned validator. Engine-recomputed rates are checks, not
  pilot scores.
- ⛔ **No analyst-labelled real-world evaluation.** Synthetic-fixture
  numbers (old set pre-fix headline, post-fix in-sample; fresh set
  10/14 with pairing recall 40%) do not estimate precision/recall on
  real strategy documents. Analyst labels on real documents, with
  thresholds frozen beforehand, are a release blocker (phase 8).
- ⚠️ **Supply chain partially pinned:** GitHub Actions now use upstream-verified
  full commit SHAs; Dockerfile now pins the Docker Official Image multi-platform
  index digest observed 2027-01-01 for `python:3.12-slim`:
  `sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76`.
  The pinned build has not yet passed CI. apt Poppler remains unpinned; the
  broader repository requirements still contain unpinned Streamlit/NumPy,
  setuptools remains range-pinned, and no complete hash-locked dependency set,
  SBOM, or vulnerability scan is established.

## Phase 2 — ❓ scope not defined in repo

No phase 2 definition, preregistration, or exit criteria exist in this
repository (phase 0 = pilot, phase 1 = planted fixtures; phase 7 =
production hardening, below). Before any phase 2 work:

- [ ] Owner defines scope, success gates, and call budget (≤2 attempts
      remain under the 200 cap) in writing, before any run.
- [ ] Entry gate: G3 failure disposition decided (fix-and-remeasure vs
      accept-and-document) — do not build on a failed gate silently.
- [ ] Entry gate: phase 1 artifacts for run `50043976157` retrieved and
      verified locally (hashes, provenance, all six gates), or the
      G1/G2 numbers stay labelled "reported, unverified".
- [ ] IR2023 remains untouched for tuning unless/until its held-out
      status is resolved by the owner.

## Phase 3 — ❓ scope not defined in repo

- [ ] Same entry requirements as phase 2, plus: whatever phase 2
      produced has a recorded gate result (pass/fail with denominators),
      not a narrative summary.
- [ ] If phase 3 involves a live model client in the service: terms
      cleared, model identity pinned, provider-key custody, egress,
      per-call cost/latency budgets, and output validation designed and
      approved as separate gates first. Until then the client stays
      absent/disabled.
- [ ] If phase 3 involves client documents: data-processing terms,
      retention, and consent reviewed; "in memory only" is not a
      compliance claim.

## Phase 4 — ❓ scope not defined in repo

- [ ] Analyst-labelled evaluation set exists (real documents, labelled
      by someone other than the heuristic author) before any
      precision/recall claim.
- [ ] Pairing/classification thresholds frozen before evaluation;
      post-hoc tuning reported as in-sample, as in
      `validation/RESULTS.md`.
- [ ] Historical-precedent search is still not built; do not imply it.

## Phase 5 — ❓ scope not defined in repo

- [ ] Multi-user auth design if more than one trust level is needed
      (today: one shared `HS_API_KEY`, no accounts/scopes/audit IDs).
- [ ] TLS termination, per-client rate limiting at the proxy, and log
      retention/privacy (client IPs are logged) decided for the actual
      deployment, not assumed.
- [ ] PDF parser risk accepted or mitigated (poppler patching cadence,
      option to disable PDF input); OCR remains unbuilt.

## Phase 6 — ❓ scope not defined in repo

- [ ] Load/soak test on target hardware (worst case under default caps
      measured locally 2026-12-17: ~5 s CPU for a 1.9M-char document;
      that is an observation, not an SLO).
- [ ] Backup/rollback, image rebuild cadence, and vulnerability
      scanning in CI.
- [ ] Incident/runbook: key rotation (restart-only today), disabling
      PDF input, taking the service offline.

## Phase 7 — production hardening of the demo service (this audit)

Verified locally 2026-12-17 (tests + live endpoint smoke, no model
calls, no Docker):

- ✅ `tests_engine`: 179 passed locally 2026-12-17 Piece C (incl.
  `test_hardening.py` + `test_model_client_security.py`; baseline before
  Piece C was 153). Server smoke: `/`, `/health`, `/ready`, `/version`,
  `/openapi.json`, `POST /analyse` (200 with
  key, 401 without, PDF via `pdf_base64`), limitations first in UI and
  response, no pilot numeric headline in demo output.
- ✅ Auth: constant-time key compare; duplicate credential headers
  rejected; non-loopback bind without a key fails startup, where
  "loopback" is `localhost`/literal loopback IP only (a `127.*`
  hostname no longer counts); `::1` binds (IPv6); failed bind is a
  clean exit 2, not a traceback; compose requires `HS_API_KEY`.
- ✅ Rate limit (per-IP, incl. unauthenticated attempts), body/document/
  total/PDF size caps, PDF extracted-output byte cap, per-PDF and
  whole-request PDF time budgets, connection/thread cap, and the
  concurrency slot is now held from **before body read** through JSON
  parse/PDF/analysis (previously 64 connections could each buffer a
  10 MiB body + parsed JSON against a 512 MiB container cap).
- ✅ Logging: structured JSON with honoured levels (`startup_warning`
  survives `HS_LOG_LEVEL=WARNING`), route templates and exception
  types only; no document text, raw paths, keys, or tracebacks.
- ✅ No network egress by default; NVIDIA client absent/disabled
  (`extract_nvidia` raises); local/open-model client disabled by
  default, identity-checked, fake-transport-tested, unwired from
  `/analyse`; server paths/URLs rejected as documents.
- ✅ Chunking terminates on whitespace-free input (previously an
  unbounded hang within API limits); chunk boundaries for ordinary
  documents unchanged.
- ✅ Dockerfile/compose/CI reviewed; compose + workflow YAML parse and
  every CI shell block passes `bash -n`. CI tests Python 3.11 + 3.12,
  packaging (`pip install .` + console scripts; `horizonseed --help`
  crash from an unescaped `%` fixed), server smoke, Docker build +
  container smoke, and a compose-stack smoke (read-only rootfs,
  cap-drop, PDF submission on the `/tmp` tmpfs — `mode=1777` now
  explicit so UID 10001 can create temp files). Compose
  `stop_grace_period` raised 35 s → 150 s (> 120 s PDF budget).
  `.dockerignore` nested patterns now exclude
  `horizonseed_engine/__pycache__` stale bytecode from the image.
  CI triggers on `validation/**`/`validation_fresh/**` changes and is
  manually dispatchable.
- ⚠️ **Docker build/run not verified locally** (no Docker binary),
  but verified in CI run 53039662108 on commit
  `24a15b4232bc738bddcea34e439827feeec1ef1f`: Docker image build,
  non-root container smoke, and compose-stack PDF submission all passed.
  CI image ID: `sha256:466ac7c7f856d92adb271027418ad17d06bae9944804113504075c33ef3f54d3`.
  The base-image `RepoDigests` field was empty; base digest pinning
  remains open. Likewise compose `mem_limit`/`cpus` are legacy fields
  (honoured by Docker Compose, ignored by Swarm).
- ⚠️ `pyproject.toml`: stdlib-only, `requires-python >=3.11`, version
  matches `__version__` and the compose image tag (test-guarded);
  `Private :: Do Not Upload` classifier added (no redistribution
  licence — see `LICENSE_DECISION.md`); build backend and test
  dependency are range-pinned, not hash-pinned.
- ✅ Piece C (2026-12-17): local/open-model client disabled by default
  with exact identity logging (fake-transport tests, no calls);
  `/version` + `/openapi.json`; UI model-status/max-findings/JSON
  download; reverse-proxy/TLS runbook (`docs/REVERSE_PROXY_TLS.md`);
  release checklist (`docs/RELEASE_CHECKLIST.md`); owner decision forms
  for IR2023 freeze/held-out/protocol (`docs/OWNER_DECISIONS_IR2023.md`);
  Docker/CI proof procedure + honest pinning (`docs/CI_DOCKER_PROOF.md`,
  `pytest==9.2.0` pinned in CI; base-image/Action digests recorded by CI,
  not invented). No GitHub upload/dispatch was performed for Piece C.
- ⛔ Remaining phase 7 blockers: digest/SHA pinning (above), Docker/
  compose unverified until CI runs green, TLS/HSTS and per-client
  limits are the operator's proxy responsibility, single shared API
  key (no per-user identity/audit), analysis CPU has no server-side
  timeout (worst case ~5 s measured locally; adversarial inputs are
  bounded only by size/concurrency caps), rate limiter is per-IP only
  (shared-NAT/proxy buckets; unauthenticated attempts count).

## Phase 8 — release / general availability — ⛔ blocked

Do not label any release "production", "validated", or GA until all of:

- [ ] G3 gate passes on a preregistered run with locally verified
      artifacts and provenance, within an approved call budget.
- [ ] Phase 1 (or successor) overall pass on all gates, artifacts
      verified locally — not reported numbers.
- [ ] Provider terms + model identity blockers cleared in writing, or
      the release is explicitly offline-only with no model client.
- [ ] IR2023 held-out question resolved before it is used as evidence.
- [ ] Analyst-labelled real-document evaluation with frozen thresholds.
- [ ] Docker image built, smoke-tested, digest-pinned, and scanned;
      CI green including the docker job.
- [ ] Claims language reviewed against `docs/PRODUCTION.md`
      ("demo", "candidate pairs for analyst review"; never "validated"
      or "finds contradictions").

Until then the honest label is the one the service already returns:
**demo, offline extractor, heuristic pairing.**
