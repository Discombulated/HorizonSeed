# Release checklist — HorizonSeed demo engine

Status today: **not production-ready as an analysis product; do not label
any release "production", "validated", or GA.** This checklist separates
(a) releasing the demo plumbing honestly, from (b) the blockers that must
clear before any stronger claim. Tick items with evidence (link/run id/
hash), not memory.

Current recorded state (2026-12-17): Stage 1 pilot G3 gate FAILED
(reported rev1 figures in `ENGINE_README.md`; never quote M0/G5 without
the G3 failure); model-call cap **198/200 used, 2 attempts remain**
(Stage 4 evidence reconciliation, section 10a);
fresh validation **10/14** thresholds with pairing recall **40%**
(16/40, FAIL) and verification recall 33.3% (FAIL); successor synthetic
sets v2 13/14, v3 12/14, v4 14/14 with severe caveats (not blind, single
annotator, same template families — not a real-world estimate);
IR2023 held-out status unresolved; `engine-ci` passed on recovery
commit `24a15b4232bc738bddcea34e439827feeec1ef1f` (run 53039662108):
Python 3.11 and 3.12 each passed 1,127 engine tests; Docker build and
container/compose smoke passed. Local Docker execution remains unavailable.

## A. Demo release (plumbing) — all required

### Code and tests
- [x] `python -m pytest tests_engine -q` green on Python 3.11 and 3.12:
      1,127 passed on each version in `engine-ci` run 53039662108,
      commit `24a15b4232bc738bddcea34e439827feeec1ef1f`.
- [ ] No model calls made by the release process; `HS_MODEL_ENABLED`
      defaults to `0` in Dockerfile/compose; `/ready` shows
      `model.enabled: false`, `calls_made_by_server: 0`.
- [ ] `extract_nvidia` still raises; no provider key anywhere in the
      tree or image (secret scan of the exact tree + reachable history
      before any push — see `SECURITY.md`; the two historical NVIDIA
      credential literals' revocation status is the owner's to confirm
      through the provider account).
- [ ] Version consistent: `pyproject.toml`, `horizonseed_engine.__version__`,
      compose image tag (test-guarded).

### Docker / CI proof (see docs/CI_DOCKER_PROOF.md)
- [x] `engine-ci` green end-to-end, including Docker job: image
      build, non-root UID 10001, health/ready/auth/analyse smoke, and
      compose-stack smoke (read-only rootfs, `/tmp` tmpfs, PDF
      submission, cap-drop). Run 53039662108, commit
      `24a15b4232bc738bddcea34e439827feeec1ef1f`.
- [x] CI-built image ID recorded from run 53039662108:
      `sha256:466ac7c7f856d92adb271027418ad17d06bae9944804113504075c33ef3f54d3`.
      This is a local CI image ID, not a published registry digest.
      - [ ] Base image `python:3.12-slim` digest: the run returned an
      empty base `RepoDigests` field; obtain a verified digest before
      pinning. Rebuild/pin-update cadence remains undecided.
- [ ] GitHub Actions pinned by full commit SHA (verified from the
      actions' repos) or the tag-pin risk explicitly accepted in writing.
- [ ] `pytest==9.2.0` exact pin in CI (locally verified version);
      build backend / apt `poppler-utils` pinning decided or accepted.
- [ ] Vulnerability scan of the built image run and triaged
      (e.g. Trivy/Grype in CI or locally); poppler patching cadence set.

### Deployment
- [ ] `HS_API_KEY` set from a secret manager; port loopback-bound or
      behind the TLS reverse proxy (`docs/REVERSE_PROXY_TLS.md`
      checklist complete, incl. HSTS at the proxy, 401 unauthenticated).
- [ ] `/ready` verified in the target environment: auth configured,
      PDF capability as expected, model disabled.
- [ ] Logs shipped; alerts on 5xx and `startup_warning`; log retention
      and client-IP handling decided.
- [ ] Resource caps (compose 512 MiB / 1 CPU / pids 64 or orchestrator
      equivalents) and `stop_grace_period` ≥150s in place.
- [ ] Rollback rehearsed: previous image tag/digest redeploys; config
      is environment-only, documents are not stored, so rollback is
      image + env only. Record the rollback command here: __________

### Claims and docs
- [ ] Every user-facing surface (UI banner, API `limitations`,
      README, release notes) uses demo language: "offline deterministic
      sentence selector", "heuristic candidate pairs for analyst
      review"; never "validated", "finds/detects contradictions",
      accuracy/recall headlines, or pilot numbers without the G3 failure.
- [ ] Licence position unchanged or owner-decided (`LICENSE_DECISION.md`:
      no redistribution licence; `Private :: Do Not Upload` stays unless
      the owner decides otherwise). Do not publish to PyPI.
- [ ] Release notes state what did NOT change: analysis validity,
      IR2023 status, model-call cap, provider-terms blocker.

## B. Blockers before any "production / validated / GA" claim

All of these, with locally verified artifacts — reported numbers do not count:

- [ ] G3 gate passes on a preregistered run within an approved call
      budget (2 attempts remain under the 200 cap; any call is its own
      owner-approved gate), artifacts + provenance verified locally.
- [ ] Phase 1 (or successor) overall pass on ALL gates (G1, G2, M0, G3,
      G4, G5), artifacts verified locally — G1/G2 alone are not a pass.
- [ ] Analyst-labelled real-document evaluation with thresholds frozen
      beforehand (synthetic fixtures do not estimate real precision/recall).
- [ ] IR2023 freeze/held-out/protocol decisions signed by the owner
      (`docs/OWNER_DECISIONS_IR2023.md`) before IR2023 is used as evidence.
- [ ] Provider terms + model identity cleared in writing for any live
      model path, or the release is explicitly offline-only. The local/
      open-model client (`model_client.py`) stays disabled and unwired
      from `/analyse` until that decision; enabling it is not a config
      flip for production use.
- [ ] Multi-user auth/audit design if more than one trust level is
      needed (today: one shared key).
- [ ] Load/soak test on target hardware; analysis-CPU timeout story
      decided (today bounded only by size/concurrency caps).
- [ ] Incident runbook exercised (key rotation, PDF disable, offline).

Until section B clears, the honest label is the one the service already
returns: **demo, offline extractor, heuristic pairing.**
