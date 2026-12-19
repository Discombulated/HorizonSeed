# HorizonSeed engine — offline demo + saved pilot records, heuristic pairing

## Limitations first (read before citing anything)

- **The Stage 1 pilot HAS run (revision 1) and its G3 gate FAILED.**
  Reported rev1: **M0 93.94%, G5 98.33% (59/60), G3 unsupported 6.06%
  against a ≤5% threshold (FAIL), G4 1.04%.** The cap stood at 120/200
  after rev1; **cumulative cap used is now 198/200, with 2 attempts
  remaining** (revision-2 pilot Run `50058492284`, 2026-12-17: 18
  attempts executed; the scoring step reported G3 >5%, so revision 2
  did not clear the gate. The workflow completed operationally; that is
  not a gate pass. Its three result/plan/record artifacts remain in
  GitHub Actions. The later fixture run's G1 18/18 and G2 9/9 remain
  reported, not independently verified here). Do not quote the M0/G5 numbers without the G3 failure, and
  do not present 120/200 as the current total. Any further model call
  needs explicit owner approval as its own gate. The
  rev1 `pilot-records.jsonl` is **not on this machine**, so those numbers
  are reported, not recomputed locally; analysing any records file requires
  the provenance recorded in it (model, revision, prompt/chunk hashes,
  timestamps), and an unprovenanced file must not be presented as rev1.
- **Offline demo is still a demo only.** The `analyse` path is a prototype
  of the output format (plumbing), not evidence that HorizonSeed finds
  contradictions. Do not cite its numbers or candidate pairs as findings.
- Offline-demo extraction is a deterministic sentence selector that copies
  sentences from the source, so validator acceptance is **by construction**.
  It is not a model result and not a Stage 1 pilot result, and the rev1
  pilot result does not retroactively validate it. No valid-rate/G4
  headline is reported for the demo, deliberately.
- Classification, topics and pairing are heuristics checked only on
  synthetic planted fixtures, not on analyst-labelled real findings.
  Old set: `validation/RESULTS.md` (pre-fix is the headline; post-fix
  numbers are in-sample). Fresh set (`validation_fresh/RESULTS.md`,
  single pre-registered run, 2026-12-17): **10/14 thresholds met;
  pairing recall@10 conditional on both members extracted was 40%
  (16/40) against a ≥60% threshold (FAIL)**, verification recall 33.3%
  (16/48, FAIL), verification precision 61.5% (16/26). The fresh set is
  not blind (the author had read the engine source and old results;
  single annotator), so 10/14 is not a real-world accuracy estimate.
  Successor sets, each pre-registered, run once, then used for fixes
  (so each is in-sample for the next engine): v2 13/14 (control-docs
  gate FAIL 4/12), v3 12/14 (pairing recall conditional 24/41 FAIL),
  v4 14/14 (pairing recall conditional 45/46, precision 45/45, recall
  45/48, controls 0/12; `validation_v4/RESULTS.md`). V4 caveats are
  severe: same template families as v3 with new subjects, synthetic
  classification pool (72/72 by construction labels), author not blind.
  14/14 is NOT a real-world accuracy estimate and does not make the
  analysis production-ready.
  Candidate pairs need analyst review; "conditional" ≠ contradiction.
- This engine's validator is a separate reimplementation, including a
  provisional `non_contiguous` flag (option B). The Stage 1 protocol has three
  failure types and the pilot uses only its pinned validator, so rates
  recomputed by this engine on saved records are an engine-side check, not a
  replacement pilot score.
- **No model call is made by this engine.** `extract_nvidia` raises, and
  the optional local/open-model client (`horizonseed_engine/model_client.py`,
  Ollama / OpenAI-compatible, exact model-identity checking) is disabled by
  default (`HS_MODEL_ENABLED=0`) and never invoked by the pipeline, CLI, or
  server: `/analyse` always uses the offline selector. The other wired path
  is offline re-validation of already-saved pilot records
  (`analyse-records`). Enabling the client, and separately wiring it into
  extraction, are owner decisions (`docs/OWNER_DECISIONS_IR2023.md`).
- Nothing here dispatches or authorises further model calls or prompt
  revision. IR2023 held-out status remains unresolved; do not tune on it.
- Pages are **unknown** where source text has no page markers (e.g. the NDS
  canonical text); offsets are the locator. No default page is invented.
- Historical precedent search is not built.

## Prompt / chunk hash provenance (why two hash pairs appear in records)

- Earlier recorded constants: prompt `2c42a432…8d4d`, chunk list
  `c3d92cd7…176b`. Those were recorded in the runner but were **not**
  independently verified against authoritative owner-approved byte artifacts,
  and the original files are not on this machine.
- Clean reconstructed copies were then written (no embedded approval lines,
  full whitespace/boundary pinning restored) and **approved by Vineet in chat
  on 2026-12-17 against their exact hashes**: prompt
  `fb7e26a728f722266e3be071b80dcb709fdca7f83390c8ae7d2de0143f6e3be4`,
  chunk list
  `53140b8c3d9420afa8fd81a3236f91c3ca3decbcc68a62395b1c18b226e4f829`
  (files in `~/workspace/projects/horizonseed-v3-stage1/`, approval recorded
  in `approved-artifacts-2026-12-17.md` there).
- So `fb7e26a7…/53140b8c…` are the currently approved clean artifacts,
  superseding the missing `2c42a432…/c3d92cd7…` originals for approval
  purposes. Neither pair is in PR #38's files; PR #38 remains a separate,
  unmerged draft track and its expected hashes must not be silently updated.

## Run the demo (offline, no key, stdlib only)

```bash
cd ~/workspace/projects/HorizonSeed
python3 -m horizonseed_engine analyse \
  demo/industrial_strategy.txt demo/implementation_reality.txt \
  --html demo/report.html --json demo/report.json
python3 -m horizonseed_engine analyse data/nds_canonical_text.txt \
  --html demo/nds-report.html --json demo/nds-report.json
```

## Analyse saved pilot records (real extraction, offline re-validation)

`horizonseed_engine/records.py` integrates real pilot extraction without any
model call: it strict-parses a saved `pilot-records.jsonl` exactly as the
pilot runner does (no repair; error/malformed records count as attempted,
invalid calls), re-validates every quote against its chunk text with the
engine validator, classifies unsupported quotes for G3 triage
(`explicit_marker_splice`, `fragment_splice`, `near_miss_small_edit`,
`truncation_or_extension`, `paraphrase_no_anchor`, `other` — each with
token-overlap evidence vs the best-matching source sentence), and feeds the
valid, span-de-duplicated claims into the same structure/pair/verify/pathway
pipeline. The extraction summary reports M0/G3/G4/G5 with thresholds and pass
flags plus the unsupported breakdown; limitations (rev1 G3 failure first,
records provenance required) head both the JSON and HTML.

```bash
python3 -m horizonseed_engine analyse-records \
  --records pilot-records.jsonl \
  --source data/nds_canonical_text.txt \
  --chunks docs/hs3-stage1-pilot/NDS_pilot_chunk_list_corrected.json \
  --html records-report.html --json records-report.json
# --chunks is optional; without it chunks are regenerated with the 4000/800
# snap rule and that is recorded in provenance. With it, source/chunk hashes
# are verified fail-closed against --source.
```

This does not dispatch anything and makes no model call. The rev1 records
are not local, so the command above is for when a provenanced records file
is supplied; it must not be run on the failed first run's records and
presented as rev1.

## Production layer (plumbing only — analysis stays demo)

A stdlib-only HTTP API + UI wraps the same offline demo engine (the HTTP
path does not take pilot records). Serving it does **not** validate the
analysis, is not a pilot result, and authorises no model calls. Full guide: [`docs/PRODUCTION.md`](docs/PRODUCTION.md)
(deploy, env config, security, logging, rate limits, cost/latency, key
handling, NVIDIA terms blocker, model-identity mismatch, client document
handling, allowed claims language).

```bash
HS_API_KEY="$(openssl rand -hex 32)" python3 -m horizonseed_engine serve
# UI http://127.0.0.1:8000/  ·  GET /health  ·  GET /ready
# POST /analyse {"documents":[{"name":"a.txt","text":"…"},
#                              {"name":"b.pdf","pdf_base64":"…"}],
#                "options":{"max_findings":10}}
HS_API_KEY="$(openssl rand -hex 32)" docker compose up --build
```

- Auth via `HS_API_KEY` (constant-time compare; unset = unauthenticated
  **loopback-only** dev with a startup warning — non-loopback bind
  without a key fails startup), per-IP rate limiting, request/document/
  PDF-output size limits, connection + concurrency caps (PDF extraction
  included), structured JSON logs (route templates and exception types
  only; never document text, raw paths, or keys), request IDs, one error
  envelope, security headers, graceful `SIGTERM` shutdown, **no network
  egress**. Phase readiness/blockers:
  [`docs/PRODUCTION_READINESS.md`](docs/PRODUCTION_READINESS.md).
- Submitted documents are analysed in memory and not stored; server
  filesystem paths/URLs are rejected. PDFs are extracted with local
  `pdftotext` (no OCR). Limitations are returned in every response and
  shown first in the UI.
- Packaging: `pyproject.toml` (`horizonseed`, `horizonseed-server`
  console scripts; zero runtime dependencies), `Dockerfile` /
  `docker-compose.yml` (non-root UID 10001, read-only FS,
  localhost-bound, `HS_API_KEY` required by compose), CI in
  `.github/workflows/engine-ci.yml` (pytest `tests_engine` on Python
  3.11 + 3.12, packaging smoke, live smoke test, Docker build +
  container smoke, and a compose-stack smoke including a PDF
  submission under the read-only rootfs/tmpfs; separate from the
  archived Stage 1 pilot workflows (see `docs/archive/workflows/`); no
  Stage 1 model-call workflow is currently active under `.github/workflows/`). The Docker build was
  not verified on the dev machine (no Docker binary, 2026-12-17) — CI
  is the verification path until it has run green. **The analysis is
  not production-ready** (see limitations above); only the plumbing is
  production-shaped.

## Quantitative feasibility

```bash
python3 -m horizonseed_engine feasibility --target 100 --yield 0.9 \
  --capacity manufacturing=100 --capacity supply=40 \
  --capacity labour=80 --capacity energy=90
# -> impossible, bottleneck supply, ceiling 36
```

## Analyst-labelled real-document evaluation, precedent, quantitative suite

`eval_realdoc/` holds single-annotator self-labels for the NDS development
corpus (172 claims, 13 pairs, 120-sentence extraction sample), the protocol,
and baseline vs in-sample post-fix metrics (`RESULTS.md`): baseline findings
precision 0/1, recall 0/4; current in-sample strict precision 1/3, recall
1/4, adjudicated precision 2/3. IR2023 was run once aggregate-only after
the engine froze (488 claims, 8 unadjudicated candidates, 1.64/100 claims);
it was not inspected, labelled or tuned on, and that burden is not precision
or recall. NDS post-fix numbers are in-sample and do not generalise.

Precedent (`horizonseed_engine/precedent.py`): 3 source-checked historical
cases (US 155mm ramp / DoD IG, UK Ajax / NAO, Australia Collins LOTE / ANAO;
minimal sourced facts, URLs + checked dates in the module) and 5 synthetic
mechanism illustrations labelled `synthetic_illustrative`, never evidence.
Findings carry up to 2 provenance-labelled precedent matches; analogy only.

Quantitative feasibility (`horizonseed_engine/feasibility.py`):
`production_ceiling`, `required_ramp`, `cumulative_shortfall`,
`stockpile_endurance`, `workforce_pipeline` (intake/lag/attrition),
`budget_share`, `critical_path`, `sensitivity_ceiling` (interval),
`convert_rate`. States are never confused: `impossible` /
`improbable` / `feasible_on_stated_inputs` / `unsupported` (missing inputs
are reported, never defaulted). Every result echoes inputs + formula.

## Tests

```bash
python3 -m pytest tests_engine -q
```

## Pipeline (demo heuristics, labelled as such)

1. **Ingestion/provenance** — canonical text, SHA-256, snap-rule chunks
   (4000/800); pages only when page markers exist, else unknown.
2. **Extraction** — offline sentence selector (demo, by construction) or
   saved pilot records re-validated offline (`analyse-records`); no live
   client either way. Unsupported records quotes get a G3 triage category
   with token-overlap evidence.
3. **Validator (demo reimplementation)** — exact registries; provisional
   `non_contiguous` option B. Not the pilot's pinned validator.
4. **Structured claims** — kind incl. `context` for historical criticism /
   third-party capability; word-boundary topics (energy ≠ "powerful" /
   "balance of power").
5. **Pairing** — specific shared topic, same-unit numeric tension, or
   independence-vs-dependency only; generic defence/production/funding/
   timeline never suffices; each claim used at most once.
6. **Candidate labelling** — demonstrated only with numeric proof in quotes.
7. **Pathway** — evidence-labelled links from the quotes only; no boilerplate
   consequences.
8. **Report** — limitations banner first, candidate pairs with exact quotes
   and offsets.
