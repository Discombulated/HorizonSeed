# Independent validator rerun record — HS3 Stage 1

- **Date:** 2026-12-17 (run at 17:01 IST / 11:31 UTC)
- **Rerun by:** an agent session independent of the validator author. This
  session did not write `hs3_stage1_validator.py`, its tests, or
  `run_pilot.py`; it only copied the files as found, hashed them, and ran
  the test suites.
- **Model calls:** none. No network call was made and no API key was
  present in the test environment (`env -i`, see below). The runner tests
  use fake openers / synthetic records only, per their own docstring
  ("No network, no model calls").
- **Scope:** this record attests only that the pinned test suites pass as
  copied. It does not approve fixtures, a protocol freeze, dispatch, or
  any model call, and it does not establish natural
  contradiction-detection accuracy.

## Method: clean temp copy

Source tree: `~/workspace/projects/HorizonSeed` (git HEAD
`d92f7c05e64b8c41cdb1c510c8ff5f0535421166`, with uncommitted/untracked
working-tree changes present, including `tools/hs3_stage1_pilot/tests/`
and `tools/hs3_stage1_pilot/validator/` as untracked paths — the hashes
below, not the commit, identify what was run).

Only the needed tree was copied to a fresh temp directory
(`/tmp/hs3-validator-rerun.mMTfxk`, since removed/ephemeral), preserving
relative paths, excluding all `__pycache__`:

```text
tools/hs3_stage1_pilot/run_pilot.py
tools/hs3_stage1_pilot/validator/hs3_stage1_validator.py
tools/hs3_stage1_pilot/tests/test_hs3_stage1_validator.py
tools/hs3_stage1_pilot/tests/test_run_pilot.py
tools/hs3_stage1_pilot/tests/legacy/hs3_validator_draft04_pre_patch.py
tools/hs3_stage1_pilot/data/nds_canonical_text.txt
data/nds_canonical_text.txt
docs/hs3-stage1-pilot/prompt-v1.md
docs/hs3-stage1-pilot/NDS_pilot_chunk_list_corrected.json
```

SHA-256 of every copied file was computed in both the source tree and
the temp copy and matched exactly.

## Environment

```text
Python 3.12.3 (/usr/bin/python3)
3.12.3 (main, Aug 31 2026, 10:18:26) [GCC 13.3.0]
Linux-7.0.0-57-generic-x86_64-with-glibc2.39
```

Each suite ran isolated (`python3 -I`) under a cleared environment:

```bash
env -i PATH="$PATH" HOME="$TMP" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 \
  python3 -I -m unittest discover -s tools/hs3_stage1_pilot/tests \
  -p 'test_hs3_stage1_validator.py' -v

env -i PATH="$PATH" HOME="$TMP" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 \
  python3 -I -m unittest discover -s tools/hs3_stage1_pilot/tests \
  -p 'test_run_pilot.py' -v

# combined, as in the runner-test docstring:
env -i PATH="$PATH" HOME="$TMP" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 \
  python3 -I -m unittest discover -s tools/hs3_stage1_pilot/tests \
  -p 'test_*.py'
```

(Working directory for all three: the temp copy root. No
`NVIDIA_API_KEY` or other credential was set.)

## Results

| Suite | Command pattern | Result | Exit |
|---|---|---|---|
| Pinned validator tests | `test_hs3_stage1_validator.py` | **Ran 81 tests in 12.798s — OK** | 0 |
| Runner tests | `test_run_pilot.py` | **Ran 19 tests in 0.025s — OK** | 0 |
| Combined discover | `test_*.py` | **Ran 100 tests in 12.738s — OK** | 0 |

Two `ResourceWarning: unclosed file` warnings were emitted by the
validator tests (lines 25 and 459, `open(...)` without close); they do
not affect results.

## SHA-256 hashes (source = temp copy)

| File | SHA-256 |
|---|---|
| `tools/hs3_stage1_pilot/validator/hs3_stage1_validator.py` | `2ca58840882621c16c007ff96110b020e79c41f89594b8c5366538d778442d1b` |
| `tools/hs3_stage1_pilot/tests/test_hs3_stage1_validator.py` | `a0598323e44c408f6d0bbc509a3ecc36920bcd80aa67aeee201af8a9e38a1948` |
| `tools/hs3_stage1_pilot/tests/test_run_pilot.py` | `73fdaed292a1a6575895ba0d4b62af500a41ce57f8cffc7e260f3e423494cadb` |
| `tools/hs3_stage1_pilot/run_pilot.py` | `7dd01f53171730834a29b8f7b49801690c78a0dba77ff19f04161d3dc3c1d82e` |
| `tools/hs3_stage1_pilot/tests/legacy/hs3_validator_draft04_pre_patch.py` | `33d28695dfeb20b00bb6880acfa1f346b9b4a7b4b0ffa0fddba20d766f9dde7d` |
| `tools/hs3_stage1_pilot/data/nds_canonical_text.txt` | `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb` |
| `data/nds_canonical_text.txt` | `42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb` |
| `docs/hs3-stage1-pilot/prompt-v1.md` | `fb7e26a728f722266e3be071b80dcb709fdca7f83390c8ae7d2de0143f6e3be4` |
| `docs/hs3-stage1-pilot/NDS_pilot_chunk_list_corrected.json` | `53140b8c3d9420afa8fd81a3236f91c3ca3decbcc68a62395b1c18b226e4f829` |

Pin check: the validator, validator-tests, NDS (both copies), prompt
and chunk-list hashes above each equal the corresponding
`EXPECTED[...]` pin in `tools/hs3_stage1_pilot/run_pilot.py`
(`validator`, `tests`, `nds`, `prompt`, `chunk`). The runner tests
(`test_run_pilot.py`) are deliberately not hash-pinned, per that file's
docstring; their hash is recorded above for identification only.
Whether the current prompt/chunk bytes are the approved artefacts is
outside this rerun — only equality with the pins in the copied
`run_pilot.py` is attested.

## Appendix: how previous progress PDFs were built / emailed

- `demo/reports/01-…07-*.pdf` (7 files, 1.5–4.1 KB) are byte-structural
  matches for `horizonseed_engine/pdf.py:write_pdf(path, title,
  sections)` — a dependency-free stdlib writer (PDF 1.4, Helvetica,
  45 lines/page, 95-char wrap, latin-1 with replacement). E.g.
  `07-pilot-reasoning-fix.pdf` opens `%PDF-1.4`, catalog/pages/font
  objects 1–3, content stream `BT /F1 11 Tf 50 790 Td 14 TL`, title
  "HorizonSeed progress 7: pilot reasoning fix (revision 1)".
  No checked-in script generates the numbered progress PDFs:
  `write_pdf` is referenced only by `tests_engine/test_server.py`
  besides its definition, so the progress PDFs were evidently produced
  by ad-hoc calls to `write_pdf` with hand-written `(heading, body)`
  sections. (`tools/run_horizonseed_pdf.py` is a separate, older
  reportlab-based report path, not the progress-PDF mechanism.)
- No mail/email script exists in the repo (no `*mail*`/`*email*`/`*.sh`
  files at depth ≤3; no `hatch_gws_cli`, `+send`, SMTP or sendmail
  references in `horizonseed_engine/`, `demo/`,
  `docs/hs3-stage1-pilot/` or `tools/hs3_stage1_pilot/`). Emailing was
  therefore done outside the repo, via the Gmail connector CLI
  (`/opt/hatch/connectors/gmail/CONNECTOR.md`):

  ```bash
  /opt/hatch/bin/hatch_gws_cli gmail +send \
    --to '<addresses>' --subject '<subject>' --body '<body>' \
    --attach <path-to-pdf>   # repeatable; ≤25 MB attachments total
  ```

  Per the connector doc: `+send` is for a new conversation only
  (replies use `+reply --message-id <id>`); `--to/--cc/--bcc` each take
  one comma-separated value; single-quote subject/body; exact
  recipients/subject/body must be shown to the user and explicitly
  approved before sending, and an approval card normally follows.
  No email was sent as part of this rerun.
