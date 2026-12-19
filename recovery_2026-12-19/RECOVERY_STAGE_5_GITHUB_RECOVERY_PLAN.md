# Recovery Stage 5 — Curated GitHub recovery plan (UNAPPLIED)
Line 1: Worst number: proposed recovery touches 44 engine + 107 test files local-only, while 9,852 snapshot files / 8,632 redundant copies must stay out of ordinary git.
Line 2: False/overclaimed corrected: committing current code would not make it validated; real-document precision/recall remain NOT EVALUABLE, CI unverified (ENG-020).

No commit/push/merge executed. Owner approval required for each step.

## Categories
A Core engine: horizonseed_engine/ (44), tests_engine/ (107), pyproject/Dockerfile/compose if reviewed, ENGINE_README.md. Deterministic layer: progress283/phase1/deterministic_checks.py + tests, with frozen 895b016a copy preserved as named baseline file.
B Documentation: docs/ engineering/decision records, recovery_2026-12-19/ reports, README updates stating limitations/production status honestly.
C Evaluation protocols/frozen: progress37 protocol/G1/Option A/Assignment B records + manifests (not 96MB raw JSON), decision_d protocol/freeze/manifests, freeze_2026-12-19, evaluations/unseen/china manifest+report, progress283/284 reports+results JSON (small), validation_v5 freeze record.
D Research archive outside git: 238 snapshots (keep MANIFEST.sha256 + genealogy JSON in git), P37 G2 raw JSON (96MB), source PDFs, extracted texts, demo report PDFs (282, ignored), release tarball. Archive = verified backup tarball SHA 531ea524… plus manifest; consider Git LFS/separate archive repo only by owner decision.
E Exclusions from GitHub (not deletion): .venv, __pycache__, caches, .env* with values (only .env.example after review), secrets/credentials, redundant snapshot copies, large source PDFs with unclear redistribution, verify_extract, github_clone.

## Proposed commit sequence (each small/reviewable, on a new branch from fetched GitHub main, never force-push)
1. docs: recovery reports + limitations status. Files: recovery_2026-12-19/*.md. Risk: none to code. Tests: none.
2. engine: replace/add horizonseed_engine 44 files (=v236). Provenance: snapshot progress282 manifest. Risk: 13 shared modules change vs GitHub main; review diff. Tests: tests_engine in same or next commit; CI must run (owner dispatch approval).
3. tests: tests_engine 107 files. Risk: local-only evidence until CI green.
4. deterministic: frozen baseline + development checks + tests, clearly named, hashes in commit message. Risk: in-sample status must be in README.
5. protocols: frozen records/manifests listed in C. Risk: source PDF rights — manifests only.
6. docs: architecture/known-limitations/production-status (not production-ready).
7. chore: .gitignore for snapshots/raw outputs/demo PDFs so git add . cannot recur; dependabot/engine-ci workflow only after review.
Each commit: exact file list generated from manifest at execution time, diff reviewed, no mass staging.
