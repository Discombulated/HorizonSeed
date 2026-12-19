# Recovery Stage 1 — Preservation
Line 1: Worst number: 10,686 untracked files at backup time (recovery inventory counted 10,685; +1 is that inventory report itself), 132 tracked, 6 modified + 1 deleted tracked, 14,384 ignored files.
Line 2: False/overclaimed corrected: untracked locally does not mean absent from GitHub entirely (early engine is on GitHub main); backup is verified by streaming hash comparison, not merely archive creation.

- Workspace root: `~/workspace/projects/HorizonSeed`
- Branch: `hs3-stage1-pilot-runner`; HEAD `d92f7c05e64b8c41cdb1c510c8ff5f0535421166`
- Local branches: hs3-ir2023-span-map-review, hs3-stage1-pilot-runner (current), main; remote refs locally: origin/HEAD, origin/main (stale dc31276). Tags: none.
- Remote: origin https://github.com/Discombulated/HorizonSeed.git (fetch/push; no credentials in URL)
- Tracked: 132. Modified: .github/workflows/hs3-stage1-pilot.yml, .gitignore, docs/hs3-stage1-pilot/NDS_pilot_chunk_list_corrected.json, docs/hs3-stage1-pilot/prompt-v1.md, pytest.ini, tools/hs3_stage1_pilot/run_pilot.py. Deleted: tools/hs3_stage1_pilot/hs3_stage1_validator.py.
- Untracked: 10,686 files (git status --porcelain -uall). Ignored: 14,384 files (includes .venv, demo report PDFs, caches).
- Nested repositories/submodules: none found. Symlinks: 4 in archive (.venv/lib64->lib, .venv/bin/python->python3, python3->/usr/bin/python3, python3.12->python3).

## Backup (outside the workspace)
- Location: `~/horizonseed-recovery-2026-12-19/HorizonSeed-workspace-backup.tar.gz` (home directory, outside `~/workspace`)
- Size: 336,716,978 bytes; SHA-256 `531ea5249548650b1a73eafc388d4961f35939de252ab545bd7aee09a9cee5df`
- Manifest: `~/horizonseed-recovery-2026-12-19/manifest_before.json` — 25,431 regular files, 1,062,032,355 bytes, path/size/SHA-256/mtime each; 0 unreadable.
- Verification: streamed every archive member and compared size+SHA-256 against manifest: 25,431/25,431 match, 0 missing, 0 extra, 0 mismatches. Symlinks preserved as links.
- Extraction check note: a test extraction left 37 files under read-only `progress37/engine_snapshot/` unextracted due to directory permissions/ownership; those 37 are present in the archive and hash-verified by streaming. Restore should use `tar --no-same-owner` and handle read-only dirs.
- Original workspace: git status byte-identical before/after backup. Nothing deleted, moved, committed or pushed. Recovery reports created after backup are therefore not in the archive; archive is the pre-recovery state.
- Limitation: backup is on the same VM/disk as the workspace. It protects against workspace mutation, not VM loss. Off-machine copy requires owner decision.
