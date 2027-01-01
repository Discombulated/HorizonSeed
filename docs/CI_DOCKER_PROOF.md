# Docker / CI proof — preparation and exact parent steps

Prepared 2026-12-17 (Piece C); the original local-preparation notes below
are historical. A later GitHub Actions run verified the recovery-branch
image build and smoke paths; see the dated verification record at the end.
Local Docker execution remains unavailable on the development machine.

## What CI already covers (`.github/workflows/engine-ci.yml`)

- `test` job, Python 3.11 + 3.12: compile check, `tests_engine`
  (incl. model-client security tests, fake transport only — no model
  calls, no secrets), packaging smoke (`pip install .`, console
  scripts), live server smoke (`/health`, `/ready` model-disabled,
  `/version`, `/openapi.json`, UI limitations, 401 without key,
  `/analyse` with key, no pilot headline in the response).
- `docker` job: compose config fails without `HS_API_KEY` (by design),
  image build, container smoke (non-root UID 10001, health/ready/auth/
  analyse), compose-stack smoke (read-only rootfs, cap-drop ALL,
  `/tmp` tmpfs PDF submission as UID 10001).
- Proof fingerprints step: Python/pytest versions, SHA-256 of
  `Dockerfile`, `docker-compose.yml`, `pyproject.toml`, and the commit
  SHA are printed to the job log; the docker job prints the built
  image ID and `RepoDigests` plus the base image reference.
- Permissions: `contents: read` only. No secrets are needed or used.
- Triggers: push/PR on engine, tests, validation, packaging, Docker,
  production-doc paths; plus manual `workflow_dispatch`.

## Pinning: what is pinned, what is not, and how to pin honestly

Pinned where verifiable locally:
- `pytest==9.2.0` in CI (the version installed and run on the dev
  machine; `pyproject.toml` test extra stays a range for local use).
- Python matrix 3.11/3.12 matches `requires-python >=3.11`.
- Runtime dependencies: none (stdlib only) — nothing to pin.

Not pinned, deliberately (no verified value available offline;
**never invent a digest or SHA**):
- Base image — now pinned in Dockerfile to the Docker Hub multi-platform
  index digest observed 2027-01-01 for `python:3.12-slim`:
  `sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76`.
  The pinned build must pass CI before this is treated as verified build evidence.
  For future updates, use a trusted registry lookup:
  `docker buildx imagetools inspect python:3.12-slim` (or
  `docker pull python:3.12-slim && docker inspect --format
  '{{index .RepoDigests 0}}' python:3.12-slim`), then change the
  Dockerfile `FROM` to `python:3.12-slim@sha256:<recorded digest>` and
  note the date/source in a comment. Rebuild on a schedule so security
  updates still land; a digest pin without a rebuild cadence rots.
- apt `poppler-utils` — version depends on the base image's Debian
  release; pinning an Ubuntu version number into a Debian image would
  break the build. Once the base digest is pinned, record the installed
  poppler version from the CI log (`pdftotext -v`) and optionally pin
  `poppler-utils=<that version>` in the same change.
- GitHub Actions (`actions/checkout@v4`, `actions/setup-python@v5`) —
  tag-pinned, not SHA-pinned. Pin by full commit SHA verified from each
  action's own repository (tag → commit), e.g.
  `actions/checkout@<full-sha> # v4.x.y`. Do not copy a SHA from memory
  or from an unverified snippet.
- Build backend `setuptools>=61` — range-pinned; the packaging smoke
  proves it builds, not that builds are reproducible.

## Exact parent steps to obtain the proof

1. Upload/commit the Piece C file list (see the Piece C report) to the
   intended branch. Do not include pilot-track files in the same change
   unless separately approved; PR #38 remains its own draft track.
2. Confirm the `engine-ci` workflow appears and is enabled; trigger it
   via push/PR paths above or manual `workflow_dispatch`.
3. Wait for both jobs. Record: run id/URL, commit SHA, test count,
   docker job result. A green `test` job alone is not Docker proof.
4. From the docker job log, copy: image ID, `RepoDigests`, base image
   reference, `pdftotext -v` output if printed. These are the values
   that may then be pinned (previous section) in a follow-up change.
5. If the docker job fails, capture the failing step log verbatim
   before changing anything; common first-run risks are the compose
   `HS_API_KEY` interpolation, tmpfs permissions for UID 10001, and
   healthcheck timing. Fix forward on the branch; do not weaken the
   smoke assertions to get green.
6. Record the run id and CI image ID in `docs/PRODUCTION_READINESS.md`
   and `docs/RELEASE_CHECKLIST.md`. Keep base-image digest pinning open
   until a verified base `RepoDigests` value is available; the recorded
   run returned an empty value.

## Local proof that does exist (2026-12-17, dev machine)

- `tests_engine` green locally (count in the Piece C report), including
  static Docker/compose/CI guards — these guard the reviewed config,
  they do not prove the image builds.
- Compose/workflow YAML parses; CI shell blocks pass `bash -n`
  (checked in earlier hardening; re-check after edits).
- Server smoke locally: `/`, `/health`, `/ready`, `/version`,
  `/openapi.json`, `POST /analyse` 200/401, model disabled throughout.
- No model calls, no network egress from the server by default, no
  GitHub/browser action taken for Piece C.


## Verification record — 2026-12-31 / 2027-01-01

The first complete green `engine-ci` run for the recovery branch is:

- Workflow run: [53039662108](https://github.com/Discombulated/HorizonSeed/actions/runs/53039662108)
- Commit: `24a15b4232bc738bddcea34e439827feeec1ef1f`
- Python 3.11.18: 1,127 engine tests passed; provenance/numeric tests
  37 passed; document quality/integrated discovery tests 50 passed.
- Python 3.12.16: the same 1,127 + 37 + 50 test groups passed.
- Docker job: image build, non-root container smoke, and compose-stack
  smoke including PDF submission passed.
- CI image ID: `sha256:466ac7c7f856d92adb271027418ad17d06bae9944804113504075c33ef3f54d3`.
- Docker image Poppler: `pdftotext version 25.03.0`.
- Python test-job Poppler: `pdftotext version 26.01.0` in both matrix jobs.
- Base image `RepoDigests`: empty in the Docker log. The base-image
  digest is therefore **not established** and must not be invented.
- This proves the tested CI build and smoke paths for this commit. It
  does not prove production analysis validity, independent evaluation,
  or local Docker operation.
