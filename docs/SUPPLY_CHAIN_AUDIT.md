# Supply-chain audit — recovery branch

Audit date: 2027-01-01
Audited branch: `recovery/source-provenance-gate1`
Scope: Docker build inputs, GitHub Actions, Python dependency declarations, and current CI evidence.

## Findings

### Container build

- `Dockerfile` pins `python:3.12-slim` to the Docker Hub multi-platform index digest `sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76`, observed on 2027-01-01. CI run 53101022082 passed the build and container/Compose smoke tests with this reference. The resulting local image ID was `sha256:1d1a92c12ad23ae313725444bbcb4925b8f8d08bbaf49c216cad160fb066329a`; it is an image ID, not a registry-published digest.
- `apt-get install poppler-utils` does not pin the package version. The recorded CI evidence shows Poppler 25.03.0 in the Docker image and 26.01.0 in the Python test jobs. These are different environments and must not be treated as one pinned build input.
- The earlier unpinned Docker CI log reported an empty `RepoDigests` field. The later Docker Hub index digest was independently observed and used in a successful pinned build.
- The image is otherwise built from a narrow context: the Dockerfile copies only `horizonseed_engine/` and `ENGINE_README.md`; `.dockerignore` excludes corpora, PDFs, credentials, tests and development material.
- Existing CI verifies image build, non-root execution, health/auth/analyse smoke, and compose PDF submission. It does not establish a reproducible image digest or vulnerability posture.

### GitHub Actions

- `.github/workflows/engine-ci.yml` pins `actions/checkout` to `11d5960a326750d5838078e36cf38b85af677262` and `actions/setup-python` to `a26af69be951a213d495a4c3e4e4022e16d87065`.
- `.github/workflows/offline-tests.yml` was also updated to these full commit SHAs.
- Both workflows use `ubuntu-latest`, which remains a moving runner image.

### Python dependencies

- `pyproject.toml` declares build backend `setuptools>=61` and optional test dependency `pytest>=8,<10`; neither is exact or hash-locked.
- `engine-ci.yml` installs `pytest==9.2.0` directly, so CI's test runner is exact-version pinned but not hash-locked.
- `requirements-test.txt` includes `requirements.txt` and pins `pytest==9.2.0`; this is an exact version pin but not a hash lock.
- `requirements.txt` leaves `streamlit` and `numpy` unpinned. It also contains exact pins for `openai==1.109.1` and `httpx==0.28.1`.
- Runtime engine package dependencies are declared empty in `pyproject.toml`; the broader requirements file is for the repository/app and should not be conflated with the engine container's runtime dependency set.

### Missing controls / evidence

- The pinned base-image build passed CI run 53101022082 (Python matrix and Docker jobs all green).
- GitHub Actions full-SHA pins are recorded and the workflow passed CI run 53101022082.
- No complete hash-locked Python dependency set is present for the broader repository test/app environment.
- The inspected workflow has no explicit SBOM generation, dependency vulnerability scan, container image scan, or provenance/attestation publication step.
- The current CI proof is functional build/smoke evidence, not a supply-chain security attestation.

## Safe next sequence

1. Completed: both workflows now pin checkout v4 and setup-python v5 to upstream tag-resolved commit SHAs.
2. Completed as a configuration change: Dockerfile pins the observed Docker Hub multi-platform index digest. CI verification remains required.
3. Open: record the exact Debian release and installed Poppler package version from the pinned-image CI build. Pin the package only if the selected repository exposes a stable, available version; otherwise document the snapshot/rebuild strategy.
4. Generate a complete, platform-appropriate hash-locked requirements set for the legacy app/test workflow. Keep the engine's stdlib-only runtime declaration separate. Do not silently replace the broad requirements file with an engine-only set.
5. Add SBOM and vulnerability scanning in CI with explicit failure policy and documented exceptions. Preserve build/test smoke checks.
6. Rebuild on the pinned inputs and verify both Python matrix jobs and Docker/Compose. Record exact commit, image digest, SBOM and scan results.

## Gate status

**Supply-chain hardening remains open.** Action refs and the base-image index digest are pinned and passed CI run 53101022082. Dependency hash-locking, apt package reproducibility, SBOM/scanning, and immutable runner environment remain open. This audit is not a security certification. No dependency versions, action SHAs, base-image digests, or vulnerability results have been invented.