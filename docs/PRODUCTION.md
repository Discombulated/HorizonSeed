# HorizonSeed demo engine — production deployment guide

## What "production" means here (and what it does not)

The HTTP layer, packaging, container and CI in this repo are
production-shaped: authenticated, rate-limited, size-limited, logged,
health-checked, gracefully shut down. **The analysis behind it is not
validated.** It is an offline deterministic sentence selector plus
unvalidated heuristic pairing (see `ENGINE_README.md` limitations, which
are also returned in every API response and shown first in the UI).

Deploying this service does not make its candidate pairs findings, does
not constitute a Stage 1 pilot result (the pilot's G3 gate **failed**;
reported figures are in `ENGINE_README.md` limitations and are
deliberately not headlined here or in API/UI output), and does
not authorise any model call. **The analysis is not production-ready:**
on the fresh synthetic validation set (`validation_fresh/RESULTS.md`,
single pre-registered run, not blind, single annotator) it met **10/14
thresholds, with pairing recall@10 conditional at 40% (16/40, FAIL)**
and verification recall 33.3% (16/48, FAIL); there is no
analyst-labelled real-document evaluation. Model-call cap: **198/200 attempts recorded, 2 remain** (revision-2
pilot Run `50058492284`, 2026-12-17; its scoring step reported G3 >5%,
so the gate remained failed. This service makes no model calls and
authorises none). Phase-by-phase readiness and blockers:
[`docs/PRODUCTION_READINESS.md`](PRODUCTION_READINESS.md). Nothing in this layer merges, dispatches,
or touches the Stage 1 pilot track (`tools/hs3_stage1_pilot`,
`docs/hs3-stage1-pilot`, `docs/archive/workflows/hs3-stage1-pilot.yml.disabled` (the Stage 1 model-call workflows are archived and are not dispatchable from the workflow directory)).

## Run it

Local, no key (localhost only):

```bash
cd ~/workspace/projects/HorizonSeed
python3 -m horizonseed_engine serve            # http://127.0.0.1:8000
# or: python3 -m horizonseed_engine.server
# or, after `pip install .`:  horizonseed-server
```

With auth (required before any non-localhost exposure):

```bash
HS_API_KEY="$(openssl rand -hex 32)" python3 -m horizonseed_engine serve
curl -s localhost:8000/health
curl -s localhost:8000/ready
curl -s -X POST localhost:8000/analyse \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $HS_API_KEY" \
  -d '{"documents":[
        {"name":"strategy.txt","text":"The target is production capacity of 100 units per year by 2028."},
        {"name":"reality.txt","text":"Supply chain capacity is limited to 40 units per year."}],
       "options":{"max_findings":10}}'
```

Docker / Compose:

```bash
HS_API_KEY="$(openssl rand -hex 32)" docker compose up --build
# UI + API on http://127.0.0.1:8000 (localhost-bound by compose)
```

The image is `python:3.12-slim` + `poppler-utils` (for `pdftotext`),
runs as non-root UID 10001, ships only `horizonseed_engine/` +
`ENGINE_README.md`, installs no Python packages (stdlib only), and has a
`/health` healthcheck. Compose adds a read-only root filesystem, a small
`/tmp` tmpfs (PDF temp files), dropped capabilities, PID/CPU/memory caps,
and log rotation. `HS_API_KEY` is **required** by compose, and the server
itself refuses to start unauthenticated on a non-loopback bind (the
container binds `0.0.0.0` internally), so `docker run` without a key
fails closed; `HS_ALLOW_UNAUTHENTICATED=1` is the explicit escape hatch
for a localhost-only port mapping. Base image/apt packages are not yet
digest-pinned, and the Docker build was **not verified on the
development machine** (no Docker binary there, 2026-12-17); CI
(`engine-ci` docker job) builds and smoke-tests the image and the
compose stack (including a PDF submission under the read-only
rootfs/`/tmp` tmpfs). Until that job has run green, "the container
works" is unproven — do not claim otherwise.

## API

| Endpoint | Auth | Purpose |
|---|---|---|
| `GET /` | no | Browser UI. Limitations banner first; paste or upload multiple `.txt`/`.md`/`.pdf` documents; ranked candidate pairs with exact quotes, doc, page (or "unknown"), and character offsets. |
| `GET /health` | no | Liveness. Minimal JSON, no document/config data. |
| `GET /ready` | no | Readiness + capability checks (PDF extraction available?, auth configured?, model status). |
| `GET /version` | no | Service/engine version, extraction mode (`offline`), model status. |
| `GET /openapi.json` | no | Machine-readable API description; no document data, no pilot metrics. |
| `POST /analyse` | `HS_API_KEY` if set | Analyse submitted documents. |

`POST /analyse` body:

```json
{
  "documents": [
    {"name": "strategy.txt", "text": "…"},
    {"name": "report.pdf", "pdf_base64": "<base64-encoded PDF bytes>"}
  ],
  "options": {"max_findings": 10, "l_max": 500}
}
```

- Exactly one of `text` / `pdf_base64` per document. **Server filesystem
  paths and URLs are rejected** (`path`, `pdf_path`, `url` → 400): the
  server never reads local files or fetches anything on a client's behalf.
- `options.max_findings` 1–50 (default 10), `options.l_max` 50–2000
  (default 500). Unknown fields/options are rejected, not ignored.
- Response: the full engine result (`limitations` first-class,
  `documents` provenance with SHA-256, `claims`, ranked
  `candidate_pairs`/`findings` with evidence quotes + offsets + pathway +
  missing evidence, `extraction` notes) plus `meta`
  (`request_id`, `duration_ms`, `engine_version`, `extraction_mode`,
  `model_identity` with requested/returned model and `calls_made: 0`).
  No valid-rate/G4 or
  other pilot headline is reported — deliberately.
- Errors use one envelope everywhere:
  `{"error": {"code": "…", "message": "…", "request_id": "…"}}`
  with codes such as `invalid_request`, `invalid_json`, `unauthorised`
  (401), `body_too_large` / `document_too_large` (413), `rate_limited`
  (429, with `Retry-After`), `pdf_unparseable` / `pdf_no_text` (422),
  `pdf_unavailable` / `pdf_timeout` / `busy` (503). Duplicate JSON keys,
  non-JSON constants (`NaN`/`Infinity`), duplicate `Content-Length`
  headers, and unpaired-surrogate text are 400s, as are parser-level bad
  requests (same envelope + security headers). Error messages never echo
  submitted content.
- Every response carries `X-Request-ID` (echoed if the client sends a
  sane one, else generated) and security headers: CSP (`default-src
  'self'`, no external loads, `frame-ancestors 'none'`), `nosniff`,
  `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`,
  `Cache-Control: no-store`, restrictive `Permissions-Policy`. No CORS
  headers are sent, so cross-origin browser calls fail by default.

## Configuration (environment only)

| Variable | Default | Meaning |
|---|---|---|
| `HS_HOST` | `127.0.0.1` | Bind address. Keep localhost unless behind a TLS proxy with `HS_API_KEY` set. |
| `HS_PORT` | `8000` | Bind port (`0` = ephemeral, for tests). |
| `HS_API_KEY` | *(unset)* | Inbound API key for `POST /analyse`. Unset = unauthenticated + startup warning, **loopback bind only** (see below). Keys under 16 chars get a startup warning. |
| `HS_ALLOW_UNAUTHENTICATED` | *(unset)* | `1`/`true`/`yes` permits unauthenticated serving on a non-loopback bind. Only safe when a proxy/container port mapping already restricts access to localhost. |
| `HS_MAX_BODY_BYTES` | `10485760` (10 MiB) | Hard request-body cap, enforced from `Content-Length` before reading. |
| `HS_MAX_DOCUMENTS` | `20` | Documents per request. |
| `HS_MAX_DOC_CHARS` | `1000000` | Characters per document (after PDF extraction). |
| `HS_MAX_TOTAL_CHARS` | `2000000` | Total characters per request. |
| `HS_MAX_PDF_BYTES` | `8388608` (8 MiB) | Decoded PDF size cap (checked before and after base64 decode). |
| `HS_RATE_LIMIT_PER_MINUTE` | `30` | Per-client-IP sliding-window limit on `POST /analyse`. |
| `HS_MAX_CONCURRENT` | `4` | Concurrent `/analyse` requests, slot held from **before the body is read** through JSON parse, PDF extraction and analysis (bounds buffered-body memory); excess get 503 + `Retry-After` from their headers, not a queue. |
| `HS_MAX_CONNECTIONS` | `64` | Hard cap on simultaneous connections/handler threads; excess connections are closed immediately. |
| `HS_LOG_LEVEL` | `INFO` | `DEBUG`/`INFO`/`WARNING`/`ERROR`. |
| `HS_MODEL_ENABLED` | `0` | Local/open-model client gate. Disabled by default; even when `1`, `/analyse` stays offline (explicit caller use only). |
| `HS_MODEL_PROVIDER` | *(unset)* | `ollama` or `openai-compatible`. |
| `HS_MODEL_NAME` | *(unset)* | Exact model id to pin; required if enabled; identity-checked per call. |
| `HS_MODEL_BASE_URL` | loopback default per provider | Endpoint base URL. Plain http is loopback-only; no credentials/query allowed. |
| `HS_MODEL_API_KEY` | *(unset)* | Outbound key for a local endpoint that needs one. Header only, never logged. Not an NVIDIA key. |
| `HS_MODEL_ALLOW_REMOTE` | `0` | `1` permits a non-loopback (https) model endpoint — only after terms/retention/consent approval. |
| `HS_MODEL_TIMEOUT_SECONDS` | `120` | Model-call timeout for explicit caller use. |

Invalid values fail startup with a named error (exit 2), never a silent
fallback; so does a failed bind (bad address, port in use). `HS_HOST`
and `HS_API_KEY` are stripped of surrounding whitespace, `[::1]` is
accepted and binds IPv6 loopback, and "loopback" means `localhost` or a
literal loopback IP only — a hostname such as `127.example.com` is
treated as non-loopback (DNS could resolve it publicly). So does a
non-loopback `HS_HOST` with no `HS_API_KEY` and no
`HS_ALLOW_UNAUTHENTICATED=1`: unauthenticated exposure must be an
explicit choice, never an accident of deployment. There is no config
file (`.env.example` is a placeholder template only).

## Security model

- **Auth:** optional shared key via `Authorization: Bearer <key>` or
  `X-API-Key`, compared in constant time over SHA-256 digests (length
  differences do not short-circuit). One shared key = one trust level:
  there are no per-user accounts, scopes, or audit identities. Treat
  anyone with the key as fully trusted to submit documents.
- **Key handling:** generate with a CSPRNG (`openssl rand -hex 32`),
  inject via environment/secret manager only — never commit it, never put
  it in a URL, never log it (the server doesn't). Rotate by restarting
  with a new value; there is no overlap window, so coordinate clients.
  `HS_API_KEY` is *our inbound* key. It is unrelated to any model-provider
  key: **no NVIDIA (or other provider) key belongs in this service** —
  see "Model integration blockers" below.
- **Transport:** the server speaks plain HTTP. Expose it beyond localhost
  only behind a TLS-terminating reverse proxy (which should also enforce
  its own body-size/timeout limits, per-client rate limits, and
  `Strict-Transport-Security`; the app sends no HSTS header of its own).
  Without TLS the API key and document contents cross the network in
  clear. Duplicate `Authorization`/`X-API-Key`/`Content-Type`/
  `Content-Length` headers are rejected rather than guessed at.
- **Rate limiting:** per TCP peer IP, sliding 60 s window, on
  `POST /analyse` only (`/health` stays answerable for orchestrators).
  `X-Forwarded-For` is deliberately **not** trusted (spoofable); behind a
  proxy all clients share the proxy's bucket unless the proxy enforces
  per-client limits itself. Size/concurrency caps above are the real
  abuse bound; the rate limit is a brake, not a quota system.
- **No network egress by default:** with `HS_MODEL_ENABLED=0` (the
  default in code, Dockerfile, and compose) the server makes no outbound
  requests, no DNS lookups, no telemetry; it only listens. (The Docker
  healthcheck makes a loopback request to itself.) You can run it with
  egress firewalled off. The model client module is never invoked by
  the server even if enabled — see below.
- **PDF handling:** submitted bytes must start `%PDF-`, are written to a
  private (`0600`) temp file, extracted with `pdftotext -layout -enc
  UTF-8` via an argv list (no shell), stderr discarded, temp files
  deleted immediately. Timeouts: 30 s per PDF and a 120 s whole-request
  PDF budget (`503 pdf_timeout`). Output goes to a temp file with a hard
  byte cap derived from `HS_MAX_DOC_CHARS`; over-cap output is rejected
  unread (`413`), so a small PDF cannot expand unbounded into RAM.
  Residual risk: the output temp file can grow until the timeout fires —
  the compose `/tmp` tmpfs (64 MiB) bounds that in container deployment;
  on bare metal, mount `/tmp` size-limited or accept transient disk use.
  No OCR: scanned/image PDFs return `422 pdf_no_text`. `pdftotext` parses untrusted input — keep
  poppler updated, keep the container's read-only FS / dropped caps /
  memory cap, and treat a parser CVE as a reason to disable PDF input
  (submit text instead) until patched.
- **Client document handling:** documents are analysed in memory and not
  stored, cached, or written to disk by the engine (PDF temp file above
  excepted, deleted after extraction). Nothing is sent to any third
  party. Logs contain operational metadata only (below) — never document
  text, quotes, names, or keys. Provenance in responses includes the
  submitted document *name* (sanitised basename) and SHA-256 (of the
  submitted text, or of the extracted canonical text for PDFs), so
  clients can verify exactly what was analysed. Retention beyond the
  request is the operator's proxy/log configuration, not the engine's.
  Do not submit material you are not authorised to process on the host
  running this service; "in memory" is not a compliance claim.
- **Shutdown:** `SIGTERM`/`SIGINT` stop accepting new connections and
  wait for in-flight requests, then exit 0. The wait is bounded by the
  30 s socket timeout and the 120 s whole-request PDF budget, but
  analysis CPU has **no server-side timeout**, so a stop grace period
  shorter than the in-flight work ends in SIGKILL. Compose sets
  `stop_grace_period: 150s`; match or exceed that in other
  orchestrators.

## Logging

One structured JSON line per event on stderr: `startup`,
`startup_warning` (no/weak API key), `request` (request_id, method,
**route template only** — raw client paths are never logged, so document
text or credentials in a URL cannot reach the logs — status,
duration_ms, client_ip), `analyse` (request_id, document count, total
chars, candidate-pair count, duration_ms), `shutdown`/`stopped`,
`unhandled_error` (request_id, route, exception **type only**; messages
and tracebacks are not logged because they can embed submitted text). Ship stderr to your log system; alert on 5xx rate and on
`startup_warning` in any non-local deployment. Client IPs are logged for
abuse handling — handle logs accordingly.

## Cost and latency

- **Marginal cost per analysis: zero API spend.** No model calls, no
  third-party services; you pay only for the host. A 512 MiB / 1 CPU
  container (the compose caps) is ample for the default limits.
- **Latency (measured locally, 2026-12-17, this repo):** the 2-document
  demo (~0.8k chars) analyses in ~5 ms; a 63k-char document (NDS
  canonical text) in ~315 ms; a near-maximum 1.9M-char document of dense
  cue sentences in ~5 s CPU (the practical worst case under default
  caps; concurrency + rate limits bound how many of those run at once). Runtime grows with document size and claim
  count (pairing is over structured claims), and PDF requests add
  `pdftotext` time. These are single-machine observations, not SLOs:
  measure on your hardware/corpus before promising numbers, and keep the
  size/concurrency caps as your tail-latency bound.

## Claims language (use exactly this register)

Allowed: "demo", "offline deterministic sentence selector", "heuristic
candidate pairs for analyst review", "exact quotes with offsets",
"conditional" (possible tension needing quantified evidence),
"demonstrated" **only** for the numeric-proof label inside a candidate
pair (target number exceeds stated capacity in the quotes themselves).

Not allowed: "validated", "finds/detects contradictions", accuracy or
recall figures, any valid-rate/G4 headline, "AI-powered analysis" (no
model runs), pilot results, or client-facing findings without analyst
review of the quotes in context. If a claim needs the word "production"
to be true of the *analysis* rather than the plumbing, it is not true yet.

## Local / open-model alternative (disabled by default)

`horizonseed_engine/model_client.py` is a reviewed, fail-closed client
for a local/open model via Ollama (`/api/chat`, default
`http://127.0.0.1:11434`) or any OpenAI-compatible endpoint
(`/chat/completions`, incl. Ollama's `/v1` surface). It exists so a
future owner-approved integration does not start from an ad-hoc
provider call — **it is not wired into extraction**: `POST /analyse`
always uses the offline selector, `/ready` reports the model status
and `calls_made_by_server: 0`, and every `/analyse` response carries
`meta.model_identity` (requested/returned model, `calls_made: 0`).

Gates, all required before any call: `HS_MODEL_ENABLED=1`,
`HS_MODEL_PROVIDER` set, `HS_MODEL_NAME` pinned to the exact model id
(pin the full Ollama tag, e.g. `llama3.1:8b` — identity comparison is
exact, with no silent normalisation), loopback endpoint or
`HS_MODEL_ALLOW_REMOTE=1` with https, and a caller explicitly invoking
the client. Every response's reported `model` must equal the pinned id
or the content is discarded (`ModelIdentityMismatch`). Identity log
records are metadata only: provider, requested/returned model, match
flag, endpoint host, status, duration, token counts — never prompts,
document text, response content, or keys. Tests exercise all of this
with a fake transport; no test or default runtime path makes a call.

Example (local Ollama, explicit caller use only — still not extraction):

```bash
HS_MODEL_ENABLED=1 HS_MODEL_PROVIDER=ollama HS_MODEL_NAME=llama3.1:8b \
  python3 -m horizonseed_engine.server   # /analyse remains offline
curl -s localhost:8000/ready             # model.enabled: true, calls 0
```

A local model avoids provider data-use/retention questions for
documents that never leave the host, but it does not validate
extraction: output would still need the pinned validator, a call
budget, and analyst-labelled evaluation before any quality claim.
Enabling, and separately wiring into extraction, are owner decisions
(`docs/OWNER_DECISIONS_IR2023.md` section D).

## Model integration blockers (hosted providers)

Two blockers must clear — with explicit owner approval, as separate
gates — before any live model extraction is wired into this service.
Until then `extract_nvidia` raises, the local client stays disabled
and unwired, and `/ready` reports the model status with zero calls.

1. **NVIDIA terms.** The recorded position is a terms statement chosen
   for documents only; it is not authorisation to run model calls from
   this service, and commercial/client-document use under NVIDIA's API
   terms (data use/retention, training, redistribution, rate/usage
   limits) has not been cleared for this deployment. Client documents
   must not be sent to NVIDIA (or any provider) until terms, retention,
   and consent are reviewed and approved for that use. The Stage 1
   pilot's own approvals do not transfer to this service.
2. **Model identity mismatch.** Records name both a "Nemotron 120B"
   class model and the exact endpoint string
   `nvidia/nemotron-3.5-super-vl-120b-a12b` (a VL/vision-language
   variant). Those are not interchangeable descriptions. Any future
   integration must pin the exact model ID, record the model identity
   returned by the endpoint on every call, and stop on mismatch —
   results must never be reported under a model name the endpoint did
   not actually serve.

If those gates ever clear, hosted model integration is a new design
(egress, provider-key custody, per-call cost/latency budgets,
data-processing terms, output validation against the pinned validator),
not a config flag on this service. The local/open-model client above
does not clear these blockers for any hosted endpoint.

## Operations checklist

1. Set `HS_API_KEY`; keep the port localhost-bound or behind TLS
   (`docs/REVERSE_PROXY_TLS.md` has nginx/Caddy examples and the
   pre-exposure checklist). Release gates: `docs/RELEASE_CHECKLIST.md`;
   Docker/CI proof procedure: `docs/CI_DOCKER_PROOF.md`.
2. Confirm `/ready` shows `auth_configured: true` and the expected PDF
   capability.
3. Watch stderr JSON logs; alert on 5xx and unauthenticated-startup
   warnings.
4. Keep base image + poppler patched (rebuild regularly); CI
   (`.github/workflows/engine-ci.yml`, also manually dispatchable) runs
   `tests_engine` on Python 3.11 + 3.12, a packaging smoke
   (`pip install .` + console scripts), a live server smoke test
   (including 401-without-key and no-pilot-headline checks), and a
   Docker build + container smoke + compose-stack smoke (read-only
   rootfs, PDF submission) on every engine/validation change. The
   Docker/compose result is unverified until that job runs green: no
   Docker binary exists on the development machine.
5. Re-read the limitations before showing output to anyone.
