"""Production HTTP layer for the HorizonSeed demo engine. Stdlib only.

Honesty boundary (do not soften): the engine behind this API is an offline
deterministic sentence selector + unvalidated heuristic pairing. Serving it
over HTTP makes the *plumbing* production-shaped; it does not validate the
analysis. Limitations are returned in every /analyse response and shown
first in the UI. The optional local/open-model path
(horizonseed_engine.model_client + model_extraction) is disabled by
default (two opt-ins: HS_MODEL_ENABLED + HS_MODEL_EXTRACTION_ENABLED)
and runs only for an authenticated ``model``-scope caller explicitly
requesting options.extraction="model", identity-checked per call with
a per-request budget. By default this server makes no outbound
requests (no egress); it listens, parses submitted documents in
memory (PDFs via a local pdftotext subprocess on a private temp
file), and replies.

Endpoints:
  GET  /          browser UI (limitations banner first)
  GET  /health    liveness, unauthenticated, minimal
  GET  /ready     readiness + capability checks, unauthenticated, minimal
  GET  /version   service/engine version + extraction mode, minimal
  GET  /openapi.json  machine-readable API description (no document data)
  POST /analyse   {documents:[{name, text | pdf_base64}], options:{...}}
                  Server filesystem paths are never accepted.

Auth: multi-key with scopes (auth.py) -- HS_API_KEYS
(id:secret:scope+scope;...), HS_API_KEYS_FILE (hash-only JSON), or
legacy HS_API_KEY (id ``legacy``, admin scope). /analyse needs the
``analyse`` scope; model extraction additionally needs ``model``.
Every auth decision is audit-logged by key id (never the secret).
Binding a non-loopback host with no keys fails startup unless
HS_ALLOW_UNAUTHENTICATED=1 is set explicitly.

Config is via environment (see docs/PRODUCTION.md): HS_HOST, HS_PORT,
HS_API_KEY/HS_API_KEYS/HS_API_KEYS_FILE, HS_MAX_BODY_BYTES,
HS_MAX_DOCUMENTS, HS_MAX_DOC_CHARS, HS_MAX_TOTAL_CHARS,
HS_MAX_PDF_BYTES, HS_RATE_LIMIT_PER_MINUTE, HS_MAX_CONCURRENT,
HS_MAX_CONNECTIONS, HS_LOG_LEVEL, HS_MODEL_*.
"""
import base64
import binascii
import html
import ipaddress
import json
import logging
import os
import re
import shutil
import signal
import socket
import sys
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__
from .ingestion import (PdfExtractionTimeout, PdfOutputTooLarge,
                        document_from_pdf_bytes, document_from_text)
from .auth import ApiKeyRecord, audit_record, authenticate, load_api_keys
from .model_client import (ModelCallError, ModelClient,
                           ModelClientDisabled, ModelConfig,
                           ModelIdentityMismatch)
from .model_extraction import ModelExtractor
from .pipeline import LIMITATIONS, analyse_documents

logger = logging.getLogger("horizonseed_engine.server")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    # Inline script/style are the UI itself; nothing external may load and
    # the page may only call this origin. No CORS headers are sent, so
    # cross-origin browser calls are blocked by default.
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'unsafe-inline'; "
        "style-src 'unsafe-inline'; img-src 'self' data:; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
        "form-action 'self'"),
}
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def _env_int(env, name, default, lo, hi):
    raw = env.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from None
    if not lo <= value <= hi:
        raise ValueError(f"{name} must be between {lo} and {hi}, got {value}")
    return value


@dataclass(frozen=True)
class Config:
    host: str = "127.0.0.1"
    port: int = 8000
    api_key: str = ""                 # empty = auth disabled (localhost dev)
    max_body_bytes: int = 10 * 1024 * 1024
    max_documents: int = 20
    max_doc_chars: int = 1_000_000
    max_total_chars: int = 2_000_000
    max_pdf_bytes: int = 8 * 1024 * 1024
    rate_limit_per_minute: int = 30   # per client IP, POST /analyse
    max_concurrent: int = 4           # analyses incl. PDF extraction
    max_connections: int = 64         # hard cap on handler threads
    allow_unauthenticated: bool = False
    log_level: str = "INFO"
    # Scoped API keys (auth.py). api_key above is the legacy single
    # key, kept for compatibility; it becomes id "legacy" (admin).
    api_keys: tuple = ()
    # Optional local/open-model config; disabled by default, two
    # opt-ins before /analyse may call it (see model_client.py).
    model: ModelConfig = field(default_factory=ModelConfig)

    def __post_init__(self):
        if self.api_key and not self.api_keys:
            import hashlib as _hl
            object.__setattr__(self, "api_keys", (ApiKeyRecord(
                "legacy",
                _hl.sha256(self.api_key.encode()).digest(),
                frozenset({"admin"}), "legacy"),))

    @property
    def auth_configured(self):
        return bool(self.api_keys)

    @classmethod
    def from_env(cls, env=None):
        env = os.environ if env is None else env
        level = (env.get("HS_LOG_LEVEL") or "INFO").upper()
        if level not in ("DEBUG", "INFO", "WARNING", "ERROR"):
            raise ValueError(f"HS_LOG_LEVEL must be DEBUG/INFO/WARNING/ERROR, got {level!r}")
        host = (env.get("HS_HOST") or "127.0.0.1").strip()
        if host.startswith("[") and host.endswith("]") and ":" in host:
            host = host[1:-1]  # [::1] is URL syntax; bind needs ::1
        return cls(
            host=host or "127.0.0.1",
            port=_env_int(env, "HS_PORT", 8000, 0, 65535),
            # Strip surrounding whitespace (e.g. a trailing newline from a
            # secret file). A whitespace-only value therefore means "unset"
            # and still fails closed on a non-loopback bind in main().
            api_key=(env.get("HS_API_KEY") or "").strip(),
            max_body_bytes=_env_int(env, "HS_MAX_BODY_BYTES", 10 * 1024 * 1024, 1024, 100 * 1024 * 1024),
            max_documents=_env_int(env, "HS_MAX_DOCUMENTS", 20, 1, 200),
            max_doc_chars=_env_int(env, "HS_MAX_DOC_CHARS", 1_000_000, 100, 20_000_000),
            max_total_chars=_env_int(env, "HS_MAX_TOTAL_CHARS", 2_000_000, 100, 50_000_000),
            max_pdf_bytes=_env_int(env, "HS_MAX_PDF_BYTES", 8 * 1024 * 1024, 1024, 100 * 1024 * 1024),
            rate_limit_per_minute=_env_int(env, "HS_RATE_LIMIT_PER_MINUTE", 30, 1, 100_000),
            max_concurrent=_env_int(env, "HS_MAX_CONCURRENT", 4, 1, 128),
            max_connections=_env_int(env, "HS_MAX_CONNECTIONS", 64, 4, 1024),
            allow_unauthenticated=(env.get("HS_ALLOW_UNAUTHENTICATED") or "")
                .strip().lower() in ("1", "true", "yes"),
            log_level=level,
            api_keys=load_api_keys(env),
            model=ModelConfig.from_env(env),
        )


def is_loopback_host(host):
    """True only for localhost or a literal loopback IP (127.0.0.0/8, ::1).

    A hostname that merely starts with "127." is NOT loopback: DNS could
    resolve it to a public address, which would silently defeat the
    unauthenticated-bind guard in main(). Anything that is not a literal
    IP is treated as non-loopback (fail closed)."""
    host = (host or "").strip().lower()
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class RateLimiter:
    """Per-IP sliding window. Keyed on the TCP peer address only:
    X-Forwarded-For is client-spoofable and deliberately not trusted.
    Behind a reverse proxy, enforce per-client limits at the proxy."""

    def __init__(self, per_minute, window_seconds=60.0, clock=time.monotonic):
        self.limit = per_minute
        self.window = window_seconds
        self.clock = clock
        self._hits = {}
        self._lock = threading.Lock()

    def check(self, key):
        """Return (allowed, retry_after_seconds)."""
        now = self.clock()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False, max(1, int(hits[0] + self.window - now) + 1)
            hits.append(now)
            if len(self._hits) > 10_000:  # bound memory under IP churn
                cutoff = now - self.window
                self._hits = {k: v for k, v in self._hits.items()
                              if v and v[-1] > cutoff}
            return True, 0


class ApiError(Exception):
    def __init__(self, status, code, message, headers=None):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message
        self.headers = headers or {}


def _log(event, level="info", **fields):
    """One structured JSON line. Never log bodies, document text, quotes,
    or credentials -- only operational metadata. The level is honoured by
    the logger, so startup warnings survive HS_LOG_LEVEL=WARNING."""
    record = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "level": level, "event": event, **fields}
    getattr(logger, level)(json.dumps(record, separators=(",", ":")))


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def parse_analyse_request(payload, config):
    """Validate the request schema and build in-memory Documents.

    Raises ApiError with a client-safe message. Submitted content is never
    echoed back in errors or logs.
    """
    if not isinstance(payload, dict):
        raise ApiError(400, "invalid_request", "Request body must be a JSON object.")
    unknown = set(payload) - {"documents", "options"}
    if unknown:
        raise ApiError(400, "invalid_request",
                       f"Unknown field(s): {', '.join(sorted(unknown))}.")
    raw_docs = payload.get("documents")
    if not isinstance(raw_docs, list) or not raw_docs:
        raise ApiError(400, "invalid_request",
                       "documents must be a non-empty array.")
    if len(raw_docs) > config.max_documents:
        raise ApiError(413, "too_many_documents",
                       f"At most {config.max_documents} documents per request.")
    options = payload.get("options") or {}
    if not isinstance(options, dict):
        raise ApiError(400, "invalid_request", "options must be an object.")
    unknown_opts = set(options) - {"max_findings", "l_max", "extraction"}
    if unknown_opts:
        raise ApiError(400, "invalid_request",
                       f"Unknown option(s): {', '.join(sorted(unknown_opts))}.")
    max_findings = options.get("max_findings", 10)
    l_max = options.get("l_max", 500)
    if not _is_int(max_findings) or not 1 <= max_findings <= 50:
        raise ApiError(400, "invalid_request", "options.max_findings must be an integer 1-50.")
    if not _is_int(l_max) or not 50 <= l_max <= 2000:
        raise ApiError(400, "invalid_request", "options.l_max must be an integer 50-2000.")
    extraction = options.get("extraction", "offline")
    if extraction not in ("offline", "model"):
        raise ApiError(400, "invalid_request",
                       'options.extraction must be "offline" (default) '
                       'or "model" (opt-in, model scope required).')

    docs, taken, total_chars = [], set(), 0
    # Whole-request PDF budget: per-document timeouts alone would let
    # max_documents x 30s hold a concurrency slot for many minutes.
    pdf_deadline = time.monotonic() + 120.0
    for i, item in enumerate(raw_docs):
        where = f"documents[{i}]"
        if not isinstance(item, dict):
            raise ApiError(400, "invalid_request", f"{where} must be an object.")
        if "path" in item or "pdf_path" in item or "url" in item:
            raise ApiError(400, "invalid_request",
                           f"{where}: server paths and URLs are not accepted; "
                           "submit text or pdf_base64.")
        unknown_doc = set(item) - {"name", "text", "pdf_base64"}
        if unknown_doc:
            raise ApiError(400, "invalid_request",
                           f"{where} has unknown field(s): {', '.join(sorted(unknown_doc))}.")
        name = item.get("name", f"document-{i + 1}")
        if not isinstance(name, str) or len(name) > 200:
            raise ApiError(400, "invalid_request", f"{where}.name must be a string of at most 200 characters.")
        has_text, has_pdf = "text" in item, "pdf_base64" in item
        if has_text == has_pdf:
            raise ApiError(400, "invalid_request",
                           f"{where} must contain exactly one of text or pdf_base64.")
        if has_text:
            text = item["text"]
            if not isinstance(text, str) or not text.strip():
                raise ApiError(400, "invalid_request", f"{where}.text must be a non-empty string.")
            if len(text) > config.max_doc_chars:
                raise ApiError(413, "document_too_large",
                               f"{where}.text exceeds {config.max_doc_chars} characters.")
            try:
                doc = document_from_text(name, text, taken=taken)
            except ValueError as exc:
                raise ApiError(400, "invalid_request",
                               f"{where}.text: {exc}.") from None
        else:
            encoded = item["pdf_base64"]
            if not isinstance(encoded, str) or not encoded:
                raise ApiError(400, "invalid_request", f"{where}.pdf_base64 must be a non-empty string.")
            # Reject before decoding if it cannot fit the PDF cap.
            if len(encoded) > (config.max_pdf_bytes * 4 // 3) + 1024:
                raise ApiError(413, "document_too_large",
                               f"{where} PDF exceeds {config.max_pdf_bytes} bytes.")
            try:
                data = base64.b64decode(encoded, validate=True)
            except (binascii.Error, ValueError):
                raise ApiError(400, "invalid_request",
                               f"{where}.pdf_base64 is not valid base64.") from None
            if len(data) > config.max_pdf_bytes:
                raise ApiError(413, "document_too_large",
                               f"{where} PDF exceeds {config.max_pdf_bytes} bytes.")
            remaining = pdf_deadline - time.monotonic()
            if remaining <= 0:
                raise ApiError(503, "pdf_timeout",
                               "PDF extraction budget for this request "
                               "exceeded; submit fewer/smaller PDFs or text.")
            try:
                doc = document_from_pdf_bytes(
                    name, data, taken=taken,
                    timeout=min(30.0, remaining),
                    # Extracted text over max_doc_chars is rejected below;
                    # cap output bytes at the UTF-8 worst case for that.
                    max_output_bytes=4 * (config.max_doc_chars + 4096))
            except PdfOutputTooLarge:
                raise ApiError(413, "document_too_large",
                               f"{where} extracted text exceeds "
                               f"{config.max_doc_chars} characters.") from None
            except PdfExtractionTimeout:
                raise ApiError(503, "pdf_timeout",
                               f"{where}: PDF text extraction timed out; "
                               "submit extracted text instead.") from None
            except RuntimeError:
                raise ApiError(503, "pdf_unavailable",
                               "PDF extraction is unavailable on this server "
                               "(pdftotext missing); submit extracted text instead.") from None
            except ValueError as exc:
                raise ApiError(422, "pdf_unparseable", f"{where}: {exc}.") from None
            if not doc.text.strip():
                raise ApiError(422, "pdf_no_text",
                               f"{where}: no extractable text (scanned/image PDF? "
                               "OCR is not built); submit extracted text instead.")
            if len(doc.text) > config.max_doc_chars:
                raise ApiError(413, "document_too_large",
                               f"{where} extracted text exceeds {config.max_doc_chars} characters.")
        total_chars += len(doc.text)
        if total_chars > config.max_total_chars:
            raise ApiError(413, "documents_too_large",
                           f"Total submitted text exceeds {config.max_total_chars} characters.")
        docs.append(doc)
    return docs, {"max_findings": max_findings, "l_max": l_max,
                  "extraction": extraction}


def render_ui():
    limitations = "".join(f"<li>{html.escape(x)}</li>" for x in LIMITATIONS)
    return """<!DOCTYPE html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>HorizonSeed demo engine — offline extractor, heuristic pairing</title>
<style>
body{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;line-height:1.5;color:#111}
.banner{border:2px solid #b00;background:#fff4f4;border-radius:8px;padding:1rem}
.doc{border:1px solid #ccc;border-radius:8px;padding:1rem;margin:1rem 0}
.doc input[type=text]{width:100%;box-sizing:border-box;margin-bottom:.5rem;padding:.4rem}
.doc textarea{width:100%;box-sizing:border-box;min-height:9rem}
.finding{border:1px solid #ccc;border-radius:8px;padding:1rem;margin:1rem 0}
blockquote{border-left:4px solid #888;margin:.5rem 0;padding:.3rem 1rem;background:#f6f6f6}
footer{font-size:.85em;color:#555}.label{background:#dde;padding:.1rem .5rem;border-radius:1rem}
.demonstrated .label{background:#f8d7da}button{padding:.5rem 1rem;margin:.25rem .25rem .25rem 0;cursor:pointer}
#error{color:#b00;white-space:pre-wrap}.muted{color:#555;font-size:.9em}
</style></head><body>
<h1>HorizonSeed demo engine</h1>
<div class="banner"><h2>Read this first — Limitations</h2><ul>""" + limitations + """</ul>
<p><b>Candidate pairs below are proposals for analyst review, not findings
of contradiction.</b> Documents you submit are analysed in memory on this
server and are not stored by the engine; do not submit material you are not
authorised to process here.</p></div>

<h2>Documents</h2>
<p class="muted">Paste text, or upload .txt/.md/.pdf files (PDF text is
extracted server-side with pdftotext; scanned PDFs have no OCR here).
Add as many documents as you need — tensions are looked for within and
across them.</p>
<div id="docs"></div>
<button id="add" type="button">Add document</button>
<label>Upload files <input id="files" type="file" multiple
 accept=".txt,.md,.text,.pdf,text/plain,application/pdf"></label>
<p><label>API key (only if this server requires one; kept in page memory
only, never stored) <input id="apikey" type="password" autocomplete="off"></label></p>
<p><label>Max candidate pairs <select id="maxfindings">
<option>5</option><option selected>10</option><option>20</option>
<option>50</option></select></label></p>
<p><button id="run" type="button"><b>Run analysis</b></button>
<button id="sample" type="button">Load sample documents</button>
<button id="download" type="button" disabled>Download result JSON</button></p>
<p id="model-status" class="muted">Extraction: offline deterministic
selector by default. Model client: disabled by default (opt-in only,
model scope required).</p>
<p id="status" class="muted"></p><p id="error"></p>
<div id="results"></div>
<script>
"use strict";
const docsEl=document.getElementById('docs');
function el(tag,text,cls){const n=document.createElement(tag);
 if(text!==undefined)n.textContent=text; if(cls)n.className=cls; return n;}
function addDoc(name,text,pdfBase64){
 const box=el('div',undefined,'doc');
 const nameIn=el('input');nameIn.type='text';nameIn.placeholder='Document name';
 nameIn.value=name||'';nameIn.className='doc-name';
 const area=el('textarea');area.placeholder='Paste document text here…';
 area.className='doc-text'; if(text)area.value=text;
 if(pdfBase64){area.value='';area.placeholder='PDF attached ('+name+') — text will be extracted on the server.';
  area.disabled=true;box.dataset.pdfBase64=pdfBase64;}
 const rm=el('button','Remove','');rm.type='button';
 rm.onclick=()=>box.remove();
 box.append(nameIn,area,rm);docsEl.append(box);return box;}
addDoc('','');addDoc('','');
document.getElementById('add').onclick=()=>addDoc('','');
document.getElementById('sample').onclick=()=>{
 docsEl.replaceChildren();
 addDoc('industrial_strategy.txt','National Semiconductor Strategy. The government will achieve domestic semiconductor independence by 2028. The target is production capacity of 100 units per year by 2028. The state will invest 10 billion in domestic manufacturing capacity and supply chain capacity. Domestic production will ensure sovereign supply for defence and energy systems.');
 addDoc('implementation_reality.txt','Implementation Review. Energy capacity is limited and the grid cannot support planned semiconductor production capacity. Workforce capacity is insufficient and there is a shortage of engineers for manufacturing. Supply chain capacity is limited to 40 units per year. The programme is dependent on external supply chain inputs and cannot achieve production before 2031.');};
function bufToB64(buf){let s='';const b=new Uint8Array(buf);
 for(let i=0;i<b.length;i+=32768)s+=String.fromCharCode.apply(null,b.subarray(i,i+32768));
 return btoa(s);}
document.getElementById('files').onchange=async(ev)=>{
 const err=document.getElementById('error');err.textContent='';
 for(const f of ev.target.files){
  // Client-side guards mirroring server defaults; the server still
  // enforces its own configured limits and is the authority.
  if(f.size>8*1024*1024){err.textContent=f.name+
   ' is over 8 MiB and was not attached (server PDF/body caps).';continue;}
  if(/\\.pdf$/i.test(f.name)||f.type==='application/pdf'){
   addDoc(f.name,'',bufToB64(await f.arrayBuffer()));}
  else{const t=await f.text();
   if(t.length>1000000){err.textContent=f.name+
    ' is over 1,000,000 characters and was not attached.';continue;}
   addDoc(f.name,t);}}
 ev.target.value='';};
function pageLabel(x){return x.page===null||x.page===undefined
 ?'page unknown (no page markers in source text)':'p.'+x.page;}
function render(r){
 const out=document.getElementById('results');out.replaceChildren();
 out.append(el('h2','Candidate pairs for analyst review (not findings)'));
 const docs=el('ul');
 for(const d of r.documents)docs.append(el('li',
  d.title+' — '+d.chars+' chars, sha256 '+d.sha256.slice(0,16)+'… pages: '+
  (d.pages===null?'unknown (no page markers)':d.pages)));
 out.append(el('h3','Documents analysed'),docs);
 out.append(el('p','Chunks: '+r.chunks+' · sentences selected offline: '+
  r.extraction.selected_sentences+' · claims structured: '+r.claims.length+
  '. '+r.extraction.note,'muted'));
 if(!r.candidate_pairs.length)out.append(el('p',
  'No candidate pairs above the heuristic threshold. That is not evidence of consistency.'));
 r.candidate_pairs.forEach((f,i)=>{
  const sec=el('section',undefined,'finding '+f.label);
  const h=el('h3','Candidate #'+(i+1)+' '+f.types.join(', ')+' ');
  h.append(el('span',f.label,'label'));sec.append(h);
  for(const x of f.evidence){const q=el('blockquote',x.quote);
   q.append(el('footer',x.doc_id+' · '+pageLabel(x)+' · chars ['+x.start+','+
    x.end+') · '+x.kind+' · '+x.claim_id));sec.append(q);}
  sec.append(el('p',f.reasons.join(' ')));
  sec.append(el('p','Conditional pathway (evidence-labelled, not a prediction):'));
  const ol=el('ol');
  for(const s of f.pathway.chain){const li=el('li');
   li.append(el('b',s.basis+': '),document.createTextNode(s.link));ol.append(li);}
  sec.append(ol,el('p',f.pathway.note));
  sec.append(el('p','Missing evidence: '+
   (f.missing_evidence.join('; ')||'none listed')));out.append(sec);});
 const det=el('details');det.append(el('summary','Limitations (repeated from the top)'));
 const ul=el('ul');for(const x of r.limitations)ul.append(el('li',x));
 det.append(ul);out.append(det);}
document.getElementById('run').onclick=async()=>{
 const err=document.getElementById('error'),st=document.getElementById('status');
 const runBtn=document.getElementById('run');
 if(runBtn.disabled)return; runBtn.disabled=true;
 try{await runAnalysis(err,st);}finally{runBtn.disabled=false;}};
async function runAnalysis(err,st){
 err.textContent='';st.textContent='Running…';
 const documents=[];
 for(const box of docsEl.children){
  const name=box.querySelector('.doc-name').value.trim()||'document';
  if(box.dataset.pdfBase64)documents.push({name:name,pdf_base64:box.dataset.pdfBase64});
  else{const t=box.querySelector('.doc-text').value;
   if(t.trim())documents.push({name:name,text:t});}}
 if(!documents.length){st.textContent='';
  err.textContent='Add at least one document with text (or upload a PDF).';return;}
 const headers={'Content-Type':'application/json'};
 const key=document.getElementById('apikey').value;
 if(key)headers['Authorization']='Bearer '+key;
 try{
  const resp=await fetch('/analyse',{method:'POST',headers:headers,
   body:JSON.stringify({documents:documents,options:{max_findings:
   parseInt(document.getElementById('maxfindings').value,10)||10}})});
  const data=await resp.json();
  if(!resp.ok){st.textContent='';
   err.textContent='Error '+resp.status+': '+((data.error&&data.error.message)||resp.statusText)+
    ((data.error&&data.error.request_id)?' (request '+data.error.request_id+')':'');return;}
  st.textContent='Done in '+(data.meta?data.meta.duration_ms:'?')+
   ' ms · request '+(data.meta?data.meta.request_id:'')+
   ' · extraction '+(data.meta?data.meta.extraction_mode:'offline');
  window.__hsLastResult=data;
  document.getElementById('download').disabled=false;
  render(data);
 }catch(e){st.textContent='';err.textContent='Request failed: '+e.message;}}
document.getElementById('download').onclick=()=>{
 const data=window.__hsLastResult; if(!data)return;
 const blob=new Blob([JSON.stringify(data,null,2)],
  {type:'application/json'});
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);
 a.download='horizonseed-demo-result.json';a.click();
 setTimeout(()=>URL.revokeObjectURL(a.href),1000);};
fetch('/ready').then(r=>r.json()).then(r=>{
 const m=r.model||{};
 document.getElementById('model-status').textContent=
  'Extraction: '+(m.extraction||'offline deterministic selector')+
  ' · model provider: '+(m.provider||'none')+
  ' · model client enabled: '+(m.enabled?(m.extraction_enabled?'yes (opt-in per request, model scope)':'yes (explicit caller only; /analyse stays offline)'):'no')+
  ' · engine version '+(r.version||'');}).catch(()=>{});
</script>
<footer><p>HorizonSeed demo engine — candidate pairs for analyst review,
not findings. See limitations above before citing anything.</p></footer>
</body></html>"""


def _object_no_duplicates(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key!r}")
        obj[key] = value
    return obj


def _reject_json_constant(name):
    raise ValueError(f"non-JSON constant: {name}")


_KNOWN_ROUTES = {"/", "/health", "/ready", "/version", "/openapi.json",
                 "/analyse"}
_KNOWN_METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE",
                  "OPTIONS", "TRACE", "CONNECT"}


def _route_label(path):
    """Log only the route template. Raw paths are client-controlled and
    could carry document text or credentials into the logs."""
    return path if path in _KNOWN_ROUTES else "/<unknown>"


def _method_label(method):
    return method if method in _KNOWN_METHODS else "<other>"


def openapi_document(config):
    """Minimal machine-readable API description. Contains no document
    data, no credentials, and no pilot metrics."""
    model = config.model.public_status()
    return {
        "openapi": "3.1.0",
        "info": {"title": "HorizonSeed demo engine",
                 "version": __version__,
                 "description": ("Demo only: offline deterministic "
                                 "sentence selector + heuristic candidate "
                                 "pairing for analyst review. Not "
                                 "validated; candidate pairs are not "
                                 "findings of contradiction.")},
        "paths": {
            "/health": {"get": {"summary": "Liveness (unauthenticated)"}},
            "/ready": {"get": {"summary": "Readiness + capabilities"}},
            "/version": {"get": {"summary": "Version + extraction mode"}},
            "/analyse": {"post": {
                "summary": "Analyse submitted documents (in memory)",
                "security": [{"bearerAuth": []}] if config.auth_configured else [],
                "requestBody": {"required": True, "content": {
                    "application/json": {"schema": {
                        "type": "object", "required": ["documents"],
                        "properties": {
                            "documents": {"type": "array", "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "text": {"type": "string"},
                                    "pdf_base64": {"type": "string"}},
                                "description": ("Exactly one of text / "
                                                "pdf_base64. Server paths "
                                                "and URLs are rejected.")}},
                            "options": {"type": "object", "properties": {
                                "max_findings": {"type": "integer",
                                                 "minimum": 1, "maximum": 50},
                                "l_max": {"type": "integer",
                                          "minimum": 50,
                                          "maximum": 2000},
                                "extraction": {"type": "string",
                                    "enum": ["offline", "model"],
                                    "default": "offline",
                                    "description": "model requires "
                                        "server opt-in + model scope; "
                                        "no silent fallback"}}}}}}}}}},
        },
        "components": {"securitySchemes": {"bearerAuth": {
            "type": "http", "scheme": "bearer",
            "description": "Scoped API key (analyse scope; model scope "
                                "for options.extraction=model). "
                                "HS_API_KEYS / HS_API_KEYS_FILE / "
                                "legacy HS_API_KEY."}}},
        "x-horizonseed": {"demo_label": "demo, offline extractor by "
                                        "default, heuristic pairing",
                          "auth": {"configured": config.auth_configured,
                                   "key_count": len(config.api_keys),
                                   "scopes": ["analyse", "model",
                                              "admin"]},
                          "model": model},
    }


def make_handler(config, limiter=None, semaphore=None,
                 model_transport=None):
    # model_transport is injectable for tests (fake, no network);
    # production uses ModelClient's default urllib transport.
    limiter = limiter or RateLimiter(config.rate_limit_per_minute)
    semaphore = semaphore or threading.BoundedSemaphore(config.max_concurrent)

    class Handler(BaseHTTPRequestHandler):
        server_version = "HorizonSeedDemo/" + __version__
        sys_version = ""
        timeout = 30  # socket timeout per connection

        def log_message(self, *args):  # replaced by structured logging
            pass

        def send_error(self, code, message=None, explain=None):
            """Parser-level errors (bad request line, oversized headers)
            get the same JSON envelope + security headers as app errors.
            The client-supplied message/explain are never echoed."""
            request_id = uuid.uuid4().hex
            # An unparseable request line leaves request_version at
            # HTTP/0.9, for which stdlib suppresses the status line and
            # all headers; force HTTP/1.0 so the envelope is well-formed.
            self.request_version = "HTTP/1.0"
            self.close_connection = True
            try:
                self._send(code, {"error": {"code": "bad_request",
                                            "message": "Bad request.",
                                            "request_id": request_id}},
                           "application/json", request_id)
            except Exception:
                pass
            _log("request", request_id=request_id, method="<unparsed>",
                 path="/<unparsed>", status=code, duration_ms=0,
                 client_ip=self.client_address[0] if self.client_address else None)

        # -- plumbing ---------------------------------------------------
        def _request_id(self):
            supplied = (self.headers.get("X-Request-ID", "")
                        if self.headers is not None else "")
            return supplied if _REQUEST_ID_RE.match(supplied) else uuid.uuid4().hex

        def _send(self, status, body, content_type, request_id, extra=None):
            if isinstance(body, (dict, list)):
                body = json.dumps(body).encode("utf-8")
            elif isinstance(body, str):
                body = body.encode("utf-8")
            try:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-Request-ID", request_id)
                self.send_header("Connection", "close")
                for k, v in SECURITY_HEADERS.items():
                    self.send_header(k, v)
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return status

        def _error(self, err, request_id):
            return self._send(err.status,
                              {"error": {"code": err.code, "message": err.message,
                                         "request_id": request_id}},
                              "application/json", request_id, err.headers)

        def _authenticate(self):
            """Return AuthResult. Duplicate credential headers are
            ambiguous and rejected, even if one value is correct."""
            duplicate = (len(self.headers.get_all("Authorization", [])) > 1
                         or len(self.headers.get_all("X-API-Key", [])) > 1)
            supplied = ""
            auth = self.headers.get("Authorization", "")
            if auth.lower().startswith("bearer "):
                supplied = auth[7:].strip()
            elif self.headers.get("X-API-Key"):
                supplied = self.headers["X-API-Key"].strip()
            return authenticate(config.api_keys, supplied,
                                duplicate_headers=duplicate)

        def _audit(self, result, request_id, required_scope, outcome):
            _log("auth_audit", request_id=request_id,
                 client_ip=(self.client_address[0]
                            if self.client_address else None),
                 **audit_record(result, route="/analyse",
                                required_scope=required_scope,
                                outcome=outcome))

        # -- routes -----------------------------------------------------
        def _handle(self):
            started = time.monotonic()
            request_id = self._request_id()
            path = self.path.split("?", 1)[0]
            status = 500
            try:
                if path in ("/", "/health", "/ready", "/version", "/openapi.json"):
                    if self.command not in ("GET", "HEAD"):
                        raise ApiError(405, "method_not_allowed",
                                       "Use GET for this endpoint.", {"Allow": "GET"})
                    if path == "/":
                        status = self._send(200, render_ui(),
                                            "text/html; charset=utf-8", request_id)
                    elif path == "/version":
                        status = self._send(200, {
                            "service": "horizonseed-demo-engine",
                            "version": __version__,
                            "demo_label": "demo, offline extractor, "
                                          "heuristic pairing",
                            "extraction_mode": ("model-opt-in" if config.model.extraction_enabled else "offline"),
                            "auth_configured": config.auth_configured,
                            "model": config.model.public_status()},
                            "application/json", request_id)
                    elif path == "/openapi.json":
                        status = self._send(200, openapi_document(config),
                                            "application/json", request_id)
                    elif path == "/health":
                        status = self._send(200, {"status": "ok",
                                                  "service": "horizonseed-demo-engine",
                                                  "version": __version__},
                                            "application/json", request_id)
                    else:
                        status = self._send(200, {
                            "status": "ready",
                            "service": "horizonseed-demo-engine",
                            "version": __version__,
                            "demo_label": "demo, offline extractor, heuristic pairing",
                            "checks": {
                                "engine": "ok",
                                "pdf_extraction": ("available" if shutil.which("pdftotext")
                                                   else "unavailable (pdftotext missing; text still works)"),
                                "auth_configured": config.auth_configured,
                                "auth_key_count": len(config.api_keys),
                                "model_client": (
                                    "none (offline demo; no model calls)"
                                    if not config.model.enabled else
                                    "enabled for explicit caller use only; "
                                    "/analyse remains offline"
                                    if not config.model.extraction_enabled
                                    else "extraction opt-in enabled; "
                                    "model scope + per-request opt-in "
                                    "required, identity-checked"),
                            },
                            "model": config.model.public_status()},
                            "application/json", request_id)
                elif path == "/analyse":
                    if self.command != "POST":
                        raise ApiError(405, "method_not_allowed",
                                       "Use POST for /analyse.", {"Allow": "POST"})
                    status = self._analyse(request_id)
                else:
                    raise ApiError(404, "not_found", "Unknown endpoint.")
            except ApiError as err:
                status = self._error(err, request_id)
            except Exception as exc:  # never leak internals/content
                # Exception type only: messages/tracebacks can embed
                # submitted document text, so they are not logged.
                _log("unhandled_error", level="error",
                     request_id=request_id, route=_route_label(path),
                     error_type=type(exc).__name__)
                status = self._error(ApiError(500, "internal_error",
                                              "Internal error."), request_id)
            _log("request", request_id=request_id,
                 method=_method_label(self.command),
                 path=_route_label(path), status=status,
                 duration_ms=round((time.monotonic() - started) * 1000, 1),
                 client_ip=self.client_address[0] if self.client_address else None)

        def _analyse(self, request_id):
            result_auth = self._authenticate()
            if config.auth_configured and not result_auth.authenticated:
                self._audit(result_auth, request_id, "analyse", "rejected")
                # Rate-limit unauthenticated attempts per IP too, so
                # credential guessing is braked; the 401 is returned
                # either way (no oracle for which limit tripped first
                # beyond the documented 429).
                allowed, retry = limiter.check(
                    "ip:" + self.client_address[0])
                if not allowed:
                    raise ApiError(429, "rate_limited",
                                   "Rate limit exceeded; retry later.",
                                   {"Retry-After": str(retry)})
                raise ApiError(401, "unauthorised",
                               "A valid API key is required (Authorization: Bearer <key>).",
                               {"WWW-Authenticate": "Bearer"})
            if config.auth_configured and not result_auth.has_scope("analyse"):
                self._audit(result_auth, request_id, "analyse",
                            "forbidden_scope")
                raise ApiError(403, "forbidden",
                               "This API key lacks the 'analyse' scope.")
            self._audit(result_auth, request_id, "analyse",
                        "authenticated" if result_auth.authenticated
                        else "unauthenticated_loopback")
            # Per-key bucket when identified (a shared NAT/proxy IP no
            # longer merges distinct clients); per-IP otherwise.
            bucket = ("key:" + result_auth.key_id
                      if result_auth.key_id
                      else "ip:" + self.client_address[0])
            allowed, retry = limiter.check(bucket)
            if not allowed:
                raise ApiError(429, "rate_limited",
                               "Rate limit exceeded; retry later.",
                               {"Retry-After": str(retry)})
            if len(self.headers.get_all("Content-Type", [])) > 1:
                raise ApiError(400, "invalid_request",
                               "Duplicate Content-Type headers.")
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if ctype != "application/json":
                raise ApiError(415, "unsupported_media_type",
                               "Content-Type must be application/json.")
            if self.headers.get("Transfer-Encoding"):
                raise ApiError(411, "length_required",
                               "Chunked transfer encoding is not supported; send Content-Length.")
            if len(self.headers.get_all("Content-Length", [])) > 1:
                raise ApiError(400, "invalid_request",
                               "Duplicate Content-Length headers.")
            raw_length = self.headers.get("Content-Length")
            if raw_length is None:
                raise ApiError(411, "length_required", "Content-Length is required.")
            try:
                length = int(raw_length)
            except ValueError:
                raise ApiError(400, "invalid_request", "Invalid Content-Length.") from None
            if length < 0:
                raise ApiError(400, "invalid_request", "Invalid Content-Length.")
            if length > config.max_body_bytes:
                raise ApiError(413, "body_too_large",
                               f"Request body exceeds {config.max_body_bytes} bytes.")
            # Acquire the concurrency slot BEFORE reading/parsing the body,
            # not just before the analysis. Otherwise max_connections
            # clients could each hold a max_body_bytes body plus its parsed
            # JSON in memory at once (64 x 10 MiB by default, before JSON
            # expansion) and OOM the 512 MiB container. The slot therefore
            # covers body read, JSON parse, document/PDF parsing and the
            # analysis. Trade-off: a slow body holds a slot (bounded by the
            # 30 s socket timeout), and a busy 503 is sent before the body
            # is read, so the connection is closed with the body unsent.
            if not semaphore.acquire(blocking=False):
                raise ApiError(503, "busy",
                               "Too many concurrent analyses; retry shortly.",
                               {"Retry-After": "1"})
            started = time.monotonic()
            try:
                raw = self.rfile.read(length) if length else b""
                if len(raw) != length:
                    raise ApiError(400, "invalid_request",
                                   "Request body truncated.")
                try:
                    payload = json.loads(
                        raw.decode("utf-8"),
                        object_pairs_hook=_object_no_duplicates,
                        parse_constant=_reject_json_constant)
                except (UnicodeDecodeError, json.JSONDecodeError, ValueError,
                        RecursionError):
                    raise ApiError(400, "invalid_json",
                                   "Request body is not valid JSON.") from None
                docs, options = parse_analyse_request(payload, config)
                extractor = None
                if options["extraction"] == "model":
                    if not result_auth.has_scope("model"):
                        self._audit(result_auth, request_id, "model",
                                    "forbidden_scope")
                        raise ApiError(
                            403, "forbidden",
                            "Model extraction requires an authenticated "
                            "API key with the 'model' scope.")
                    if not config.model.extraction_enabled:
                        raise ApiError(
                            503, "model_not_enabled",
                            "Model extraction is not enabled on this "
                            "server (HS_MODEL_ENABLED + "
                            "HS_MODEL_EXTRACTION_ENABLED); no silent "
                            "fallback to offline was performed.")
                    extractor = ModelExtractor(
                        ModelClient(config.model,
                                    transport=model_transport),
                        config.model.max_calls_per_request)
                try:
                    if extractor is None:
                        result = analyse_documents(
                            docs, l_max=options["l_max"],
                            max_findings=options["max_findings"])
                    else:
                        result = analyse_documents(
                            docs, l_max=options["l_max"],
                            max_findings=options["max_findings"],
                            extractor=extractor,
                            extraction_mode="model")
                except ModelIdentityMismatch:
                    _log("model_identity_mismatch", level="warning",
                         request_id=request_id,
                         key_id=result_auth.key_id,
                         requested_model=config.model.model_name,
                         endpoint_host=config.model.endpoint_host)
                    raise ApiError(
                        502, "model_identity_mismatch",
                        "The model endpoint reported a different model "
                        "than the pinned HS_MODEL_NAME; content was "
                        "discarded and no result was produced.") from None
                except (ModelCallError, ModelClientDisabled):
                    raise ApiError(
                        502, "model_call_failed",
                        "The local model call failed or returned "
                        "unusable output; no result was produced and "
                        "no offline fallback was performed.") from None
            finally:
                semaphore.release()
            records = extractor.identity_records if extractor else []
            returned = sorted({r["returned_model"] for r in records
                               if r.get("returned_model")})
            result["meta"] = {
                "request_id": request_id,
                "duration_ms": round((time.monotonic() - started) * 1000, 1),
                "engine_version": __version__,
                "documents_submitted": len(docs),
                "extraction_mode": options["extraction"],
                "key_id": result_auth.key_id,
                # Identity for THIS result: offline = no model ran;
                # model = requested AND returned per call, exact match
                # enforced before any content was used.
                "model_identity": {
                    "provider": config.model.provider or "none",
                    "enabled": config.model.enabled,
                    "extraction_enabled":
                        config.model.extraction_enabled,
                    "requested_model": config.model.model_name or None,
                    "returned_model": (returned[0]
                                       if len(returned) == 1 else None),
                    "returned_models": returned,
                    "identity_match": (all(r["identity_match"]
                                           for r in records)
                                       if records else None),
                    "calls_made": len(records),
                    "records": records},
            }
            _log("analyse", request_id=request_id, documents=len(docs),
                 total_chars=sum(len(d.text) for d in docs),
                 candidate_pairs=len(result["candidate_pairs"]),
                 extraction_mode=options["extraction"],
                 key_id=result_auth.key_id,
                 scopes=sorted(result_auth.scopes),
                 model_provider=config.model.provider or "none",
                 model_enabled=config.model.enabled,
                 model_extraction_enabled=config.model.extraction_enabled,
                 requested_model=config.model.model_name or None,
                 returned_models=returned,
                 model_calls_made=len(records),
                 duration_ms=result["meta"]["duration_ms"])
            return self._send(200, result, "application/json", request_id)

        # Every method routes through _handle so unknown methods get the
        # JSON envelope + security headers, never the stdlib HTML 501.
        do_GET = do_POST = do_HEAD = do_PUT = do_PATCH = do_DELETE = \
            do_OPTIONS = do_TRACE = do_CONNECT = _handle

    return Handler


class _BoundedServer(ThreadingHTTPServer):
    """Threading server with a hard cap on simultaneous connections, so
    slow-loris / connection floods cannot spawn unbounded threads.
    Excess connections are closed immediately. Handler threads are
    non-daemon and joined on server_close(), so graceful shutdown waits
    for in-flight work. That wait is bounded by the socket timeout
    and the 120 s whole-request PDF budget, but NOT by any analysis CPU
    timeout (none exists): an orchestrator stop grace period shorter
    than the in-flight work will SIGKILL it. Compose sets 150 s."""
    daemon_threads = False
    block_on_close = True

    def __init__(self, address, handler, max_connections):
        self._conn_sem = threading.BoundedSemaphore(max_connections)
        super().__init__(address, handler)

    def process_request(self, request, client_address):
        if not self._conn_sem.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._conn_sem.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._conn_sem.release()


class _BoundedServerV6(_BoundedServer):
    # ThreadingHTTPServer defaults to AF_INET, so an HS_HOST=::1 bind
    # (which is_loopback_host accepts) would fail without this.
    address_family = socket.AF_INET6


def create_server(config, model_transport=None):
    cls = _BoundedServerV6 if ":" in config.host else _BoundedServer
    return cls((config.host, config.port),
               make_handler(config, model_transport=model_transport),
               config.max_connections)


def main(argv=None):
    logging.basicConfig(level=logging.INFO, stream=sys.stderr,
                        format="%(message)s")
    try:
        config = Config.from_env()
    except ValueError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 2
    logging.getLogger("horizonseed_engine").setLevel(config.log_level)
    if (not config.auth_configured and not config.allow_unauthenticated
            and not is_loopback_host(config.host)):
        print("configuration error: no API keys configured "
              "(HS_API_KEYS / HS_API_KEYS_FILE / HS_API_KEY) and HS_HOST "
              f"{config.host!r} is not loopback; refusing to serve "
              "/analyse unauthenticated. Configure scoped keys, bind "
              "loopback, or set HS_ALLOW_UNAUTHENTICATED=1 if a "
              "proxy/container port mapping already restricts access "
              "to localhost.", file=sys.stderr)
        return 2
    if config.api_key and len(config.api_key) < 16 \
            and not is_loopback_host(config.host):
        # A short legacy key is an admin credential; warning-only is
        # not enough once it is reachable off-host. Loopback dev use
        # keeps working (startup warning below).
        print("configuration error: legacy HS_API_KEY is shorter "
              "than 16 characters and HS_HOST "
              f"{config.host!r} is not loopback; refusing to serve "
              "with a weak admin key. Use scoped HS_API_KEYS with "
              "CSPRNG keys (openssl rand -hex 32).", file=sys.stderr)
        return 2
    try:
        server = create_server(config)
    except OSError as exc:
        # Bad bind address, port in use, permission: operator error, not
        # a crash. No traceback (it adds nothing and can look like a leak).
        print(f"startup error: cannot bind {config.host}:{config.port}: "
              f"{exc.strerror or exc}", file=sys.stderr)
        return 2
    host, port = server.server_address[:2]
    if not config.auth_configured:
        _log("startup_warning", level="warning",
             message="No API keys configured: /analyse is "
                     "unauthenticated (offline only; model extraction "
                     "still requires a model-scope key). Bind to "
                     "localhost only or configure HS_API_KEYS before "
                     "exposing.")
    elif config.api_key and len(config.api_key) < 16:
        _log("startup_warning", level="warning",
             message="Legacy HS_API_KEY is shorter than 16 characters; "
                     "use scoped HS_API_KEYS with CSPRNG keys "
                     "(e.g. openssl rand -hex 32).")
    if any(r.source == "legacy" for r in config.api_keys):
        _log("startup_warning", level="warning",
             message="Legacy HS_API_KEY in use (id 'legacy', admin "
                     "scope). Migrate to scoped HS_API_KEYS / "
                     "HS_API_KEYS_FILE for per-client audit.")
    if config.model.enabled:
        _log("startup_warning", level="warning",
             message="HS_MODEL_ENABLED=1: model "
                     f"{config.model.provider}/{config.model.model_name} "
                     f"at {config.model.endpoint_host}; extraction "
                     + ("OPT-IN ENABLED (model scope + per-request "
                        "options.extraction=model, budget "
                        f"{config.model.max_calls_per_request}/request)"
                        if config.model.extraction_enabled else
                        "not wired into /analyse (explicit caller "
                        "use only; /analyse remains offline)"))
    _log("startup", host=host, port=port, version=__version__,
         auth_configured=config.auth_configured,
         auth_key_ids=[r.key_id for r in config.api_keys],
         auth_scopes={r.key_id: sorted(r.scopes)
                      for r in config.api_keys},
         model_provider=config.model.provider or "none",
         model_enabled=config.model.enabled,
         model_extraction_enabled=config.model.extraction_enabled,
         requested_model=config.model.model_name or None,
         model_endpoint_host=config.model.endpoint_host,
         rate_limit_per_minute=config.rate_limit_per_minute,
         max_body_bytes=config.max_body_bytes,
         max_concurrent=config.max_concurrent,
         max_connections=config.max_connections)

    def _shutdown(signum, frame):
        _log("shutdown", signal=signum)
        # shutdown() must not run in the serve_forever thread.
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)
    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close()
        _log("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
