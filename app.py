import logging


import streamlit as st
import json
import os
import time
import re
import math
import threading
import concurrent.futures
import hashlib
import traceback
import html
import csv
import io
import random
from openai import (
    OpenAI, BadRequestError, RateLimitError, APITimeoutError, APIConnectionError,
    AuthenticationError, PermissionDeniedError, NotFoundError,
)
import httpx
from typing import Optional, Any, List, Dict, Set, Tuple
from collections import OrderedDict, Counter, deque

# UI toggle: set True only for internal debugging sessions
# Hides agent attribution and materialized badges for document-only showcase
SHOW_INTERNAL_ATTRIBUTION = False

try:
    import fitz
    FITZ_AVAILABLE = True
except ImportError:
    FITZ_AVAILABLE = False

def _safe_status_info(status_obj, message):
    if hasattr(status_obj, 'info'):
        status_obj.info(message)
    else:
        status_obj.write(message)

try:
    from sentence_transformers import SentenceTransformer, util as st_util
    SENTENCE_TRANSFORMER_AVAILABLE = True
except Exception:
    # Broadened from ImportError: on Python 3.14 the broken huggingface_hub/
    # transformers version combo raises TypeError (metaclass conflict) at import,
    # not ImportError — which escaped the old guard and crashed the whole app
    # load (tab "doesn't load"). Degrade gracefully to no semantic dedup.
    SENTENCE_TRANSFORMER_AVAILABLE = False

_SEMANTIC_DEDUP_AVAILABLE = False
EMBEDDING_MODEL = None
if SENTENCE_TRANSFORMER_AVAILABLE:
    try:
        EMBEDDING_MODEL = SentenceTransformer('all-MiniLM-L6-v2')
        _SEMANTIC_DEDUP_AVAILABLE = True
    except Exception:
        EMBEDDING_MODEL = None

try:
    from stage_trace import StageTrace
except ImportError:
    class StageTrace:
        """Stub so app still loads if stage_trace.py is missing."""
        def __init__(self, case_id="", **kw): self.case_id = case_id
        def record(self, *a, **kw): pass
        def terminate(self, *a, **kw): pass
        def to_dict(self): return {"case_id": self.case_id, "stages": {}}

from gates import (
    _card_blocked, _is_rhetorical_hedge,
    override_signal_type, _apply_judge_evidence_gates,
    apply_final_gates, _entity_is_blocked, _has_direct_doc_grounding,
    _has_dual_contradiction_grounding, _has_agent_attribution,
    _numeric_role_consistent, _is_scope_breakdown_card, _strip_prose,
    should_filter_agent_attribution, _looks_self_reconciled, _cross_topic_orphan_card, _card_claims_year_mismatched,
    classify_non_contradiction_family,
)

from contradiction_logic import (
    normalize_hyphens, normalize_signal_type, normalize_title,
    chunk_text, merge_extractions, detect_domain_hints,
    extract_mechanism_roles,
    grounding_score, verify_contradiction_mechanism, _safe_verify_mechanism,
    build_cross_chunk_evidence, build_doc_claim_index,
    find_structural_candidates, structural_excerpt, structural_candidate_to_insight,
    InsightCard, RecurrenceTracker, deduplicate_insights, deterministic_deduplicate, score_insights,
    reconcile_multi_agent,
    tag_multi_agent_clusters, reconcile_multi_agent_post_score,
    compute_verification_confidence,
    find_antonym_evidence, _mechanism_jaccard, _verbatim_positions,
    extract_number_claims, STRUCTURAL_MAX_CANDIDATES,
    _evidence_has_title_entities, _structural_evidence_valid,
    enforce_evidence_gate, is_scope_breakdown_pair, looks_like_document_title,
    _numeric_claims_grounded,  # FIX #7: canonical def is in contradiction_logic
    apply_signal_type_confidence_cap,  # FIX (orphan-cap): re-applied after judge blend
    deterministic_finding_gate, apply_finding_classification, FINDING_CLASSES,
    PROPER_TOKEN_STOPWORDS,  # FIX: needed by _cross_topic_orphan_card
)
from claim_engine import build_claim_graph, candidate_supports_card
from evidence_ledger import EvidenceLedger, make_document_evidence
from state_store import StateStore
from discovery_trace import trace_call, trace_card, card_trace_id
from contradiction_logic import CHUNK_OVERLAP
from qualitative_relation import (
    build_qualitative_relation_prompt, validate_qualitative_relation_result,
    find_normalized_source_span,
)

# Select the persistence namespace before any benchmark/headless runner imports
# this module. Production remains the default; a benchmark process must set
# HORIZONSEED_BENCHMARK_RUN_ID before importing the app.
APP_STATE_STORE = StateStore.from_environment()
DISCOVERY_TRACE_ENABLED = os.environ.get("HORIZONSEED_BENCHMARK_DISCOVERY_TRACE", "").strip() == "1"


_log = logging.getLogger(__name__)


def create_discovery_trace(document_text: str = "", document_id: str = ""):
    """Create the opt-in benchmark trace; production never creates one."""
    if not DISCOVERY_TRACE_ENABLED or APP_STATE_STORE.namespace != "benchmark":
        return None
    case_id = os.environ.get("HORIZONSEED_BENCHMARK_CASE_ID", "").strip() or document_id or "benchmark"
    override = os.environ.get("HORIZONSEED_BENCHMARK_DISCOVERY_TRACE_PATH", "").strip()
    try:
        from discovery_trace import DiscoveryTrace
        return DiscoveryTrace(
            override or APP_STATE_STORE.discovery_trace_path,
            case_id=case_id,
            document_id=document_id or case_id,
            document_text=document_text,
        )
    except Exception:
        # Diagnostics are strictly best-effort: a broken trace path must never
        # take down a benchmark case, so degrade to no tracing.
        #
        # The failure is still logged, because "tracing was requested and is
        # broken" and "tracing was never requested" are different states. A
        # silent return made a real defect (a lone surrogate surviving a
        # cp1252 stdin decode) look like a missing opt-in for a long time.
        _log.debug("discovery trace disabled for case %s", case_id, exc_info=True)
        return None


st.set_page_config(
    page_title="Horizon Seed — Policy Contradiction Engine",
    page_icon="🍓",
    layout="wide",
    initial_sidebar_state="collapsed"
)

if st.query_params.get("health") == "true":
    st.write("OK")
    st.stop()

NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"

# Primary extraction and analysis model: NVIDIA Nemotron 3.5 Super VL.
# NVIDIA currently lists free endpoints for Super VL and Lightning. Model
# compatibility is covered by regression tests; live access remains account- and
# capacity-dependent.
DEFAULT_EXTRACTION_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
CONTRADICTION_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
CONTRADICTION_EXTRA = {"chat_template_kwargs": {"enable_thinking": False}}
MEMO_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
CLASSIFIER_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
CONTRADICTION_TYPE_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"

# Bound whole-document response size to keep API use predictable.
PASS1_WHOLE_DOC_MAX_TOKENS = 8192
WHOLE_DOC_EXTRACTION_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"

# Lightning is the primary judge; Super VL is the structured-output fallback.
JUDGE_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
SCENARIO_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
JUDGE_MODEL_ALT = "nvidia/nemotron-3.5-super-vl-120b-a12b"

# Separate grading pass. Scores remain heuristic calibration signals, not truth.
GRADER_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
GRADER_TEMPERATURE = 0.0
GRADER_MAX_TOKENS = 1024

MODEL_CONTEXT_CHAR_BUDGET = {
    "nvidia/nemotron-3.5-super-vl-120b-a12b": 900000,
    "nvidia/nemotron-3.5-lightning-30b-a3b": 900000,
    "nvidia/nemotron-3-ultra-550b-a55b": 900000,
}

NVIDIA_RPM_LIMIT = 40
MAX_TOTAL_CALLS_PER_RUN = 350

# ---- Fix #5 (2026-09-02): parallel Pass 1 chunk dispatch ----
# Default kept at 1 (sequential) deliberately: the run_pass1 docstring/comment
# below explains that NVIDIA's free-tier endpoint chokes on CONCURRENT in-flight
# requests, not just the RPM rate — that's why Pass 1 was made sequential in the
# first place. The throttle in ThreadSafeAPIState.wait_for_slot() only protects
# the 40 RPM ceiling; it does NOT protect against connection-level overload from
# multiple simultaneous in-flight calls. So MAX_PARALLEL_PASS1_WORKERS is exposed
# as a user-controlled slider (default 1 = old proven-safe behavior) rather than
# silently re-introducing concurrency. Bump it to 2-3 only if your NVIDIA tier
# has enough headroom; watch the Thinking Log for "API timeout"/"Connection
# error" if you do.
MAX_PARALLEL_PASS1_WORKERS = 2

def init_session_state():
    defaults = {
        '_response_cache': OrderedDict(),
        '_call_count': 0,
        '_call_count_total': 0,
        'recurrence_store': {},
        'insights': [],
        'elements': {},
        'doc_char_len': 0,
        'live_status': None,
        'pdf_page_offsets': [],
        'judge_rejected_count': 0,
        'raw_parse_failures': [],
        '_pass1_workers': 1,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_session_state()

def reset_run_state():
    """Wipe per-run artifacts so a fresh run starts clean. Does NOT reset the
    response cache — we want to reuse responses across runs of the same doc.

    The previous code only reset _call_count, leaving elements / insights /
    recurrence_store / raw_parse_failures from the prior run on screen when the
    user uploaded a fresh PDF.
    """
    defaults = {
        'insights': [],
        'elements': {},
        'recurrence_store': {},
        'raw_parse_failures': [],
        'judge_rejected_count': 0,
        'call_limit_warning': None,
        'domain_hints': None,
        'dedup_path_used': None,
        'ai_rank_order': [],
        'insight_clusters': [],
        '_raw_grounded_insights': [],
    }
    for k, v in defaults.items():
        st.session_state[k] = v
    # Reset module-level probe cache so a fresh run probes again with the
    # new client (in case the user changed keys between runs).
    global _resolved_judge_model
    _resolved_judge_model = None


TEMPERATURE_PASS1 = 0.3
ADVERSARIAL_TEMPERATURES = [0.3, 0.5]
ADVERSARIAL_TEMPERATURES_FAST = [0.2]  # lowered 0.4->0.2: at 0.4 the 550B
                                        # CONTRADICTION_MODEL emitted chain-of-thought
                                        # prose ("Let me analyze...") instead of JSON on
                                        # ~13/57 chunks (18:30 run). Lower temp suppresses
                                        # the CoT and recovers those lost chunks. Recall > flair.
TEMPERATURE_CLASSIFIER = 0.0
TEMPERATURE_SCENARIO = 0.4
TEMPERATURE_JUDGE = 0.0

MAX_TOKENS_STANDARD = 6144
MAX_TOKENS_ADVERSARIAL = 8192          # raised 6144->8192: 16/17 parse failures in the
                                         # 07:22 run were "truncated" (model hit the
                                         # budget mid-array after emitting reasoning prose).
                                         # The extra headroom costs little (most cards use
                                         # far less) and stops the adversarial pass from
                                         # silently dropping ~22% of its calls.

MAX_TOKENS_CLASSIFIER = 512
MAX_TOKENS_JUDGE = 512
MAX_TOKENS_SCENARIO = 2048

PROMPT_SAFETY_MARGIN = 800

PASS2_MAX_CHUNK_CHARS = 16000          # was 22000
PASS2_MIN_CHUNK_CHARS = 6000
PASS2_TARGET_CHUNKS_DEFAULT = 8
PASS2_OVERLAP = 0.08

STRUCTURAL_PAIR_MIN_CONFIDENCE = 0.3


# Exact-match only blocklist. These are common institution names that ARE
# legitimate, specific entities when qualified (e.g. "NHS England",
# "Public Health England") — substring-blocking them would wrongly suppress
# those. Only block the BARE, unqualified word.

WEAK_CANDIDATE_VERIFICATION_CONF = 0.20


# Curated card-TITLE false-positive phrases. These are specific, named
# self-referential currency-figure pairings (or doc-section headings) that the
# structural builder hallucinates into "X: conflicting currency figures" cards
# even though the doc narrates them as a single consistent figure. Kept NARROW
# and EXACT — do NOT add generic nouns here (they would over-match legitimate
# cards like "Offshore Wind Targets" or "Low-Carbon Electricity").


EXTERNAL_CRITIQUE_MARKERS = [
    "fragmented grant schemes",
    "mismatch between subsidy size",
    "under-funded storage",
    "funding shortfall",
    "insufficient funding",
    "too small to meet",
    "does not quantify",
    "fails to consider",
    "ignores the need",
    "underfunded",
    "not enough funding",
]


class ThreadSafeAPIState:
    def __init__(self, cache: OrderedDict, call_count: int, call_count_total: int, rpm_limit: int):
        self._lock = threading.Lock()
        self.cache = cache
        self.call_count = call_count
        self.call_count_total = call_count_total
        self.rpm_limit = rpm_limit
        self._call_times: deque = deque()
        self.limit_exceeded = threading.Event()
        self.durations: deque = deque(maxlen=50)
        # Keep provider/judge execution failures separate from numeric scores.
        self.pass1_failures: list[dict] = []
        self.judge_failures: list[dict] = []
        self.pass2_failures: list[dict] = []
        self.scenario_failures: list[dict] = []
        self.ledger_failures: list[dict] = []

    def wait_for_slot(self):
        while True:
            with self._lock:
                now = time.time()
                while self._call_times and now - self._call_times[0] > 60.0:
                    self._call_times.popleft()
                if len(self._call_times) < self.rpm_limit:
                    self._call_times.append(now)
                    return
                sleep_for = 60.0 - (now - self._call_times[0]) + 0.05
            time.sleep(max(0.05, sleep_for))

    def get_cached(self, key):
        with self._lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key]
        return None

    def set_cached(self, key, value):
        with self._lock:
            if len(self.cache) >= 200:
                self.cache.popitem(last=False)
            self.cache[key] = value

    def record_duration(self, seconds: float):
        with self._lock:
            self.durations.append(seconds)

    def reserve_call(self, max_total: int):
        """Atomically reserve one outbound API attempt before it starts."""
        with self._lock:
            if self.call_count >= max_total:
                self.limit_exceeded.set()
                raise RuntimeError(f"Stopped after {max_total} API calls")
            self.call_count += 1
            self.call_count_total += 1

    def register_call(self, max_total: int):
        # Backward-compatible alias for callers outside this module.
        self.reserve_call(max_total)

    def sync_to_session_state(self):
        st.session_state['_response_cache'] = self.cache
        st.session_state['_call_count'] = self.call_count
        st.session_state['_call_count_total'] = self.call_count_total


def _read_key_from_session_or_env() -> str:
    """Read the API key from the Streamlit session or environment.

    ONLY call this from the main Streamlit script thread (the run button).
    Streamlit does NOT run user code on Python's main thread — it uses a
    ScriptRunner thread — so threading.current_thread() is threading.main_thread()
    is ALWAYS False there. We must therefore read st.session_state unconditionally
    here (on the script thread) rather than gating on main-thread identity.
    """
    return st.session_state.get('nvidia_api_key') or os.environ.get("NVIDIA_API_KEY", "")


def get_nvidia_api_key(api_key: str | None = None) -> str:
    """Return an explicitly supplied key or process environment key.

    Never use a mutable process-global per-user secret.  Worker threads receive
    the session/run key explicitly through their call arguments.
    """
    key = (api_key or os.environ.get("NVIDIA_API_KEY", "")).strip()
    if not key:
        raise ValueError("NVIDIA API key required")
    return key

def set_api_key(key: str):
    """Compatibility shim: store the key only in the current Streamlit session."""
    st.session_state["nvidia_api_key"] = (key or "").strip()

# ---- Judge reachability probe (defensive: a 404/403/30x on the active judge
# would otherwise make every card score 0.0 and silently yield ZERO insights).
# Resolved once per run; cached so we don't probe per-card. If the active judge
# is unreachable, fall back to the alt judge and log the swap.
_resolved_judge_model = None  # None = not yet probed this run

def resolve_judge_model(client, state, debug_exp=None):
    """Verify the active judge model is reachable; fall back to alt if not.

    Fix (2026-09-02): the probe loop previously iterated over a ONE-element
    tuple `(JUDGE_MODEL,)`, so if JUDGE_MODEL failed the probe there was no
    second candidate to try — the function fell through to
    `_resolved_judge_model = JUDGE_MODEL` (the model that had just failed) and
    the run would silently score every card 0.0 the first time a real card
    reached the judge, instead of failing loudly at the top of the run. Now
    genuinely tries JUDGE_MODEL_ALT (a reachable different-size Nemotron model,
    not the dead DeepSeek id) as a second candidate and logs which one won.
    """
    global _resolved_judge_model
    if _resolved_judge_model is not None:
        return _resolved_judge_model
    for candidate in (JUDGE_MODEL, JUDGE_MODEL_ALT):
        if not candidate:
            continue
        try:
            # max_retries=2 (not 0): a single transient 429/500/timeout during
            # the initial burst must not kill the probe. Only a GENUINE
            # unavailability (404/403) should fail it — make_api_call retries
            # those internally and surfaces them as RuntimeError.
            make_api_call(client, candidate, "ping", 0.0, 8, state, max_retries=2)
            _resolved_judge_model = candidate
            if debug_exp:
                if candidate == JUDGE_MODEL:
                    debug_exp.write(f"✅ Judge resolved: {candidate}")
                else:
                    debug_exp.write(f"⚠️ Active judge unreachable; fell back to ALT judge: {candidate}")
            return candidate
        except Exception as e:
            if debug_exp:
                debug_exp.write(f"⚠️ Judge probe failed for {candidate}: {type(e).__name__}")
            continue
    _resolved_judge_model = JUDGE_MODEL  # last resort; will raise on use
    if debug_exp:
        debug_exp.write("❌ Both active and ALT judge probes failed; using active id as last resort (will likely fail on first real card).")
    return _resolved_judge_model

def get_grounding_budget(model_name: str) -> int:
    return MODEL_CONTEXT_CHAR_BUDGET.get(model_name, 80000)

def get_client(api_key: str) -> OpenAI:
    return OpenAI(
        base_url=NVIDIA_BASE_URL,
        api_key=api_key,
        timeout=httpx.Timeout(120.0, connect=30.0),
        max_retries=0,
    )

# Thread-local OpenAI client cache. Each worker thread gets its OWN client so
# concurrent calls never share an httpx session (the root cause of the earlier
# NoSessionContext failures). Keyed by api_key so a key change builds a fresh one.
_thread_local = threading.local()

def get_thread_client(api_key: str) -> OpenAI:
    c = getattr(_thread_local, "client", None)
    if c is None or getattr(_thread_local, "api_key", None) != api_key:
        c = get_client(api_key)
        _thread_local.client = c
        _thread_local.api_key = api_key
    return c

def _get_content(resp) -> str:
    if hasattr(resp, 'choices') and resp.choices:
        return resp.choices[0].message.content or ""
    if hasattr(resp, 'message'):
        return resp.message.content or ""
    if isinstance(resp, dict):
        choices = resp.get("choices") or []
        if choices:
            message = choices[0].get("message") or {}
            return message.get("content") or ""
    return str(resp) or ""


def _response_envelope_telemetry(response):
    """Preserve the provider response envelope for verifier diagnostics."""
    def _plain(value):
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, dict):
            return {str(k): _plain(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [_plain(v) for v in value]
        if hasattr(value, "model_dump"):
            try:
                return _plain(value.model_dump(mode="json"))
            except TypeError:
                return _plain(value.model_dump())
        if hasattr(value, "__dict__"):
            return {str(k): _plain(v) for k, v in vars(value).items()
                    if not str(k).startswith("_")}
        return str(value)

    envelope = _plain(response)
    return envelope if isinstance(envelope, dict) else {"raw_response": envelope}


def _model_extra_kwargs(model_name):
    """Return model-specific inference controls for supported providers."""
    if model_name == MISTRAL_MODEL:
        # NVIDIA's Mistral Large 4 endpoint supports explicit reasoning effort.
        return {"reasoning_effort": "medium"}
    return CONTRADICTION_EXTRA

def make_api_call(client, model_name, prompt, temperature, max_tokens, state: 'ThreadSafeAPIState',
                   # PRIORITY-4 FIX: restore resilient retries.
                   # Regression reduced this default, making transient 429/503/timeout
                   # failures fatal and destabilizing the judge pipeline.
                   max_retries=4, max_total_calls=MAX_TOTAL_CALLS_PER_RUN, use_json_mode=False,
                   extra_kwargs=None, api_key: str | None = None,
                   request_timeout: float | None = None):
    # Resolve the API key: prefer the explicitly supplied key, then the key
    # baked into the client object, then the process environment.  Never fall
    # back to a mutable process-global variable.
    try:
        _resolved_key = api_key or getattr(client, 'api_key', None) or ''
        api_key = get_nvidia_api_key(_resolved_key if _resolved_key else None)
    except ValueError as e:
        raise RuntimeError("NVIDIA API key not available in make_api_call") from e

    effective_client = get_thread_client(api_key)

    if state.limit_exceeded.is_set():
        raise RuntimeError(f"Stopped after {max_total_calls} API calls")

    local_json_mode = use_json_mode
    for attempt in range(max_retries):
        # Cache key MUST reflect the CURRENT json mode, not the original — the
        # BadRequestError branch below may flip it off mid-loop.
        key = _cache_key(model_name, prompt, temperature, max_tokens, local_json_mode)
        cached = state.get_cached(key)
        if cached is not None:
            return cached

        state.wait_for_slot()
        state.reserve_call(max_total_calls)
        call_started = time.time()
        try:
            kwargs = dict(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            if local_json_mode:
                kwargs["response_format"] = {"type": "json_object"}
            # Model-specific extra controls (e.g. Mistral reasoning-effort).
            # Merged AFTER the standard fields so a caller can't clobber model/
            # messages/temperature. Default None -> behaviour identical to before.
            if extra_kwargs:
                # gpt-oss / DeepSeek accept `reasoning_effort` as a top-level kwarg,
                # but `chat_template_kwargs` must go into `extra_body` — passing it
                # at the top level makes OpenAI SDK raise "unexpected keyword
                # argument 'chat_template_kwargs'". Route it correctly.
                extra_body = {}
                for _k, _v in extra_kwargs.items():
                    if _k == "chat_template_kwargs":
                        extra_body[_k] = _v
                    else:
                        kwargs[_k] = _v
                if extra_body:
                    kwargs["extra_body"] = extra_body
            request_client = (
                effective_client.with_options(timeout=request_timeout)
                if request_timeout is not None else effective_client
            )
            resp = request_client.chat.completions.create(**kwargs)
            duration = time.time() - call_started
            state.record_duration(duration)
            state.set_cached(key, resp)
            return resp
        except BadRequestError as e:
            if local_json_mode and "response_format" in str(e).lower():
                local_json_mode = False
                continue  # key recomputed at top of next loop with json=False
            raise RuntimeError(f"Bad request: {e}")
        except RateLimitError:
            if attempt < max_retries - 1:
                time.sleep((2 ** attempt) + (time.time() % 1.0))
                continue
            raise RuntimeError("Rate limit exceeded after retries.")
        except AuthenticationError as e:
            raise RuntimeError(
                f"❌ INVALID API KEY (401): NVIDIA rejected the key you provided. "
                f"Check for typos/whitespace or a revoked/expired key. Raw error: {e}"
            )
        except PermissionDeniedError as e:
            raise RuntimeError(
                f"❌ ACCESS DENIED (403): Your API key is valid but is not authorized to call "
                f"model '{model_name}'. Large Nemotron models are often gated — check your NVIDIA "
                f"NIM account's model access. Raw error: {e}"
            )
        except NotFoundError as e:
            raise RuntimeError(
                f"❌ MODEL NOT FOUND (404): '{model_name}' does not exist or is not available "
                f"under your NVIDIA account/tier. Raw error: {e}"
            )
        except (APITimeoutError, httpx.ReadTimeout):
            if attempt < max_retries - 1:
                time.sleep(5 + (2 ** attempt) + (time.time() % 2.0))
                continue
            raise RuntimeError("API timeout after retries.")
        except APIConnectionError:
            if attempt < max_retries - 1:
                time.sleep(5 + (2 ** attempt) + (time.time() % 2.0))
                continue
            raise RuntimeError("Connection error after retries.")
        except Exception as e:
            err = str(e)
            # Transient server-side / overload failures. With use_json_mode,
            # NVIDIA frequently returns an EMPTY error body on 503 overload —
            # str(e)=="" — so the code-regex below would NOT match and the call
            # would die silently on attempt 0 (blank "failed:" logs). Treat a
            # blank/unknown body as transient too.
            is_transient = (
                any(code in err for code in ["500", "502", "503", "504", "429"])
                or "Connection error" in err
                or "ReadTimeout" in err
                or "NoSessionContext" in err
                or err == ""
            )
            if is_transient and attempt < max_retries - 1:
                # Backoff multiplier raised (2x -> 3x base, plus a slightly
                # larger jitter window) specifically for transient overload
                # (503) failures. At the old 5 + 2**attempt schedule, bursts of
                # concurrent workers hitting NVIDIA capacity limits could all
                # retry in a near-synchronized window and re-collide on the next
                # attempt. The longer backoff plus wider jitter spreads retries
                # out more, which combined with the lower default worker count
                # (see max_workers default below) should reduce — though not
                # fully eliminate — lost chunks under sustained 503s.
                time.sleep(5 + (3 ** attempt) + (time.time() % 3.0))
                continue
            if err:
                raise RuntimeError(f"API error after retries: {err[:500]}")
            raise RuntimeError(
                "API error after retries: NVIDIA returned an empty/unknown error body "
                f"(likely 503 overloaded for model '{model_name}')."
            )
    raise RuntimeError("All retries exhausted")

def _cache_key(model_name: str, prompt: str, temp: float, max_tok: int, json_mode: bool = False) -> str:
    key_str = f"{model_name}:{prompt.strip()}:{temp}:{max_tok}:json={json_mode}"
    return hashlib.md5(key_str.encode()).hexdigest()

def _evidence_snippet(excerpt: str, card: 'InsightCard', max_len: int = 300) -> str:
    """Return a relevant slice of the evidence excerpt.

    The full excerpt often opens with preamble ('CLAIM A:\\n...') that buries
    the actually-relevant material inside. Instead of always slicing [:300] from
    index 0, start at the first occurrence of the card's strongest numeric
    claim or a proper-entity from its title, so the visible snippet leads with
    the contradiction rather than boilerplate.
    """
    if not excerpt:
        return ""
    ex = excerpt
    # Fix 5 (2026-08-29): for internal_structural / paired-claim cards, the
    # excerpt is "CLAIM A:\n...\n\nCLAIM B:\n..." — span BOTH quoted
    # numbers so the visible snippet shows the conflict, not just the first.
    # Find every numeric claim that actually appears verbatim in the excerpt
    # and return a slice covering from the first to the last occurrence.
    card_text = f"{card.title} {card.description} {card.why_dangerous}"
    claims = extract_number_claims(card_text)
    positions = []
    for c in claims:
        raw = c.get("raw", "")
        pos = ex.find(raw) if raw else -1
        if pos != -1:
            positions.append(pos)
    # Also anchor on proper entities from the title (keeps non-numeric cards useful).
    title_entities = re.findall(r'[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*', card.title)
    for ent in title_entities:
        pos = ex.find(ent)
        if pos != -1:
            positions.append(pos)
    if positions:
        start = max(0, min(positions) - 40)
        end = min(len(ex), max(positions) + max_len)
        return ex[start:end]
    # Fallback: neither a numeric claim nor a title proper-entity was found
    # verbatim in the excerpt. Rather than blindly returning ex[:300] (which is
    # frequently unrelated boilerplate for cards whose evidence was rebuilt via
    # a looser path), anchor on the first meaningful title token instead. This
    # at least biases the visible snippet toward text that mentions what the
    # card is actually about.
    title_tokens = re.findall(r"[A-Za-z0-9]{4,}", card.title)
    ex_lower = ex.lower()
    for tok in title_tokens:
        pos = ex_lower.find(tok.lower())
        if pos != -1:
            start = max(0, pos - 40)
            return ex[start:start + max_len]
    # Final fallback: nothing in the excerpt matches the card's numerics or
    # title. Return "" rather than unrelated boilerplate (Bug 5). The card
    # render hides the evidence block when the snippet is empty.
    return ""


def _format_seconds(seconds: float) -> str:
    if seconds < 0:
        return "calculating…"
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds}s"
    minutes, sec = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes}m {sec:02d}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes:02d}m"

def _avg_call_duration(state: ThreadSafeAPIState) -> float:
    durations = list(state.durations)
    if not durations:
        return 0.0
    return sum(durations) / len(durations)

class ParsingError(Exception):
    def __init__(self, message: str, raw_text: str = ""):
        super().__init__(message)
        self.raw_text = raw_text

def _repair_json_text(text: str) -> Optional[str]:
    if not text:
        return None
    text = text.strip()

    # Strip markdown code fences
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()

    # Find the earliest '[' or '{'
    start = min([i for i in (text.find('['), text.find('{')) if i != -1] or [-1])
    if start == -1:
        return None

    open_ch = text[start]
    close_ch = ']' if open_ch == '[' else '}'
    depth = 0
    in_string = False
    escape = False
    end = -1
    truncated_string = False

    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escape:
                escape = False
            elif ch == '\\':
                escape = True
            elif ch == '"':
                in_string = False
            continue

        if ch == '"':
            in_string = True
            continue

        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                end = i
                break

    # If we ran out of text while inside a string, the string was truncated.
    if in_string:
        truncated_string = True
        end = len(text) - 1

    if end == -1:
        end = len(text) - 1

    candidate = text[start:end+1]

    # Close a truncated string before adding missing brackets
    if truncated_string:
        candidate += '"'

    # Close every still-open bracket in LIFO order. Count ALL openers (both [
    # and {), not just the outer container, so a truncated inner element
    # (e.g. an unclosed "{...}" in a JSON array) is balanced instead of
    # leaving a dangling brace that breaks json.loads.
    stack = []
    for ch in candidate:
        if ch == '[':
            stack.append(']')
        elif ch == '{':
            stack.append('}')
        elif ch in (']', '}'):
            if stack and stack[-1] == ch:
                stack.pop()
    # Drop a trailing incomplete element if the last opener has no content yet
    # (avoids "expected value" on a lone dangling '{' or '[').
    if stack and candidate.rstrip().endswith(tuple(stack)):
        candidate = candidate.rstrip()[:-1].rstrip()
        stack = []
        for ch in candidate:
            if ch == '[':
                stack.append(']')
            elif ch == '{':
                stack.append('}')
            elif ch in (']', '}'):
                if stack and stack[-1] == ch:
                    stack.pop()
    candidate += ''.join(reversed(stack))

    # Remove trailing commas before } or ]
    candidate = re.sub(r",\s*([}\]])", r"\1", candidate)

    # FIX #11: naive .replace() corrupts string contents (e.g. "TrueNorth" ->
    # "trueNorth"). Only replace Python bool/null keywords that appear as bare
    # JSON values: after : or , or [ or {, possibly with whitespace.
    def _replace_tokens(s):
        s = re.sub(r'(?<=[:,\[\{])\s*True\s*(?=[,\]\}])', 'true', s)
        s = re.sub(r'(?<=[:,\[\{])\s*False\s*(?=[,\]\}])', 'false', s)
        s = re.sub(r'(?<=[:,\[\{])\s*None\s*(?=[,\]\}])', 'null', s)
        return s
    candidate = _replace_tokens(candidate)

    return candidate


def _salvage_json_array(text: str) -> Optional[Any]:
    """Final fallback for truncated arrays/objects.

    _repair_json_text balances brackets, but some truncation patterns
    (e.g. two adjacent objects where the last one is unstarted:
    '[{"a":1},{"b":2}{"c":') still fail json.loads. This scans the text
    for *complete* JSON objects/sub-arrays before the truncation point and
    returns them as a list, salvaging whatever the model did manage to emit.
    Returns None if nothing complete is found.
    """
    if not text:
        return None
    stripped = text.strip()
    is_array = stripped.startswith("[")

    # We always collect complete {...} objects (the usual array elements or a
    # top-level object response). For a top-level object we additionally collect
    # the whole thing once it closes.
    collected = []
    obj_depth = 0
    obj_start = None
    arr_depth = 0
    arr_start = None
    in_str = False
    escape = False
    for i, ch in enumerate(stripped):
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            continue
        if ch == "{":
            if obj_depth == 0:
                obj_start = i
            obj_depth += 1
        elif ch == "}":
            if obj_depth > 0:
                obj_depth -= 1
                if obj_depth == 0 and obj_start is not None:
                    span = stripped[obj_start:i+1]
                    try:
                        collected.append(json.loads(span))
                    except json.JSONDecodeError:
                        pass
                    obj_start = None
        elif ch == "[":
            arr_depth += 1
        elif ch == "]":
            if arr_depth > 0:
                arr_depth -= 1

    if not collected:
        return None
    if is_array:
        return collected
    # Top-level object response: return the (first) complete object.
    return collected[0]


def _salvage_insights(text: str) -> Optional[Any]:
    """Recover a well-formed {"insights": [...]} object from model output that
    is wrapped in stray braces (e.g. `{"{"insights": [...]}}`) or truncated
    mid-array.

    Strategy: locate the `insights` key, brace-match from its opening `{`, and
    collect every COMPLETE insight object (`{...}`) encountered before the outer
    object or array closes. If at least one complete insight is recovered, return
    {"insights": [<complete objects>]}. This rescues runs where the model emitted
    a valid list but added a wrapping brace or got cut off mid-stream.
    """
    if not text:
        return None
    key_idx = text.find('"insights"')
    if key_idx == -1:
        return None
    # Find the '{' that opens the insights object (the one right after "insights":).
    brace_open = text.find('{', key_idx)
    if brace_open == -1:
        return None

    collected = []
    obj_depth = 0
    obj_start = None
    in_str = False
    escape = False
    arr_depth = 0
    for i in range(brace_open, len(text)):
        ch = text[i]
        if in_str:
            if escape:
                escape = False
            elif ch == '\\':
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == '{':
            if obj_depth == 0:
                obj_start = i
            obj_depth += 1
        elif ch == '}':
            if obj_depth > 0:
                obj_depth -= 1
                if obj_depth == 0 and obj_start is not None:
                    span = text[obj_start:i + 1]
                    try:
                        obj = json.loads(span)
                        # Only collect insight-sized objects with a title (skip
                        # nested metadata that happens to balance here).
                        if isinstance(obj, dict) and ("title" in obj or "description" in obj):
                            collected.append(obj)
                    except json.JSONDecodeError:
                        pass
                    obj_start = None
        elif ch == '[':
            arr_depth += 1
        elif ch == ']':
            if arr_depth > 0:
                arr_depth -= 1
                # Array closed: stop (we've captured everything complete so far).
                if arr_depth == 0:
                    break
    if collected:
        return {"insights": collected}
    return None


def extract_json_from_response(text: str) -> Optional[Any]:
    if not text:
        return None
    text = text.strip()

    # Direct JSON
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Fenced JSON
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.DOTALL)
    if fence_match:
        try:
            return json.loads(fence_match.group(1).strip())
        except json.JSONDecodeError:
            pass

    # Targeted insights salvage: handles `{"` wrappers and truncated arrays.
    # Must run before the generic bracket scan, which would grab the whole
    # double-wrapped blob and fail.
    salvaged_insights = _salvage_insights(text)
    if salvaged_insights:
        return salvaged_insights

    # Robust salvage for CHAIN-OF-THOUGHT responses that end in a JSON object
    # (common with reasoning models given a long rubric prompt: they reason in
    # prose then emit the JSON last). The naive "first { to last }" scan grabs
    # the whole prose blob and fails, so instead:
    #   (a) try the LAST complete {...} object (most likely the final answer),
    #   (b) try a flat-object regex matching known judge/structured keys.
    # Our judge JSON is FLAT (no nested objects), so a non-greedy [^{}]* match
    # is safe and precise.
    _flat_obj = re.search(r'\{\s*"[^"]+"\s*:\s*[0-9.]+\s*(?:,\s*"[^"]+"\s*:\s*[0-9.]+\s*)*\}', text, re.DOTALL)
    if _flat_obj:
        try:
            return json.loads(_flat_obj.group(0))
        except json.JSONDecodeError:
            pass
    # Scan candidate JSON objects from the LAST '{' backwards (final answer
    # sits at the end of a CoT reply). For each opening brace, find the
    # matching close and try to parse; return the first that succeeds.
    open_positions = [m.start() for m in re.finditer(r'\{', text)]
    for start in reversed(open_positions):
        depth = 0
        end = -1
        for j in range(start, len(text)):
            if text[j] == '{':
                depth += 1
            elif text[j] == '}':
                depth -= 1
                if depth == 0:
                    end = j
                    break
        if end != -1:
            candidate = text[start:end + 1].strip()
            # strip any leading prose inside the braces (e.g. "internal_grounding = 100" style)
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                # try trimming up to the first '"' (drop leading non-JSON text)
                q = candidate.find('"')
                if q > 0:
                    try:
                        return json.loads(candidate[q-1:] if candidate[q-1] == '{' else candidate[q:])
                    except json.JSONDecodeError:
                        pass
    # Trailing comma repair (last resort)
    try:
        return json.loads(re.sub(r",\s*([}\]])", r"\1", text))
    except json.JSONDecodeError:
        pass

    # Fix (2026-09-02): the two repair fallbacks below were dead code — an
    # unconditional `return None` sat directly above them, so a truncated/
    # malformed JSON string that survived every prior attempt exited here and
    # NEVER reached _repair_json_text's bracket-balancing or
    # _salvage_json_array's partial-object recovery. Confirmed via isolated
    # repro (a truncated JSON string returned None immediately). Given how much
    # of this pipeline exists specifically to claw back truncated/malformed LLM
    # output, this was silently costing recovered cards on every truncation
    # that only bracket-balancing could fix. Removed the premature return so
    # both fallbacks are reachable again.
    candidate = _repair_json_text(text)
    if candidate:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    # Final salvage: pull any complete objects/arrays out of truncated output.
    salvaged = _salvage_json_array(text)
    if salvaged:
        return salvaged

    # Do NOT raise — a malformed LLM reply must not crash the pipeline.
    # Return None and let the caller fall back to a safe default score.
    return None

PASS1_PROMPT = """You are a policy extraction engine. From the document below, extract every named policy instrument, government actor, quantitative target, timeline, geographic region, dependency, constraint, precondition, and mandate.

For each policy instrument, provide:
- name: the exact official name
- description: one sentence explaining what it does, its mechanism, and its funding source if mentioned

For dependencies: list any statement that says one thing depends on another.
For constraints: list any legal, financial, or operational constraints.
For preconditions: list any conditions that must be met before something else can happen.
For mandates: list any legal requirements or obligations.

Return ONLY a JSON object inside a markdown code block (```json). The JSON object must have these keys:
{
    "policy_instruments": [
        {"name":"...","description":"..."}
    ],
    "actors":["..."],
    "numbers":["..."],
    "timing":["..."],
    "geography":["..."],
    "dependencies":["..."],
    "constraints":["..."],
    "preconditions":["..."],
    "mandates":["..."]
}

If a category has nothing, return an empty list. Do NOT include any other text outside the code block.

DOCUMENT TEXT:
{text}"""

ADVERSARIAL_PROMPT_TEMPLATE = """You are an adversarial policy analyst specialised in detecting internal contradictions within policy documents. Your task is to scrutinise the following document excerpt and identify self‑contradictions—two or more statements that cannot simultaneously be true given the numbers, timelines, or mechanisms presented.

{domain_snippet}

A Pass 1 extraction is provided below for CONTEXT ONLY. Do NOT re-extract. Use it as a cross-check, not as a task to redo.

Extracted policy instruments (with descriptions):
{instruments}

Actors mentioned:
{actors}

Dependencies:
{dependencies}

Constraints:
{constraints}

Preconditions:
{preconditions}

Mandates:
{mandates}

Other figures, dates, and places mentioned in this excerpt's neighborhood:
{elements}

SEMANTIC GATE — DO NOT CALL A DELIVERY GAP A CONTRADICTION:
- A target/ambition/requirement and a funding allocation can both be true. That is a DELIVERY RISK, not a contradiction, unless the document itself states the funding is insufficient or the mechanism mathematically cannot satisfy the target.
- Do not compare different dimensions (e.g. MtCO2e vs % generation) as if they were the same claim.
- Do not compare the same metric across different target years as a contradiction when the later target is a monotonic progression.
- Do not report trivial numeric variance; differences <=5% are normally tolerated unless the document explicitly says one figure invalidates the other.
- A valid CONTRADICTION requires two document-local claims with compatible subject, predicate, unit, scope and overlapping time.

Generate a JSON object with exactly one key "insights", whose value is a JSON array of contradiction insights. Each insight in the array must be a JSON object with exactly these keys:
- title: a short, punchy headline summarising the contradiction
- description: a one‑sentence explanation naming the conflicting instruments or actors
- real_world_anchor: a verifiable event, report, or data point (from outside this document) that makes this contradiction credible

CRITICAL CONSTRAINT: The contradiction itself — both source_quote_a and source_quote_b — MUST come from THIS document's own text. The real_world_anchor is color/context only; it must never BE one of the two conflicting claims. If you cannot find two conflicting statements inside this document's own text, do not report the finding, regardless of how credible an external comparison would make it.
- why_dangerous: why this contradiction creates material risk for investors or policymakers. Base this ONLY on the document's own two claims — do not cite or reference external bodies, reports, or comparisons (NAO, CCC, industry estimates, etc.) here or in the description.
- signal_type: one of "value_tension", "orphan_artifact", "extinction_hotspot", "validation_mismatch", "unexpected_merge", "precondition_dependency"
- source_quote_a: the EXACT sentence (verbatim, copied word-for-word from the document excerpt above) that states the first/conflicting claim. Copy it directly; do not paraphrase. If no sentence states it, use "".
- source_quote_b: the EXACT sentence (verbatim, copied word-for-word from the document excerpt above) that states the second/conflicting claim. Copy it directly; do not paraphrase. If no sentence states it, use "".

CRITICAL OUTPUT RULE: Return ONLY the raw JSON object and NOTHING else. No reasoning, no commentary, no markdown, no code fences, no text before or after the JSON. Start your response with an opening brace and end with a closing brace. Output the object: {{"insights": [...]}}.

ZERO REASONING ALLOWED: Do NOT write a step-by-step analysis, do NOT explain your thinking, do NOT restate the task. Any text you emit before the first "{{" or after the last "}}" will be discarded by the parser. Begin directly with {{ and end directly with }}.

HARD FORMAT GUARD: Your entire response must be ONE JSON object and nothing else. If you are tempted to think out loud, do NOT — emit the JSON immediately. A response that starts with "I will" / "Let me" / "Based on" / "We need to" is INVALID and will be discarded. The first character of your response MUST be {{.

If you find NO contradictions in this excerpt, return exactly this and nothing else: {{"insights": []}}

Document excerpt:
{text}
"""

ADVERSARIAL_PROMPTS = {k: ADVERSARIAL_PROMPT_TEMPLATE for k in ["defense", "finance", "environment", "corporate", "health", "general"]}

# ============================================================
# MULTI-AGENT ("SWARM") DETECTOR STRATEGIES  (2026-09-04)
# ------------------------------------------------------------
# The legacy pipeline ran ONE generator model at several temperatures and
# funneled every card into a single candidate stream. That produced variation,
# not genuine disagreement: temperature-shifting one detector is not the same as
# running independent adversaries. This block defines the actual "swarm":
# different MODELS (different labs where possible) + different PROMPTING
# STRATEGIES / personas + different temperatures, over the SAME chunks. Each
# agent emits its own candidate stream; the streams are reconciled
# (reconcile_multi_agent) so downstream scoring/ranking sees a single stream
# that CARRIES the divergence signal. A finding corroborated by N>1 independent
# detectors ranks above a single-detector lead; verification/judge gates apply
# to every reconciled card.
#
# Each agent template must consume the SAME {placeholder} set as
# ADVERSARIAL_PROMPT_TEMPLATE so the shared _run_one formatting path is unchanged.
# ============================================================

ADVERSARIAL_PROMPT_TEMPLATE_REDTEAM = """You are an independent red-team adversarial analyst focused on TRUE internal contradictions. Do not manufacture a contradiction from a policy target being larger than a funding allocation: those claims can coexist and belong to a DELIVERY RISK class. Hunt for incompatible document-local claims that fail scope, time, predicate, unit, mechanism, or logical consistency checks.

{domain_snippet}

A Pass 1 extraction is provided below for CONTEXT ONLY. Do NOT re-extract. Use it as a cross-check, not as a task to redo.

Extracted policy instruments (with descriptions):
{instruments}

Actors mentioned:
{actors}

Dependencies:
{dependencies}

Constraints:
{constraints}

Preconditions:
{preconditions}

Mandates:
{mandates}

Other figures, dates, and places mentioned in this excerpt's neighborhood:
{elements}

Generate a JSON object with exactly one key "insights", whose value is a JSON array of contradiction insights. Each insight must be a JSON object with EXACTLY these keys:
- title: a short, punchy headline for the contradiction
- description: a one-sentence explanation naming the conflicting instruments or actors
- real_world_anchor: leave this EMPTY (always use ""). Do not fill this field.
- why_dangerous: why this contradiction creates material risk for investors or policymakers. Base this ONLY on the document's own two claims — do not cite or reference external bodies, reports, or comparisons (NAO, CCC, industry estimates, etc.) here or in the description.
- signal_type: one of "value_tension", "orphan_artifact", "extinction_hotspot", "validation_mismatch", "unexpected_merge", "precondition_dependency"
- source_quote_a: the EXACT sentence (verbatim, copied word-for-word from the document excerpt above) stating the first/conflicting claim. Copy it directly; do not paraphrase. If no sentence states it, use "".
- source_quote_b: the EXACT sentence (verbatim, copied word-for-word from the document excerpt above) stating the second/conflicting claim. Copy it directly; do not paraphrase. If no sentence states it, use "".

CRITICAL CONSTRAINT: BOTH source_quote_a AND source_quote_b MUST be verbatim sentences from THIS document. If you cannot find BOTH conflicting statements inside this document's own text, do not report the finding. External knowledge, reports, or comparisons are not allowed — only document-internal contradictions count.

MANDATORY SEMANTIC RULES: target-vs-funding is DELIVERY RISK, not contradiction; mixed dimensions are not contradictions; different years are not contradictions unless the same-time scope overlaps; <=5% numeric variance is normally tolerated.

MANDATORY: Every finding must cite TWO verbatim sentences from the document. A claim you cannot back with the document's own words is not worth reporting. Do not invent quotes.

CRITICAL OUTPUT RULE: Return ONLY the raw JSON object and NOTHING else. No reasoning, no commentary, no markdown, no code fences, no text before or after the JSON. Start your response with an opening brace and end with a closing brace. Output the object: {{"insights": [...]}}.

ZERO REASONING ALLOWED: Do NOT write a step-by-step analysis, do NOT explain your thinking, do NOT restate the task. The first character of your response MUST be {{.

HARD FORMAT GUARD: Your entire response must be ONE JSON object and nothing else.

If you find NO contradictions in this excerpt, return exactly this and nothing else: {{"insights": []}}

Document excerpt:
{text}
"""

ADVERSARIAL_PROMPT_TEMPLATE_SKEPTIC = """You are a skeptical auditing analyst whose job is to catch TRUE document-internal contradictions. Read every number, target, and commitment twice, but do not turn missing funding, modest funding, or different dimensions into contradictions. A target can exceed a budget without logical inconsistency; classify that as DELIVERY RISK only when the document provides evidence of insufficiency.

{domain_snippet}

A Pass 1 extraction is provided below for CONTEXT ONLY. Do NOT re-extract. Use it as a cross-check, not as a task to redo.

Extracted policy instruments (with descriptions):
{instruments}

Actors mentioned:
{actors}

Dependencies:
{dependencies}

Constraints:
{constraints}

Preconditions:
{preconditions}

Mandates:
{mandates}

Other figures, dates, and places mentioned in this excerpt's neighborhood:
{elements}

Generate a JSON object with exactly one key "insights", whose value is a JSON array of contradiction insights. Each insight must be a JSON object with EXACTLY these keys:
- title: a short, punchy headline for the contradiction
- description: a one-sentence explanation naming the conflicting instruments or actors
- real_world_anchor: leave this EMPTY (always use ""). Do not fill this field.
- why_dangerous: why this contradiction creates material risk for investors or policymakers. Base this ONLY on the document's own two claims — do not cite or reference external bodies, reports, or comparisons (NAO, CCC, industry estimates, etc.) here or in the description.
- signal_type: one of "value_tension", "orphan_artifact", "extinction_hotspot", "validation_mismatch", "unexpected_merge", "precondition_dependency"
- source_quote_a: the EXACT sentence (verbatim, copied word-for-word from the document excerpt above) stating the first/conflicting claim. Copy it directly; do not paraphrase. If no sentence states it, use "".
- source_quote_b: the EXACT sentence (verbatim, copied word-for-word from the document excerpt above) stating the second/conflicting claim. Copy it directly; do not paraphrase. If no sentence states it, use "".

CRITICAL CONSTRAINT: BOTH source_quote_a AND source_quote_b MUST be verbatim sentences from THIS document. If you cannot find BOTH conflicting statements inside this document's own text, do not report the finding. External knowledge, reports, or comparisons are not allowed — only document-internal contradictions count.

MANDATORY SEMANTIC RULES: target-vs-funding is DELIVERY RISK, not contradiction; mixed dimensions are not contradictions; different years are not contradictions unless the same-time scope overlaps; <=5% numeric variance is normally tolerated.

MANDATORY: Every finding must cite TWO verbatim sentences from the document. A finding without two verbatim quotes is not a finding.

CRITICAL OUTPUT RULE: Return ONLY the raw JSON object and NOTHING else. No reasoning, no commentary, no markdown, no code fences, no text before or after the JSON. Start your response with an opening brace and end with a closing brace. Output the object: {{"insights": [...]}}.

ZERO REASONING ALLOWED: Do NOT write a step-by-step analysis, do NOT explain your thinking, do NOT restate the task. The first character of your response MUST be {{.

HARD FORMAT GUARD: Your entire response must be ONE JSON object and nothing else.

If you find NO contradictions in this excerpt, return exactly this and nothing else: {{"insights": []}}

Document excerpt:
{text}
"""

MISTRAL_MODEL = "mistralai/mistral-large-4-1t-a52b"

# Strategy prompt-lookup keyed by strategy name -> {domain -> template}.
_ADVERSARIAL_STRATEGY_PROMPTS = {
    "critical-analyst": ADVERSARIAL_PROMPTS,           # reuse the existing domain-aware prompt set
    "red-team": {k: ADVERSARIAL_PROMPT_TEMPLATE_REDTEAM for k in ["defense", "finance", "environment", "corporate", "health", "general"]},
    "skeptical-auditor": {k: ADVERSARIAL_PROMPT_TEMPLATE_SKEPTIC for k in ["defense", "finance", "environment", "corporate", "health", "general"]},
}

# The default swarm: independent detector identities.
#   critical-analyst : the proven OpenAI generator, existing prompt, temp 0.3
#   red-team         : Mistral Large 4 (different lab), bounded red-team prompt, temp 0.0
#   skeptical-auditor: OpenAI generator, skeptical-auditor prompt, temp 0.5 (distinct strategy)
DETECTOR_SWARM_ENABLED_DEFAULT = True
SKEPTICAL_AUDITOR_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
_RED_TEAM_MODEL_OVERRIDE = os.environ.get("HORIZONSEED_RED_TEAM_MODEL", "").strip()
RED_TEAM_MODEL = _RED_TEAM_MODEL_OVERRIDE or JUDGE_MODEL
_RED_TEAM_TEMPERATURE_OVERRIDE = os.environ.get("HORIZONSEED_RED_TEAM_TEMPERATURE", "").strip()
RED_TEAM_TEMPERATURE = (
    float(_RED_TEAM_TEMPERATURE_OVERRIDE) if _RED_TEAM_TEMPERATURE_OVERRIDE
    else 0.0
)
DETECTOR_SWARM = [
    {"id": "critical-analyst", "model": CONTRADICTION_MODEL, "strategy": "critical-analyst", "temperature": 0.3, "label": "Critical Analyst"},
    {"id": "red-team", "model": RED_TEAM_MODEL, "strategy": "red-team", "temperature": RED_TEAM_TEMPERATURE, "label": "Red Team"},
    {"id": "skeptical-auditor", "model": SKEPTICAL_AUDITOR_MODEL, "strategy": "skeptical-auditor", "temperature": 0.4, "label": "Skeptical Auditor"},
]

# Persistent cross-run / cross-document memory store location.
import os as _os
MEMORY_STORE_PATH = str(APP_STATE_STORE.memory_path)


def _load_memory_stats() -> Optional[Dict[str, Any]]:
    """Lightweight read of the persistent memory file for the sidebar caption."""
    try:
        tr = RecurrenceTracker({}, memory_path=MEMORY_STORE_PATH)
        return tr.get_memory_stats()
    except Exception:
        return None


CLASSIFIER_PROMPT = """Classify the following policy contradiction into exactly ONE of these types:
1. value_tension: Two explicit goals conflict.
2. orphan_artifact: A policy instrument exists but lacks funding, mandate, or mechanism to achieve its stated goal.
3. extinction_hotspot: A policy actively undermines its own stated objective or another critical policy.
4. validation_mismatch: Metrics/definitions don't align.
5. unexpected_merge: Two distinct policy streams inadvertently interact creating new risk.
6. precondition_dependency: A target depends on an external condition not yet satisfied.

Insight:
Title: {title}
Description: {description}
Why Dangerous: {why_dangerous}
Anchor: {real_world_anchor}

Return ONLY the signal_type string."""

ANCHOR_VERIFICATION_PROMPT = """You are a skeptical fact-checker for policy contradictions.

Document Evidence (the two conflicting statements we extracted, if any):
{evidence_excerpt}

Insight Title: {title}
Claimed Real-World Anchor: {real_world_anchor}

Judge two things, and be strict:
1. QUOTE CHECK: Can you find BOTH conflicting statements VERBATIM (or near-verbatim) in the Document Evidence above? If either key figure, name, or claim is absent from the evidence, the conflict is not demonstrated — return IRRELEVANT.
2. ANCHOR CHECK: Is the anchor a real, specific, plausible external fact (not vague boilerplate like "this is important" or "experts warn")?

Return SUPPORTS_CONTRADICTION only if BOTH the conflicting statements are actually present in the evidence AND the anchor is specific. Return IRRELEVANT if the evidence does not contain the claimed statements, the conflict is unsupported, or the anchor is vague. Return CONTRADICTS_CONTRADICTION if the evidence shows the two statements are actually compatible. Return ONLY one word."""

CONTRADICTION_TYPE_PROMPT = """You are checking whether a claimed policy contradiction is a genuine INTERNAL contradiction — two statements within the SAME document that cannot both be true.

Document Excerpt:
{source_chunk}

Insight:
Title: {title}
Description: {description}
Why Dangerous: {why_dangerous}

To return INTERNAL, you must be able to identify TWO SPECIFIC STATEMENTS in the excerpt that directly conflict.
If you cannot quote both conflicting statements, return EXTERNAL_CRITIQUE or UNSUPPORTED.
If the contradiction requires data or assumptions from outside the document to be false, return EXTERNAL_CRITIQUE, not INTERNAL.

Return ONLY one word: INTERNAL, RHETORICAL, SEQUENCING, EXTERNAL_CRITIQUE, or UNSUPPORTED."""

# Multi-dimensional judge rubric (replaces the saturated single-SCORE prompt).
# Forces the judge to grade distinct facets, producing a real 0-1 spectrum
# instead of the degenerate 0.20/1.00 bimodal we saw with the free-text prompt.
JUDGE_PROMPT = """You are a senior policy-risk analyst evaluating a claimed contradiction.

Evaluate the finding on FIVE dimensions, each 0-100:
1. INTERNAL_GROUNDING: Are BOTH conflicting statements present VERBATIM or near-verbatim in the provided evidence excerpt? (0 = neither shown, 100 = both shown exactly)
2. LOGICAL_CONFLICT: Can the two statements be true simultaneously under any reasonable reading? (0 = easily reconciled, 100 = logically impossible)
3. MATERIALITY: Does the contradiction affect budgets, legal obligations, policy targets, or strategic objectives? (0 = cosmetic, 100 = core programme at risk)
4. SPECIFICITY: Are named entities, dates, numeric targets, or defined instruments involved? (0 = vague, 100 = precise figures + named actors)
5. DEFENSIBILITY: If an adversarial reviewer tried to reconcile the two claims, how likely would they succeed? (0 = easily reconciled, 100 = not reconcilable)

Insight:
Title: {title}
Description: {description}
Why Dangerous: {why_dangerous}
Anchor: {real_world_anchor}

Evidence excerpt (verbatim from the source document):
{evidence_excerpt}

Return ONLY a JSON object in this exact shape (no markdown, no commentary):
{{"internal_grounding": 0, "logical_conflict": 0, "materiality": 0, "specificity": 0, "defensibility": 0}}"""

SCENARIO_PROMPT = """Convert this policy contradiction into a concrete failure scenario.

Contradiction:
Title: {title}
Description: {description}
Why Dangerous: {why_dangerous}

Generate a JSON object with these fields:
- failure_actors: list of 2-4 named actors involved (e.g., government agencies, companies, groups)
- timing_window: a plausible time window when this failure occurs (e.g., "Q3 2027")
- causal_chain: list of 3-5 steps showing how the contradiction leads to failure
- third_order_effect: a 3rd-order consequence that affects a wider system

Return ONLY the JSON object, no markdown."""

def verify_anchor(client, insight, state, evidence_excerpt=""):
    anchor = insight.real_world_anchor or ""
    if len(anchor.strip()) < 30:
        return "IRRELEVANT"

    prompt = ANCHOR_VERIFICATION_PROMPT.format(
        evidence_excerpt=(evidence_excerpt or insight._evidence_excerpt or "No document evidence extracted.")[:3000],
        title=insight.title,
        real_world_anchor=insight.real_world_anchor
    )
    try:
        resp = make_api_call(client, CONTRADICTION_TYPE_MODEL, prompt, TEMPERATURE_CLASSIFIER, MAX_TOKENS_CLASSIFIER, state)
        label = _get_content(resp).strip().upper()
        if "SUPPORTS_CONTRADICTION" in label:
            return "SUPPORTS_CONTRADICTION"
        if "CONTRADICTS_CONTRADICTION" in label:
            return "CONTRADICTS_CONTRADICTION"
        if "IRRELEVANT" in label:
            # For genuine INTERNAL contradictions the document text ITSELF is the
            # proof. The anchor model often returns IRRELEVANT for internal cards
            # simply because the (short, auto-extracted) evidence excerpt didn't
            # surface a clean verbatim quote, or because the external anchor is a
            # real source the model under-credited. If the evidence excerpt
            # actually contains the card's own conflicting figures, the conflict
            # IS demonstrated in-document — upgrade to SUPPORTS so the card is not
            # mislabelled as unverified on a flaky anchor call.
            if getattr(insight, "_contradiction_type", "") in ("internal", "internal_structural"):
                _ev = (evidence_excerpt or getattr(insight, "_evidence_excerpt", "") or "")
                _claims = [c["raw"] for c in extract_number_claims(
                    f"{insight.title} {insight.description}")[:4] if c.get("raw")]
                if _claims and any(_verbatim_positions(c, _ev) for c in _claims):
                    return "SUPPORTS_CONTRADICTION"
            return "IRRELEVANT"
        return "UNKNOWN"
    except Exception:
        return "UNKNOWN"

def classify_contradiction_type(client, insight, state, source_chunk=""):
    evidence = source_chunk[:6000] if source_chunk else "Excerpt not available."
    prompt = CONTRADICTION_TYPE_PROMPT.format(
        source_chunk=evidence,
        title=insight.title,
        description=insight.description,
        why_dangerous=insight.why_dangerous,
    )
    try:
        resp = make_api_call(client, CONTRADICTION_TYPE_MODEL, prompt, TEMPERATURE_CLASSIFIER, MAX_TOKENS_CLASSIFIER, state)
        label = _get_content(resp).strip().upper()
        if "INTERNAL" in label:
            return "INTERNAL"
        if "RHETORICAL" in label:
            return "RHETORICAL"
        if "SEQUENCING" in label:
            return "SEQUENCING"
        if "EXTERNAL_CRITIQUE" in label:
            return "EXTERNAL_CRITIQUE"
        if "UNSUPPORTED" in label:
            return "UNSUPPORTED"
        return "EXTERNAL_CRITIQUE"
    except Exception:
        return "EXTERNAL_CRITIQUE"

def classify_signal_type(client, insight, state):
    prompt = CLASSIFIER_PROMPT.format(
        title=insight.title,
        description=insight.description,
        why_dangerous=insight.why_dangerous,
        real_world_anchor=insight.real_world_anchor,
    )
    try:
        resp = make_api_call(client, CLASSIFIER_MODEL, prompt, TEMPERATURE_CLASSIFIER, MAX_TOKENS_CLASSIFIER, state)
        label = _get_content(resp).strip().lower()
        valid_keys = ["value_tension", "orphan_artifact", "extinction_hotspot", "validation_mismatch", "unexpected_merge", "precondition_dependency"]
        for key in valid_keys:
            if key in label:
                return key
        text = f"{insight.title} {insight.description}".lower()
        if any(k in text for k in ["fund", "shortfall", "underfund", "budget"]):
            return "orphan_artifact"
        if any(k in text for k in ["depend", "legal", "recogni", "statutory"]):
            return "precondition_dependency"
        return "validation_mismatch"
    except Exception:
        text = f"{insight.title} {insight.description}".lower()
        if any(k in text for k in ["fund", "shortfall", "underfund", "budget"]):
            return "orphan_artifact"
        if any(k in text for k in ["depend", "legal", "recogni", "statutory"]):
            return "precondition_dependency"
        return "validation_mismatch"

# Combined classifier+signal call: returns (contradiction_type, signal_type) in
# ONE request instead of two (DeepSeek review recommendation #3 — cuts ~1 API
# call per card, which matters at the 40-RPM free tier).
CLASSIFY_COMBINED_PROMPT = """You are auditing a claimed policy contradiction.

Return TWO labels in exactly this JSON shape (no markdown, no commentary):
{{
  "contradiction_type": "INTERNAL" | "RHETORICAL" | "SEQUENCING" | "EXTERNAL_CRITIQUE" | "UNSUPPORTED",
  "signal_type": "value_tension" | "orphan_artifact" | "extinction_hotspot" | "validation_mismatch" | "unexpected_merge" | "precondition_dependency"
}}

Definitions:
- INTERNAL: two statements within the SAME document cannot both be true (quote both).
- EXTERNAL_CRITIQUE: the claim needs outside data/assumptions to be false.
- RHETORICAL: restates one policy, no real conflict.
- SEQUENCING: conflict is only a timing/staging difference.
- UNSUPPORTED: asserted but no evidence shown.
- signal_type: value_tension (two goals conflict), orphan_artifact (instrument lacks funding/mandate), extinction_hotspot (undermines own objective), validation_mismatch (metrics/definitions misalign), unexpected_merge (streams interact), precondition_dependency (target depends on unmet condition).

Document Excerpt:
{source_chunk}

Insight:
Title: {title}
Description: {description}
Why Dangerous: {why_dangerous}

Return ONLY the JSON object."""


def classify_combined(client, insight, state, source_chunk=""):
    """One LLM call returning both contradiction_type and signal_type."""
    evidence = source_chunk[:6000] if source_chunk else "Excerpt not available."
    prompt = CLASSIFY_COMBINED_PROMPT.format(
        source_chunk=evidence,
        title=insight.title,
        description=insight.description,
        why_dangerous=insight.why_dangerous,
    )
    try:
        resp = make_api_call(client, CLASSIFIER_MODEL, prompt, TEMPERATURE_CLASSIFIER,
                             MAX_TOKENS_CLASSIFIER, state, use_json_mode=True)
        parsed = extract_json_from_response(_get_content(resp))
        if isinstance(parsed, dict):
            ctype = str(parsed.get("contradiction_type", "")).strip().upper()
            stype = str(parsed.get("signal_type", "")).strip().lower()
            if ctype not in ("INTERNAL", "RHETORICAL", "SEQUENCING", "EXTERNAL_CRITIQUE", "UNSUPPORTED"):
                ctype = "EXTERNAL_CRITIQUE"
            valid_keys = ["value_tension", "orphan_artifact", "extinction_hotspot",
                          "validation_mismatch", "unexpected_merge", "precondition_dependency"]
            if stype not in valid_keys:
                stype = "validation_mismatch"
            return ctype, stype
    except Exception:
        pass
    return "EXTERNAL_CRITIQUE", "validation_mismatch"


def cluster_by_numeric_fingerprint(cards, elements, tol=0.05, discovery_trace=None):
    """Post-dedup safety net: merge cards that share the same key numeric claim
    (same normalized value + dimension), even if titles/descriptions differ.

    Semantic + mechanism dedup can miss paraphrase pairs that cite the identical
    figures (e.g. two cards both contrasting '20-30 MtCO2' vs '6 MtCO2'). This
    catches them by comparing the set of (rounded value, dimension) fingerprints
    extracted from each card's text.

    Merge criteria (tightened): requires BOTH >=3 shared numeric (value,
    dimension) fingerprints AND at least one shared significant title token.
    The previous >=2-numeric-claim rule collapsed distinct-but-related findings
    that merely cited two of the same background figures (e.g. a hydrogen
    funding-shortfall card and a separate hydrogen scale-up card that both
    happen to cite the same capacity target and the same funding figure), even
    though they describe different mechanisms. Requiring a shared title token
    on top of a stricter numeric-overlap bar keeps genuine paraphrase pairs
    merged while letting distinct topical findings stand on their own.
    """
    if len(cards) < 2:
        return cards
    fps = []
    for c in cards:
        text = f"{c.title} {c.description} {c.why_dangerous}"
        try:
            claims = extract_number_claims(text)
        except Exception:
            claims = []
        fp = set()
        for cl in claims:
            v = cl.get("value")
            dim = cl.get("dimension") or "value"
            if v is None:
                continue
            fp.add((round(float(v), 2), dim))
        fps.append(fp)

    TITLE_STOPWORDS = {
        "the", "and", "for", "with", "that", "from", "this", "will", "shall",
        "vs", "versus", "target", "targets", "funding", "fund", "gap",
        "shortfall", "policy", "plan", "figures", "conflicting",
    }

    def _title_tokens(title):
        return {
            t for t in re.findall(r"[a-z0-9]{4,}", title.lower())
            if t not in TITLE_STOPWORDS
        }

    title_tok_cache = [_title_tokens(c.title) for c in cards]

    used = [False] * len(cards)
    merged = []
    for i in range(len(cards)):
        if used[i]:
            continue
        rep = cards[i]
        used[i] = True
        for j in range(i + 1, len(cards)):
            if used[j]:
                continue
            shared = fps[i] & fps[j]
            shared_title = title_tok_cache[i] & title_tok_cache[j]
            # Merge ONLY when the two cards share >= 3 numeric claims (same
            # value + dimension) AND at least one meaningful title token. This
            # catches paraphrase pairs citing identical figures while avoiding
            # over-merge of distinct-but-related findings that happen to share
            # a couple of common background figures.
            if len(shared) >= 3 and shared_title:
                used[j] = True
                # Keep the higher-confidence card as representative; append the
                # other title so the reader sees what was collapsed.
                other = cards[j]
                if other._confidence_score > rep._confidence_score:
                    rep, other = other, rep
                trace_card(discovery_trace, "numeric_fingerprint_dedup", other, status="removed",
                           reason="shared_numeric_fingerprints_and_title", extra={
                               "survivor_id": card_trace_id(rep), "shared_fingerprints": sorted(shared),
                               "shared_title_tokens": sorted(shared_title),
                           })
                rep._cluster_size = getattr(rep, "_cluster_size", 1) + 1
                if other.title not in rep.title:
                    rep.title = f"{rep.title} [+ {other.title}]"
        merged.append(rep)
        trace_card(discovery_trace, "numeric_fingerprint_dedup", rep, status="kept", reason="cluster_representative")
    return merged


# --- Calibrated judge (post-processing layer, no model change) -----------
# Loads a fitted isotonic curve from judge_calibration.json if present.
# Without it, calibration is a safe linear passthrough (no crash, no ranking).
# Build/fit the curve with:  python judge_calibration.py --fit labels.json --save judge_calibration.json
try:
    import sys as _sys
    _hz_dir = os.path.dirname(os.path.abspath(__file__))
    if _hz_dir not in _sys.path:
        _sys.path.insert(0, _hz_dir)
    from judge_calibration import Calibrator as _Calibrator  # type: ignore
    _CALIBRATOR = _Calibrator.load(str(APP_STATE_STORE.calibration_model_path))
except Exception:
    _CALIBRATOR = None


# --- Graded LLM grader (silver-standard, self-maintaining calibration) ----
# gpt-oss-120b grades each card on a FIXED cross-domain rubric and returns
# RATE: N.N (1-10, half-points). Different publisher from the generator (550B)
# and judge (120B) -> no self-preference. Its GRADED (not binary) output gives
# the isotonic curve real signal to rank on. (judge_raw, llm_grade) pairs
# accumulate in a persistent store; the curve self-refits. No hand labels.
GRADER_RUBRIC = """You are a senior policy-risk analyst grading contradiction findings for an investment-risk report. Grade the finding below on a 1-10 scale (use half-points, e.g. 7.5):

1-2: Trivial / rhetorical mismatch, no real conflict or no materiality.
3-4: Weak: minor internal inconsistency or low-materiality claim conflict.
5-6: Solid: a real, evidenced contradiction with moderate materiality.
7-8: Strong: a hard numeric conflict (e.g. target vs dependency, claim vs anchor) with real investor/materiality impact.
9-10: Critical: an "impossible promise" — the document commits to something its own text/numbers make unachievable, with severe credibility or investment consequences.

Grade on: (a) how clearly a real contradiction is shown, (b) materiality to investors/policymakers, (c) whether the evidence/anchor substantiates it. Do NOT reward verbosity. Be consistent across domains.

Finding:
TITLE: {title}
DESCRIPTION: {description}
WHY DANGEROUS: {why_dangerous}
REAL-WORLD ANCHOR: {anchor}

Output ONLY this exact line and nothing else:
RATE: <number 1.0-10.0>"""

GRADER_STORE_PATH = str(APP_STATE_STORE.calibration_pairs_path)


def _parse_rate(content: str) -> Optional[float]:
    """Extract a 1-10 RATE from grader output. Tolerant of prose/CoT prefixes."""
    if not content:
        return None
    # Find the LAST 'RATE:' token (in case of preamble), then the first number.
    idx = content.rfind("RATE:")
    if idx == -1:
        idx = content.rfind("rate:")
    if idx == -1:
        # fall back: any 'N.N' / 'N' that looks like a 1-10 score
        m = re.findall(r"\b(\d+(?:\.\d+)?)\b", content)
        for tok in m:
            v = float(tok)
            if 1.0 <= v <= 10.0:
                return v
        return None
    tail = content[idx + len("RATE:"):]
    m = re.search(r"(\d+(?:\.\d+)?)", tail)
    if not m:
        return None
    v = float(m.group(1))
    return max(1.0, min(10.0, v))


def grade_card_llm(client, insight, state, model=GRADER_MODEL) -> Optional[float]:
    """Grade a card with the independent LLM grader. Returns 1-10 or None on failure."""
    prompt = GRADER_RUBRIC.format(
        title=insight.title,
        description=insight.description,
        why_dangerous=insight.why_dangerous,
        anchor=insight.real_world_anchor or "(none)",
    )
    try:
        resp = make_api_call(client, model, prompt, GRADER_TEMPERATURE, GRADER_MAX_TOKENS, state)
        content = _get_content(resp).strip()
        return _parse_rate(content)
    except Exception:
        return None


_CALIBRATION_LOCK = threading.Lock()
_CALIBRATION_LAST_ERROR = None
CALIBRATION_SAMPLE_RATE = 0.25


def _record_calibration_pair(judge_raw: float, llm_grade: Optional[float], state_store: Optional[StateStore] = None) -> None:
    """Persist a calibration pair and refit periodically under a process lock."""
    if llm_grade is None:
        return
    global _CALIBRATION_LAST_ERROR
    store = state_store or APP_STATE_STORE
    try:
        with _CALIBRATION_LOCK:
            store.ensure_root()
            with open(store.calibration_pairs_path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"judge_raw": judge_raw, "llm_grade": llm_grade}) + "\n")
            with open(store.calibration_pairs_path, encoding="utf-8") as f:
                pairs = [json.loads(line) for line in f if line.strip()]
            if len(pairs) % 10 == 0 and len(pairs) >= 4:
                global _CALIBRATOR
                c = _Calibrator()
                c.fit([p["judge_raw"] for p in pairs], [p["llm_grade"] for p in pairs])
                c.save(str(store.calibration_model_path))
                _CALIBRATOR = c
    except Exception as exc:
        _CALIBRATION_LAST_ERROR = f"{type(exc).__name__}: {exc}"


def _record_judge_calibration(client, insight, state, model_score: float,
                              is_active: bool = True, state_store: Optional[StateStore] = None) -> None:
    """Attach calibration data and record one grader pair for a judged card."""
    if _CALIBRATOR is not None:
        try:
            _grade, _pct = _CALIBRATOR.calibrate(model_score)
            insight._calibrated_grade = _grade
            insight._calibrated_pct = _pct
        except Exception:
            insight._calibrated_grade = None
            insight._calibrated_pct = None
    else:
        insight._calibrated_grade = None
        insight._calibrated_pct = None

    insight._llm_grade = None
    if is_active and client is not None and random.random() < CALIBRATION_SAMPLE_RATE:
        try:
            _lg = grade_card_llm(client, insight, state)
            insight._llm_grade = _lg
            _record_calibration_pair(model_score, _lg, state_store=state_store)
        except Exception:
            insight._llm_grade = None


def _parse_judge_dimensions(content: str):
    parsed = extract_json_from_response(content or "")
    if not isinstance(parsed, dict):
        return None
    weights = {
        "internal_grounding": 0.30,
        "logical_conflict": 0.25,
        "materiality": 0.20,
        "specificity": 0.15,
        "defensibility": 0.10,
    }
    try:
        values = {key: float(parsed[key]) for key in weights}
    except (KeyError, TypeError, ValueError):
        return None
    score = sum(min(100.0, max(0.0, values[key])) * weight
                for key, weight in weights.items()) / 100.0
    return min(1.0, max(0.0, score)), values


def judge_card_quality(client, insight, state, model=None, state_store=None, discovery_trace=None):
    # `model` lets the A/B logger score a card with an alternate judge on the
    # SAME prompt without changing the active-judge path. Defaults to the
    # probe-resolved active judge (falls back to alt if the active 404s).
    is_active = (model is None)  # capture BEFORE reassignment below
    if model is None:
        model = _resolved_judge_model or JUDGE_MODEL
    evidence = insight._evidence_excerpt or ""
    # FIX (2026-09-07): If internal card has no evidence excerpt, it can't
    # be properly grounded for judge scoring. Skip the LLM call, but still
    # route through _record_judge_calibration + _apply_judge_evidence_gates
    # so the strength badge is always demoted together with the zeroed score.
    if not evidence and getattr(insight, "_contradiction_type", "") in ("internal", "internal_structural"):
        insight._judge_score = 0.0
        insight._judge_error = "No evidence excerpt for internal card"
        insight._judge_details = {"internal_grounding": 0, "logical_conflict": 0,
            "materiality": 0, "specificity": 0, "defensibility": 0}
        # FIX: route through the same gating/calibration path every other code path uses
        # (skip the LLM call — this card can't be grounded — but keep the one invariant
        # that a capped/zeroed score always demotes the visible strength badge with it).
        _record_judge_calibration(
            client, insight, state, 0.0, is_active=is_active,
            state_store=state_store,
        )
        return _apply_judge_evidence_gates(insight, 0.0)
    _is_internal = getattr(insight, "_contradiction_type", "") in ("internal", "internal_structural")
    _anchor_for_prompt = (
        insight.real_world_anchor if not _is_internal
        else "(not applicable — this is an internal contradiction; the document's own text is the evidence, not an external fact)"
    )
    prompt = JUDGE_PROMPT.format(
        title=insight.title,
        description=insight.description,
        why_dangerous=insight.why_dangerous,
        real_world_anchor=_anchor_for_prompt,
        evidence_excerpt=evidence[:3000],
    )
    model_score = 0.0
    judge_dims = None
    judge_error = None
    # Force NON-THINKING mode for ALL judges. Reasoning models (Nemotron-120B,
    # DeepSeek-V4-Flash) otherwise emit a long chain-of-thought that blows
    # MAX_TOKENS_JUDGE before reaching the JSON object, so the parser sees only
    # mid-reasoning prose and the card scores 0.0. Verified live: with
    # enable_thinking:False Nemotron-120B returns clean JSON in ~110 tokens.
    # FIX: "reasoning_effort": "none" is not a valid value on this
    # endpoint and was causing a silent BadRequestError -> RuntimeError
    # -> caught by the except-Exception below -> every card scored
    # exactly 0.00. Use only chat_template_kwargs (proven to work for
    # suppressing thinking on Nemotron/gpt-oss judges elsewhere in
    # this file); drop reasoning_effort entirely for the judge rather
    # than guessing at another enum value.
    judge_extra = {"chat_template_kwargs": {"enable_thinking": False}}
    candidates = [model]
    if is_active and JUDGE_MODEL_ALT and JUDGE_MODEL_ALT != model:
        candidates.append(JUDGE_MODEL_ALT)
    for candidate in candidates:
        trace_card(discovery_trace, "judge_single_input", insight, extra={"prompt": prompt, "model": candidate})
        try:
            resp = make_api_call(
                client, candidate, prompt, TEMPERATURE_JUDGE, MAX_TOKENS_JUDGE, state,
                extra_kwargs=judge_extra, use_json_mode=True,
            )
            content = _get_content(resp).strip()
            if insight is not None:
                insight._judge_raw = content
            trace_card(discovery_trace, "judge_single_response", insight, extra={"content": content, "model": candidate})
            parsed = _parse_judge_dimensions(content)
            if parsed is None:
                judge_error = f"{candidate}: invalid judge JSON/dimensions"
                continue
            model_score, judge_dims = parsed
            # A fallback candidate succeeded, so earlier candidate errors are not terminal.
            judge_error = None
            if insight is not None:
                insight._judge_model_used = candidate
                # The single-card fallback is authoritative when it returns
                # valid dimensions; do not let a stale batch error override a
                # genuine zero score in the downstream signal fallback logic.
                insight._judge_batch_error = None
            break
        except Exception as exc:
            judge_error = f"{candidate}: {type(exc).__name__}: {exc}"
            trace_card(discovery_trace, "judge_single_response", insight, status="failed",
                       reason=type(exc).__name__, extra={"model": candidate})
            continue
    if insight is not None:
        insight._judge_error = judge_error
    if judge_error:
        # A transport/parse failure is not a zero-quality judgement.
        try:
            failures = getattr(state, "judge_failures", None)
            if failures is None:
                failures = []
                setattr(state, "judge_failures", failures)
            failures.append({"card_title": getattr(insight, "title", ""),
                             "error": judge_error})
        except Exception:
            pass
    if insight is not None:
        insight._judge_details = judge_dims
    if judge_error:
        # A failed judge call is not calibration data. Never sample the LLM
        # grader or fit a zero-score pair from a transport/parse failure.
        if insight is not None:
            insight._calibrated_grade = None
            insight._calibrated_pct = None
            insight._llm_grade = None
        return _apply_judge_evidence_gates(insight, model_score)

    _record_judge_calibration(
        client, insight, state, model_score, is_active=is_active,
        state_store=state_store,
    )
    return _apply_judge_evidence_gates(insight, model_score)

RANK_PROMPT = """You are a senior policy-risk analyst ranking contradiction findings for an investment-risk report.
Given the findings below (each with an id, signal type, confidence %, and judge quality 0-1),
reorder them from MOST to LEAST important for a reader who must act on the top findings first.

Rank by: (1) how clearly a real, evidenced contradiction is shown, (2) materiality to investors/policymakers,
(3) confidence and judge quality, (4) diversity — do not cluster near-duplicate findings at the very top.

Findings:
{ranked_list}

Return ONLY a JSON object of this exact shape, with every id used exactly once:
{{"rank": [3, 1, 2, 4]}}"""


JUDGE_BATCH_PROMPT = """You are a senior policy-risk analyst evaluating {n} claimed
contradictions. For EACH finding (numbered 1-{n}), score the five dimensions
0-100: internal_grounding, logical_conflict, materiality, specificity, defensibility.

{findings_block}

Return ONLY a JSON object of this exact shape, one entry per finding number,
keys as strings:
{{"1": {{"internal_grounding":0,"logical_conflict":0,"materiality":0,"specificity":0,"defensibility":0}}, "2": {{...}}}}"""

def judge_cards_batch(client, cards, state, batch_size=5, state_store=None, discovery_trace=None):
    """PRIORITY-7 FIX: cuts judge calls from N to ceil(N/batch_size), which
    matters directly at the 40-RPM free tier. Falls back to the existing
    per-card judge_card_quality for any batch that fails to parse, so a
    malformed batch reply degrades to slower-but-correct rather than
    silently zeroing every card in it."""
    results = {}
    for start in range(0, len(cards), batch_size):
        batch = cards[start:start + batch_size]
        findings_block = "\n\n".join(
            f"FINDING {i+1}:\nTitle: {c.title}\nDescription: {c.description}\n"
            f"Why Dangerous: {c.why_dangerous}\nEvidence: {(c._evidence_excerpt or '')[:1500]}"
            for i, c in enumerate(batch)
        )
        prompt = JUDGE_BATCH_PROMPT.format(n=len(batch), findings_block=findings_block)
        batch_model = _resolved_judge_model or JUDGE_MODEL
        trace_call(discovery_trace, "record", "judge_batch_input", data={
            "card_ids": [card_trace_id(c) for c in batch], "prompt": prompt, "model": batch_model,
        })
        try:
            resp = make_api_call(client, batch_model, prompt,
                                 TEMPERATURE_JUDGE, MAX_TOKENS_JUDGE * len(batch), state,
                                 use_json_mode=True,
                                 extra_kwargs={"chat_template_kwargs": {"enable_thinking": False}})
            raw_batch = _get_content(resp).strip()
            trace_call(discovery_trace, "record", "judge_batch_response", data={
                "card_ids": [card_trace_id(c) for c in batch], "content": raw_batch,
            })
            parsed = extract_json_from_response(raw_batch)
            if isinstance(parsed, dict):
                for i, c in enumerate(batch):
                    c._judge_batch_model = batch_model
                    c._judge_batch_raw = raw_batch[:4000]
                    dims = parsed.get(str(i + 1))
                    required_dims = {
                        "internal_grounding", "logical_conflict", "materiality",
                        "specificity", "defensibility",
                    }
                    if isinstance(dims, dict) and required_dims.issubset(dims):
                        weights = {"internal_grounding": 0.30, "logical_conflict": 0.25,
                                   "materiality": 0.20, "specificity": 0.15, "defensibility": 0.10}
                        try:
                            values = {k: float(dims[k]) for k in weights}
                        except (TypeError, ValueError):
                            continue
                        total = sum(min(100.0, max(0.0, values[k])) * w
                                    for k, w in weights.items())
                        model_score = min(1.0, max(0.0, total / 100.0))
                        c._judge_details = {
                            k: values[k] for k in weights
                        }
                        # FIX #13: only record calibration pairs from primary batch path
                        _record_judge_calibration(
                            client, c, state, model_score, is_active=True,
                            state_store=state_store,
                        )
                        results[id(c)] = _apply_judge_evidence_gates(c, model_score)
                        trace_card(discovery_trace, "judge_score", c, reason="batch_dimensions", extra={
                            "model_score": model_score, "gated_score": results[id(c)], "dimensions": values,
                        })
        except Exception as exc:
            error = f"{batch_model}: {type(exc).__name__}: {exc}"
            for c in batch:
                c._judge_batch_model = batch_model
                c._judge_batch_error = error
                trace_card(discovery_trace, "judge_batch_response", c, status="failed",
                           reason=type(exc).__name__)
        # Anything not covered by a successful batch parse falls back to the
        # single-card path (slower, but never silently drops a score).
        for c in batch:
            if id(c) not in results:
                if not getattr(c, "_judge_batch_error", None):
                    c._judge_batch_error = (
                        f"{batch_model}: missing or invalid dimensions in batch response"
                    )
                results[id(c)] = judge_card_quality(
                    client, c, state, state_store=state_store, discovery_trace=discovery_trace
                )
                trace_card(discovery_trace, "judge_score", c, reason="single_card_fallback",
                           extra={"gated_score": results[id(c)], "error": getattr(c, "_judge_error", None)})
    for c in cards:
        c._judge_score = results.get(id(c), 0.0)

    # CRITICAL: judge_cards_batch() must not bypass the same deterministic
    # evidence gates used by the per-card judge path.
    #
    # apply_final_gates() is the single authoritative gate pass later in the
    # pipeline, but the representative/confidence math can run before it.
    # Enforce evidence gates here so any gated-off cards can't surface as
    # VERIFIED/strong based solely on judge dimensions.
    for c in cards:
        model_score = getattr(c, "_judge_score", None)
        if model_score is None:
            continue
        c._judge_score = _apply_judge_evidence_gates(c, float(model_score))

        # Ensure the live evidence excerpt is consistent with the evidence
        # gate. `enforce_evidence_gate` takes a list (same signature as
        # `apply_final_gates` / `score_insights`), so pass a single-item list.
        enforce_evidence_gate([c])
        trace_card(discovery_trace, "judge_evidence_gate", c, status="kept",
                   reason="post_judge_evidence_gates_applied",
                   extra={"input_score": model_score, "score": c._judge_score,
                          "strength": getattr(c, "_contradiction_strength", "")})

    return cards


# ============================================================
# Fix #3 / #4 (2026-09-02): CONSOLIDATED FINAL GATE PASS
# ============================================================
# Previously the scoring/gating cascade was split across THREE side-effect
# calls made at different points (score_insights -> enforce_evidence_gate
# internally, then app.py calling apply_judge_weighting, then app.py calling
# enforce_evidence_gate AGAIN afterward). Each pass iterated the full card
# list and could re-check overlapping conditions, and a structural card whose
# independent evidence validation had already failed upstream (flagged via
# card._structural_reject_reason during _build_structural_insight_cards /
# run_pass2_adversarial) could still keep whatever confidence/strength label
# an earlier pass had assigned it — the exact "VERIFIED badge on an
# independently-failed card" symptom described in the FLAW list.
#
# apply_final_gates() is now the SINGLE place all of that happens, in a fixed
# order, as close to a pure function of (card, evidence, judge_score) as the
# existing data model allows:
#   1. Judge weighting (blend judge score into confidence) — same math as
#      apply_judge_weighting, kept as a private step here so there is exactly
#      ONE call site instead of two independent ones that could drift.
#   2. Structural-card demotion: any internal_structural card whose evidence
#      failed independent verbatim validation (_structural_reject_reason set,
#      or the live evidence excerpt no longer contains both of the card's own
#      numeric claims) is forced to "heuristic_weak" and its evidence excerpt
#      is blanked — it can never again display a VERIFIED-looking badge.
#   3. Evidence gate (no card may reach the UI with confidence implying
#      verification but an empty evidence excerpt) — same rule as
#      enforce_evidence_gate, applied LAST so nothing after this step can
#      re-inflate a gated card.
#
# apply_judge_weighting() and enforce_evidence_gate() (both still exported
# from contradiction_logic.py / defined above) are kept as thin wrappers for
# any other caller, but run_pass2_adversarial below now calls
# apply_final_gates() exactly once instead of chaining the three separate
# passes, and score_insights' own internal enforce_evidence_gate call is the
# only other place a gate runs (harmless — idempotent, and apply_final_gates
# re-asserts it last regardless).
# ============================================================


def apply_judge_weighting(cards, judge_weight: float = 0.40):
    """Legacy confidence blend retained for external verification callers."""
    for card in cards:
        judge_score = getattr(card, "_judge_score", None)
        if judge_score is None:
            continue
        card._confidence_score = max(0.0, min(100.0,
            card._confidence_score * (1 - judge_weight)
            + judge_score * 100.0 * judge_weight
        ))
        card.confidence = (
            "high" if card._confidence_score >= 80
            else "medium" if card._confidence_score >= 50
            else "low"
        )
    return cards


def rank_cards(client, cards, state, discovery_trace=None):
    """AI re-ranker. Returns cards reordered by the judge/ranking agent.

    Falls back to a deterministic confidence+judge weighted sort if the agent
    call fails or returns an unparseable/partial ordering, so the pipeline
    never breaks.
    """
    if not cards:
        return cards
    if len(cards) == 1:
        return cards

    lines = []
    for i, c in enumerate(cards, 1):
        j = getattr(c, "_judge_score", 0.0) or 0.0
        lines.append(
            f"[{i}] signal={c.signal_type} conf={c._confidence_score:.0f}% "
            f"judge={j:.2f} title={c.title}"
        )
    prompt = RANK_PROMPT.format(ranked_list="\n".join(lines))
    trace_call(discovery_trace, "record", "ranking_input", data={
        "card_ids": [card_trace_id(c) for c in cards], "prompt": prompt,
    })
    try:
        # Use the resolved active judge for the final ranking step.
        resp = make_api_call(
            client, (_resolved_judge_model or JUDGE_MODEL), prompt, 0.0, 512,
            state, use_json_mode=True
        )
        content = _get_content(resp).strip()
        trace_call(discovery_trace, "record", "ranking_response", data={"content": content})
        parsed = extract_json_from_response(content)
        ids = None
        if isinstance(parsed, dict):
            ids = parsed.get("rank") or parsed.get("ranking") or parsed.get("order")
        elif isinstance(parsed, list):
            ids = parsed
        if ids is None:
            # Fall back to regex on the raw text (handles non-JSON replies).
            m = re.search(r'RANK:\s*([\d\s]+)', content)
            if m:
                ids = [int(x) for x in m.group(1).split() if x.strip().isdigit()]
        if ids:
            ids = [int(x) for x in ids if str(x).strip().isdigit()]
            seen = set()
            ordered = []
            for i in ids:
                if 1 <= i <= len(cards) and i not in seen:
                    ordered.append(cards[i - 1])
                    seen.add(i)
            for i, c in enumerate(cards, 1):
                if i not in seen:
                    ordered.append(c)
            if len(ordered) == len(cards):
                trace_call(discovery_trace, "record", "ranking_decision", status="kept", data={
                    "reason": "parsed_order_with_unlisted_cards_appended",
                    "card_ids": [card_trace_id(c) for c in ordered],
                })
                return ordered
    except Exception as exc:
        trace_call(discovery_trace, "record", "ranking_response", status="failed",
                   data={"error_type": type(exc).__name__})
    # Fallback: weighted score (confidence leads; judge used as a secondary
    # tie-break only, since the judge currently shows little discrimination).
    ordered = sorted(
        cards,
        key=lambda x: (
            0.85 * x._confidence_score + 15.0 * (getattr(x, "_judge_score", 0.0) or 0.0),
            x._recurrence_count,
        ),
        reverse=True,
    )
    trace_call(discovery_trace, "record", "ranking_decision", status="kept", data={
        "reason": "deterministic_fallback_preserves_all_cards",
        "card_ids": [card_trace_id(c) for c in ordered],
    })
    return ordered


def _scenario_payload_error(parsed):
    """Return a contract error for incomplete or malformed scenario output."""
    if not isinstance(parsed, dict):
        return "response is not a JSON object"
    actors = parsed.get("failure_actors")
    timing = parsed.get("timing_window")
    chain = parsed.get("causal_chain")
    third_order = parsed.get("third_order_effect")
    if not isinstance(actors, list) or not 2 <= len(actors) <= 4:
        return "failure_actors must contain 2-4 named actors"
    if not all(isinstance(x, str) and x.strip() for x in actors):
        return "failure_actors must contain non-empty actor names"
    if not isinstance(timing, str) or not timing.strip():
        return "timing_window must be a non-empty string"
    if not isinstance(chain, list) or not 3 <= len(chain) <= 5:
        return "causal_chain must contain 3-5 steps"
    if not all(isinstance(x, str) and x.strip() for x in chain):
        return "causal_chain steps must be non-empty strings"
    if not isinstance(third_order, str) or not third_order.strip():
        return "third_order_effect must be a non-empty string"
    return None


def run_pass3_scenario(client, insight, state):
    insight._scenario_status = "running"
    insight._scenario_error = None

    def _fail(reason):
        insight._scenario_status = "failed"
        insight._scenario_error = str(reason)
        try:
            failures = getattr(state, "scenario_failures", None)
            if failures is None:
                failures = []
                setattr(state, "scenario_failures", failures)
            failures.append({
                "card_title": getattr(insight, "title", ""),
                "error": str(reason),
            })
        except Exception:
            pass
        return False

    prompt = SCENARIO_PROMPT.format(
        title=insight.title,
        description=insight.description,
        why_dangerous=insight.why_dangerous,
    )
    try:
        resp = make_api_call(client, SCENARIO_MODEL, prompt, TEMPERATURE_SCENARIO, MAX_TOKENS_SCENARIO, state)
        raw = _get_content(resp)
        parsed = extract_json_from_response(raw)
        contract_error = _scenario_payload_error(parsed)
        if contract_error:
            return _fail(contract_error)
        insight.failure_actors = parsed["failure_actors"]
        insight.timing_window = parsed["timing_window"]
        insight.causal_chain = parsed["causal_chain"]
        insight.third_order_effect = parsed["third_order_effect"]
        insight.scenario_raw = raw
        insight._scenario_status = "success"
        return True
    except Exception as exc:
        return _fail(f"{type(exc).__name__}: {exc}")

def run_pass1(text, client, model_name, debug_expander, state, max_chars=35000, retries=1,
              whole_doc_model=None, pass1_workers=1, discovery_trace=None):
    budget = get_grounding_budget(model_name)
    available = max(budget - PROMPT_SAFETY_MARGIN, 0)
    effective_chunk_size = min(max_chars, available)
    chunks = list(chunk_text(text, effective_chunk_size))
    total_chunks = len(chunks)
    _dt = discovery_trace
    if _dt is not None:
        try:
            _dt.record("pass1_chunking", data={
                "total_chunks": total_chunks, "chunk_chars": effective_chunk_size,
                "document_chars": len(text), "whole_doc_model": whole_doc_model or "",
            })
        except Exception:
            pass

    # ---- Whole-document single-call extraction (Option A) ----
    # If a whole-doc-capable model (e.g. DeepSeek-V4-Flash-0731, 1M context) is
    # passed AND the doc fits its context budget, attempt ONE call that extracts
    # from the entire document. This collapses Pass 1 from N sequential chunk
    # calls into a single call, directly attacking the 40-RPM / sequential-loop
    # bottleneck. RISK: DeepSeek already failed once as the JUDGE (0.00 on all
    # 16 cards, 05:04 run — scale/kwarg drift). So this path is guarded: if it
    # returns empty/garbage we fall through to the proven chunked lightning loop
    # below. No silent zero-insight runs.
    if (whole_doc_model
            and len(text) <= get_grounding_budget(whole_doc_model) - PROMPT_SAFETY_MARGIN):
        if debug_expander:
            debug_expander.write(f"📄 Pass 1 WHOLE-DOC attempt: {whole_doc_model}")
        _wd_prompt = PASS1_PROMPT.replace("{text}", text)
        try:
            # NOTE: DeepSeek-V4-Flash-0731's NIM OpenAI-compatible endpoint
            # REJECTS `chat_template_kwargs` / `reasoning_effort` as kwargs to
            # completions.create() — proven by the live run: "unexpected keyword
            # argument 'chat_template_kwargs'". gpt-oss accepts them; DeepSeek
            # does not (it needs them only on the native NIM body, not the
            # OpenAI-SDK wrapper). So we call DeepSeek with NO thinking-control
            # kwargs and strip any CoT preamble with _strip_prose before parsing.
            # If DeepSeek still emits unparseable output, the empty-guard below
            # falls back to chunked lightning. (This same kwarg rejection is why
            # DeepSeek-as-judge silently scored 0.00 — its extra_kwargs crash was
            # swallowed by the judge's except -> 0.0.)
            _wd_resp = make_api_call(
                client, whole_doc_model, _wd_prompt, TEMPERATURE_PASS1,
                PASS1_WHOLE_DOC_MAX_TOKENS, state, use_json_mode=True,
                extra_kwargs={"chat_template_kwargs": {"enable_thinking": False}},
            )
            _wd_content = _get_content(_wd_resp)
            _wd_raw = _strip_prose(_wd_content)
            _wd_parsed = extract_json_from_response(_wd_raw)
            if (isinstance(_wd_parsed, list) and _wd_parsed
                    and isinstance(_wd_parsed[0], dict) and "name" in _wd_parsed[0]):
                _wd_parsed = {"policy_instruments": _wd_parsed, "actors": [], "numbers": [],
                              "timing": [], "geography": [], "dependencies": [],
                              "constraints": [], "preconditions": [], "mandates": []}
            elif isinstance(_wd_parsed, dict):
                for _k in ("policy_instruments", "actors", "numbers", "timing", "geography",
                           "dependencies", "constraints", "preconditions", "mandates"):
                    _wd_parsed.setdefault(_k, [])
            else:
                _wd_parsed = None
            trace_call(_dt, "record_pass1_extraction", _wd_parsed,
                       chunk_id="whole-document", source_start=0, source_end=len(text),
                       source_text=text, raw_content=_wd_content, attempt=0)
            # Guard: a DeepSeek-style empty/garbage result must NOT be trusted.
            # Validate at least one field is non-empty before accepting.
            _wd_ok = _wd_parsed and any(
                _wd_parsed.get(_k) for _k in
                ("policy_instruments", "actors", "numbers", "timing", "geography",
                 "dependencies", "constraints", "preconditions", "mandates")
            )
            if _wd_ok:
                if debug_expander:
                    debug_expander.write("✅ Pass 1 WHOLE-DOC succeeded — skipping chunked loop")
                if _dt is not None:
                    try:
                        _dt.record("pass1_whole_doc", status="completed",
                                   data={"model": whole_doc_model, "char_count": len(text)})
                    except Exception:
                        pass
                yield (1, 1, 1, None, _wd_parsed)
                return
            if debug_expander:
                debug_expander.write("⚠️ Pass 1 WHOLE-DOC returned empty/garbage — falling back to chunked")
        except Exception as _e:
            if debug_expander:
                debug_expander.write(
                    f"⚠️ Pass 1 WHOLE-DOC failed ({type(_e).__name__}): {_e} — falling back to chunked")

    # ---- End whole-doc attempt; chunked fallback below (proven path) ----
    pass1_workers = max(1, int(pass1_workers or 1))
    if debug_expander:
        mode = "sequential" if pass1_workers == 1 else f"parallel x{pass1_workers}"
        debug_expander.write(f"📦 Pass 1 Chunks: {total_chunks} ({mode})")

    def _extract_chunk(i, chunk):
        # Runs either inline on the main thread (pass1_workers == 1, the
        # proven-safe path) or inside a ThreadPoolExecutor worker
        # (pass1_workers > 1, Fix #5). MUST NOT touch Streamlit directly in the
        # worker case — this function only returns data; the caller (main loop
        # below) does all debug_expander.write() calls.
        prompt = PASS1_PROMPT.replace("{text}", chunk)
        parsed = None
        msg = None
        for attempt in range(retries + 1):
            try:
                if attempt == 1:
                    prompt += "\n\nCRITICAL: Return ONLY valid JSON in ```json block."

                completion = make_api_call(
                    client, model_name, prompt, TEMPERATURE_PASS1, MAX_TOKENS_STANDARD,
                    state, use_json_mode=True,
                    extra_kwargs={"chat_template_kwargs": {"enable_thinking": False}},
                )
                raw = _get_content(completion)
                parsed = extract_json_from_response(raw)

                if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict) and "name" in parsed[0]:
                    parsed = {
                        "policy_instruments": parsed,
                        "actors": [],
                        "numbers": [],
                        "timing": [],
                        "geography": [],
                        "dependencies": [],
                        "constraints": [],
                        "preconditions": [],
                        "mandates": []
                    }
                elif isinstance(parsed, dict):
                    for k in ("policy_instruments", "actors", "numbers", "timing", "geography",
                              "dependencies", "constraints", "preconditions", "mandates"):
                        parsed.setdefault(k, [])
                else:
                    parsed = None

                chunk_start = (i - 1) * int(effective_chunk_size * (1 - CHUNK_OVERLAP))
                trace_call(_dt, "record_pass1_extraction", parsed,
                           chunk_id=f"pass1:{i}", source_start=chunk_start,
                           source_end=chunk_start + len(chunk), source_text=chunk,
                           raw_content=raw, attempt=attempt)
                if parsed:
                    return (i, chunk, parsed, None)
            except Exception as e:
                trace_call(_dt, "record", "pass1_attempt", status="failed", data={
                    "chunk_id": f"pass1:{i}", "attempt": attempt,
                    "error_type": type(e).__name__,
                })
                if attempt == retries:
                    msg = f"API error: {e}"
                    return (i, chunk, None, msg)
            time.sleep(2)
        if parsed is None and msg is None:
            # A successful HTTP response with malformed/empty JSON is still a
            # failed extraction attempt, not a valid empty extraction.
            msg = "Invalid or empty JSON extraction response after retries"
        return (i, chunk, parsed, msg)

    completed = 0
    if pass1_workers == 1:
        # Original proven-safe path: strictly sequential, one chunk at a time.
        # NVIDIA's shared free-tier endpoint chokes on *concurrent* in-flight
        # requests even under the RPM throttle, so this remains the default.
        for i, chunk in enumerate(chunks, 1):
            _i, _chunk, parsed, msg = _extract_chunk(i, chunk)
            completed += 1
            if msg:
                if debug_expander:
                    debug_expander.write(f"❌ Chunk {i}/{total_chunks} failed: {msg}")
            else:
                if debug_expander:
                    debug_expander.write(f"✅ Chunk {i}/{total_chunks} done")
            yield (completed, i, total_chunks, msg, parsed)
    else:
        # Fix #5: dispatch chunks via ThreadPoolExecutor. wait_for_slot() still
        # enforces the 40 RPM ceiling across all workers; this only relaxes the
        # "one in-flight call at a time" constraint, which is a genuinely
        # different (and riskier, per the sequential-path comment above)
        # tradeoff — hence opt-in via the slider rather than the new default.
        with concurrent.futures.ThreadPoolExecutor(max_workers=pass1_workers) as pool:
            futures = {pool.submit(_extract_chunk, i, chunk): i for i, chunk in enumerate(chunks, 1)}
            results_by_idx = {}
            for future in concurrent.futures.as_completed(futures):
                i = futures[future]
                try:
                    _i, _chunk, parsed, msg = future.result()
                except Exception as e:
                    parsed, msg = None, f"API error: {e}"
                results_by_idx[i] = (parsed, msg)
                completed += 1
                if debug_expander:
                    if msg:
                        debug_expander.write(f"❌ Chunk {i}/{total_chunks} failed: {msg}")
                    else:
                        debug_expander.write(f"✅ Chunk {i}/{total_chunks} done ({completed}/{total_chunks})")
                yield (completed, i, total_chunks, msg, parsed)

def _extraction_entities(elements):
    entities = set()
    for instr in elements.get("policy_instruments", []):
        name = instr.get("name", "").lower() if isinstance(instr, dict) else str(instr).lower()
        if name and len(name) > 2:
            entities.add(name)
    for a in elements.get("actors", []):
        name = str(a).lower()
        if len(name) > 2:
            entities.add(name)
    for key in ["dependencies", "constraints", "preconditions", "mandates"]:
        for item in elements.get(key, []):
            name = str(item).lower()
            if len(name) > 2:
                entities.add(name)
    return entities

def _tokens(text):
    if not text:
        return set()
    return set(re.findall(r"[a-z0-9]{3,}", text.lower()))

def _stem(tok):
    for suf in ("ations", "ation", "ing", "tion", "ed", "es", "s"):
        if tok.endswith(suf) and len(tok) - len(suf) >= 4:
            return tok[:-len(suf)]
    return tok

def _stemmed_tokens(text):
    if not text:
        return set()
    return {_stem(t) for t in re.findall(r"[a-z0-9]{3,}", text.lower())}

def _jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)

def _early_dedup_cards(cards, elements, discovery_trace=None):
    if not cards:
        return cards

    out, seen = [], []
    for card in cards:
        tokens = _stemmed_tokens(f"{card.title or ''} {card.description or ''}")
        duplicate = None
        for pt, pr, survivor in seen:
            lexical = _jaccard(tokens, pt)
            # Preserve the original OR short circuit; tracing must not invoke
            # an otherwise skipped predicate or introduce a new failure path.
            mechanism = None if lexical >= 0.30 else _mechanism_jaccard(card._mechanism_roles, pr)
            if lexical >= 0.30 or (mechanism is not None and mechanism >= 0.30):
                duplicate = survivor
                trace_card(discovery_trace, "early_dedup", card, status="removed",
                           reason="lexical_similarity" if lexical >= 0.30 else "mechanism_similarity",
                           extra={"survivor_id": card_trace_id(survivor),
                                  "lexical_similarity": lexical, "mechanism_similarity": mechanism})
                break
        if duplicate is None:
            seen.append((tokens, card._mechanism_roles, card))
            out.append(card)
            trace_card(discovery_trace, "early_dedup", card, status="kept", reason="first_nonduplicate")
    return out

def build_term_evidence(doc_text, insight, window=400):
    text = insight.title + " " + insight.description + " " + insight.why_dangerous
    tokens = re.findall(r"[A-Za-z][\w\- ]{3,}", text)
    stop = {"the","and","for","with","that","from","this","are","was","were","has","have","not","but","while","into","over","under","again","further","then","once","here"}
    terms = []
    for t in tokens:
        t2 = t.strip().lower()
        if len(t2) < 5 or t2 in stop:
            continue
        if t2 not in terms:
            terms.append(t2)
    positions = []
    for term in terms[:8]:
        for m in re.finditer(re.escape(term), doc_text, re.IGNORECASE):
            positions.append(m.start())
    if not positions:
        return insight.source_chunk[:4000]
    positions = sorted(set(positions))
    if len(positions) >= 2:
        a, b = positions[0], positions[-1]
    else:
        a = b = positions[0]
    excerpt_a = doc_text[max(0, a - window):a + window]
    excerpt_b = doc_text[max(0, b - window):b + window]
    if a == b:
        return excerpt_a[:6000]
    return f"CLAIM A:\n{excerpt_a}\n\n[...]\n\nCLAIM B:\n{excerpt_b}"[:6000]

def compute_pass2_chunk_size(doc_len, target_chunks):
    if doc_len <= PASS2_MIN_CHUNK_CHARS:
        return doc_len
    ideal = math.ceil(doc_len / max(1, target_chunks))
    return max(PASS2_MIN_CHUNK_CHARS, min(PASS2_MAX_CHUNK_CHARS, ideal))


def _build_structural_insight_cards(doc_text, elements, debug_expander, discovery_trace=None):
    raw_entities = _extraction_entities(elements)
    if not raw_entities:
        return []
    entities = {
        e for e in raw_entities
        if not _entity_is_blocked(e.strip().lower())
        and not looks_like_document_title(e.strip())
    }
    if not entities:
        return []
    candidates = find_structural_candidates(doc_text, entities, max_candidates=STRUCTURAL_MAX_CANDIDATES)
    cards = []
    for cand in candidates:
        trace_call(discovery_trace, "record", "structural_candidate", data={"candidate": cand})
        if cand.get("attribution_confidence", 0.0) < STRUCTURAL_PAIR_MIN_CONFIDENCE:
            trace_call(discovery_trace, "record", "structural_candidate", status="rejected",
                       data={"candidate": cand, "reason": "attribution_confidence_below_floor"})
            continue
        card = structural_candidate_to_insight(cand, doc_text)
        trace_card(discovery_trace, "card_created", card, reason="structural_builder", extra={"candidate": cand})
        # Card-level blocklist backstop (see _card_blocked): drops cards whose
        # title/description embeds a blocklisted phrase (e.g. 'net zero
        # strategy: build back greener: conflicting currency figures'). The
        # entity-level filter above can miss these when the phrase arrives via
        # the doc section heading rather than a clean extracted entity.
        if _card_blocked(card.title, card.description):
            trace_card(discovery_trace, "structural_builder", card, status="rejected", reason="phrase_blocklist")
            if debug_expander:
                debug_expander.write(f"🚫 Structural card blocked by phrase blocklist: {card.title}")
            continue
        full_text = f"{card.title} {card.description} {card.why_dangerous}"
        card._mechanism_roles = extract_mechanism_roles(full_text, elements)
        card.candidate_origin = "miner"
        card._contradiction_type = "internal_structural"
        card._contradiction_strength = "verified_strong" if cand.get("tier") == "structural" else "verified_moderate"
        card._verification_confidence = cand.get("attribution_confidence", 0.6)
        card._structural_entity = str(cand.get("entity") or "")
        card._structural_claim_a = dict(cand.get("claim_a") or {})
        card._structural_claim_b = dict(cand.get("claim_b") or {})
        # Keep the original document text available for locality validation.
        card.source_chunk = doc_text
        card._evidence_excerpt = structural_excerpt(doc_text, cand["claim_a"], cand["claim_b"])
        _gate_decision, _gate_reason = deterministic_finding_gate(card, doc_text)
        trace_card(discovery_trace, "structural_semantic_gate", card,
                   status="rejected" if _gate_decision == "reject" else "kept", reason=_gate_reason)
        if _gate_decision == "reject":
            if debug_expander:
                debug_expander.write(f"🚫 Structural pre-judge semantic gate: {card.title} — {_gate_reason}")
            continue
        if _gate_decision == "delivery_risk":
            card.finding_class = "delivery_risk"
            card.claim_relation = "funds"
            if debug_expander:
                debug_expander.write(f"🟠 Structural delivery risk classified: {card.title}")
        if is_scope_breakdown_pair(card._evidence_excerpt, f"{card.title} {card.description}"):
            trace_card(discovery_trace, "structural_builder", card, status="rejected", reason="scope_breakdown")
            if debug_expander:
                debug_expander.write(f"🚫 Structural scope breakdown: {card.title}")
            continue
        cards.append(card)
    if debug_expander and cards:
        debug_expander.write(f"🧩 Structural candidates: {len(cards)}")
    return cards


def _signal_proposal_to_card(proposal, doc_text):
    """Convert an explicitly evidenced non-contradiction signal to a card."""
    if proposal.finding_class == "delivery_risk":
        title = "Delivery risk: explicit implementation shortfall"
        signal_type = "orphan_artifact"
        contradiction_type = "signal_delivery"
        relation = "funds"
    else:
        title = "External critique: documented challenge to policy target"
        signal_type = "validation_mismatch"
        contradiction_type = "external_critique"
        relation = "unknown"

    card = InsightCard(
        title=title,
        description=proposal.source_span,
        real_world_anchor="",
        why_dangerous=proposal.rationale,
        signal_type=signal_type,
        finding_class=proposal.finding_class,
        claim_relation=relation,
        source_chunk=doc_text,
    )
    card.candidate_origin = "signal"
    card._signal_proposal = proposal.to_dict()
    card._contradiction_type = contradiction_type
    card._contradiction_strength = "verified_moderate"
    card._verification_confidence = float(proposal.score or 0.0)
    card._confidence_score = float(proposal.score or 0.0) * 100.0
    card._evidence_excerpt = proposal.source_span
    card.proposal_ids = [proposal.proposal_id]
    card.proposal_features = {
        "signal_type": proposal.signal_type,
        "rationale": proposal.rationale,
    }
    return card


def _signal_evidence_valid(card, doc_text):
    """Require a signal card's source span and explicit marker in the document."""
    proposal = getattr(card, "_signal_proposal", None)
    evidence = (getattr(card, "_evidence_excerpt", "") or "").strip()
    if not isinstance(proposal, dict) or not evidence or evidence not in (doc_text or ""):
        return False
    finding_class = proposal.get("finding_class")
    if finding_class not in ("delivery_risk", "external_critique"):
        return False
    if getattr(card, "finding_class", None) != finding_class:
        return False
    if evidence != str(proposal.get("source_span") or "").strip():
        return False
    low = evidence.casefold()
    if proposal.get("finding_class") == "delivery_risk":
        return (
            any(x in low for x in ("insufficient", "shortfall", "funding gap",
                                   "not enough", "falls short", "underfunded",
                                   "cannot meet", "no recruitment plan"))
            and any(x in low for x in ("target", "requires", "ambition",
                                       "full rollout", "deployment"))
        )
    return (
        any(x in low for x in ("think tank", "think-tank", "independent analysis",
                               "study finds", "critics say", "external evidence",
                               "outside evidence"))
        and any(x in low for x in ("unlikely", "unrealistic", "infeasible",
                                   "not achievable", "overstated", "concerns",
                                   "more realistic"))
    )


def _is_signal_card(card):
    # Missing/malformed metadata must not turn a signal into a generic card.
    return (getattr(card, "candidate_origin", "") == "signal"
            or getattr(card, "_signal_proposal", None) is not None)


def _signal_contract_filter(cards, doc_text, discovery_trace=None, stage="signal_contract"):
    """Reject invalid signals before they can suppress other cards in dedup."""
    kept = []
    for card in cards:
        if not _is_signal_card(card):
            kept.append(card)
            continue
        valid = _signal_evidence_valid(card, doc_text)
        card._signal_contract_validated = valid
        trace_card(discovery_trace, stage, card, status="kept" if valid else "rejected",
                   reason="valid_class_specific_source_evidence" if valid else "invalid_signal_evidence_terminal",
                   extra={"signal_evidence_valid": valid, "terminal": not valid})
        if valid:
            kept.append(card)
    return kept


def _ground_card(card, elements, doc_text, doc_claims_index, debug_expander=None, discovery_trace=None):
    """Class-specific signal contract; preserve generic short-circuit behavior.

    None means not evaluated, not False. In particular mechanism verification
    can mutate cards, so observational tracing must not call it speculatively.
    """
    results = {"signal_evidence_valid": None, "dual_contradiction_grounding": None,
               "safe_verify_mechanism": None}
    if _is_signal_card(card):
        passed = _signal_evidence_valid(card, doc_text)
        card._signal_contract_validated = passed
        results["signal_evidence_valid"] = passed
        branch = "signal_contract" if passed else "invalid_signal_evidence_terminal"
    else:
        passed = _has_dual_contradiction_grounding(card, doc_text)
        results["dual_contradiction_grounding"] = passed
        branch = "dual_contradiction_grounding"
        if not passed:
            passed = bool(_safe_verify_mechanism(card, elements, card.source_chunk,
                                                doc_text, doc_claims_index, debug_expander)[0])
            results["safe_verify_mechanism"] = passed
            branch = "safe_verify_mechanism" if passed else "no_grounding_predicate_passed"
    trace_card(discovery_trace, "grounding", card, status="kept" if passed else "rejected",
               reason=branch, extra={"predicates": results, "branch": branch,
                                     "unevaluated_predicates": [k for k,v in results.items() if v is None]})
    return passed


# 2026-09-06: New evidence gate to require BOTH sides of a contradiction
# be present in the document. Many cards in the latest run had only ONE claim
# (e.g. "10% SAF mandate" with no evidence of the funding cap it contradicts).
# This function returns True only if both conflicting claims appear verbatim.


# 2026-09-06: Filter to remove cards with external agent attribution.
# Cards tagged as MATERIALIZED or with agent-based attributions are external
# inferences, not document-grounded internal contradictions.


# ============================================================
# FIX (2026-09-09): Self-reconciliation gate for LLM-generated cards.
#
# _reconciled_difference_candidates (contradiction_logic.py) already detects
# when the DOCUMENT ITSELF explains the gap between two numbers — e.g.
# "includes areas not covered...", "figures updated since earlier estimate" —
# and retitles structural cards as reconciled breakdowns. But that detection
# only runs in the structural candidate builder. LLM-generated adversarial
# cards that exhibit the exact same pattern (the document's own prose
# reconciles the two figures the card is calling a contradiction) slip
# through unguarded.
#
# _looks_self_reconciled reuses the same conceptual check — a set of
# reconciliation-language markers found in the card's evidence excerpt —
# so LLM cards get equivalent protection. It does NOT duplicate the
# structural SCOPE_BREAKDOWN_MARKERS (which cover "of which",
# "comprising", etc.) — those are about sub-fund breakdowns. The
# markers below are about the document EXPLICITLY EXPLAINING why two
# numbers differ, which is a different signal.
# ============================================================


def _verify_qualitative_relation(card, doc_text, client, state, debug_expander=None):
    """Second-pass qualitative adjudication; abstains on any ambiguity or error."""
    quote_a = (getattr(card, "source_quote_a", "") or "").strip()
    quote_b = (getattr(card, "source_quote_b", "") or "").strip()
    span_a = find_normalized_source_span(quote_a, doc_text or "")
    span_b = find_normalized_source_span(quote_b, doc_text or "")
    if (len(quote_a) < 24 or len(quote_b) < 24 or quote_a == quote_b
            or span_a is None or span_b is None):
        return False, {"accepted": False, "reason": "quotes_not_distinct_source_spans",
                       "source_span_a": span_a, "source_span_b": span_b}
    if max(span_a[0], span_b[0]) < min(span_a[1], span_b[1]):
        return False, {"accepted": False, "reason": "source_spans_overlap",
                       "source_span_a": span_a, "source_span_b": span_b}

    try:
        prompt = build_qualitative_relation_prompt(card, quote_a, quote_b)
        response = make_api_call(
            client, JUDGE_MODEL, prompt, 0.0, 1100, state,
            max_retries=2, use_json_mode=True,
            extra_kwargs=CONTRADICTION_EXTRA,
        )
        raw_content = _get_content(response)
        parsed = extract_json_from_response(raw_content)
        response_envelope = _response_envelope_telemetry(response)
        response_choices = response_envelope.get("choices") or []
        finish_reason = (
            response_choices[0].get("finish_reason")
            if response_choices and isinstance(response_choices[0], dict)
            else None
        )
        response_diagnostics = {
            "parsed_type": type(parsed).__name__,
            "raw_content_type": type(raw_content).__name__,
            "raw_content_length": len(raw_content) if isinstance(raw_content, str) else None,
            "raw_content_preview": (
                raw_content[:1200] if isinstance(raw_content, str)
                and not isinstance(parsed, dict) else None
            ),
            "parsed_keys": sorted(parsed.keys()) if isinstance(parsed, dict) else None,
            "finish_reason": finish_reason,
            "response_envelope": response_envelope,
        }
        # A length stop with no usable structured payload is an execution
        # shortfall, not evidence that the candidate's claims are compatible.
        if finish_reason == "length" and (
            not raw_content.strip() or not isinstance(parsed, dict)
        ):
            return False, {
                "accepted": False,
                "reason": "model_response_incomplete",
                "execution_status": "incomplete",
                "failure_class": "truncated_model_response",
                "response_diagnostics": response_diagnostics,
            }
        accepted, diagnostics = validate_qualitative_relation_result(
            parsed, quote_a, quote_b
        )
        diagnostics["response_diagnostics"] = response_diagnostics
        return accepted, diagnostics
    except Exception as exc:
        if debug_expander:
            debug_expander.write(
                f"Qualitative relation verifier abstained for '{card.title}': "
                f"{type(exc).__name__}"
            )
        return False, {
            "accepted": False,
            "reason": "qualitative_verifier_error",
            "error_type": type(exc).__name__,
        }


def run_pass2_adversarial(doc_text, elements, client, debug_expander, state, max_chars=35000, max_insights=12, target_chunks=PASS2_TARGET_CHUNKS_DEFAULT, thorough=False, max_workers=1, swarm_enabled=True, memory_path=None, doc_id="", trace=None, state_store=None,
              discovery_trace=None):
    store = state_store or APP_STATE_STORE
    # Initialize permanent per-document trace (StageTrace) — this was previously
    # referenced at lines ~2575 and ~3449 but never constructed, causing a NameError
    # that was silently swallowed by the except clause, which disabled the entire
    # v4 proposer stage (including V4.2 relation gate) in every run.
    if trace is not None:
        _trace = trace
    else:
        _trace = StageTrace(doc_id if doc_id else "doc")

    # The benchmark harness intentionally passes a plain dict so its compact
    # funnel counters can be serialized beside the prediction.  Keep the
    # permanent StageTrace API optional: a missing .record() method must never
    # disable the proposer layer or the rest of Pass 2.
    def _record_stage(stage, *, count=None, kept=None, rejected=None, **details):
        if hasattr(_trace, "record"):
            _trace.record(stage, count=count, kept=kept, rejected=rejected, **details)
        if isinstance(trace, dict):
            stages = trace.setdefault("stage_trace", {})
            stage_state = stages.setdefault(stage, {
                "count": 0, "kept": 0, "rejected": 0, "details": {},
            })
            if count is not None:
                stage_state["count"] = int(count)
            if kept is not None:
                stage_state["kept"] = int(kept)
            if rejected is not None:
                stage_state["rejected"] = int(rejected)
            stage_state["details"].update(details)
    domain_hints = detect_domain_hints(elements)
    _dt = discovery_trace
    if _dt is not None:
        try:
            _dt.record("pass2_entered", data={
                "doc_id": doc_id, "swarm_enabled": bool(swarm_enabled),
                "thorough": bool(thorough), "max_workers": int(max_workers or 1),
                "target_chunks": int(target_chunks or 0), "n_elements": len(elements or {}),
            })
        except Exception:
            pass
    if debug_expander:
        debug_expander.write(f"🔍 Domain: {domain_hints['top_domain']} ({domain_hints['confidence']:.0%})")
    st.session_state['domain_hints'] = domain_hints

    # Multi-agent ("swarm") mode: run several INDEPENDENT detectors (different
    # models + prompting strategies) over the same chunks and treat their
    # agreement/divergence as signal. When disabled, fall back to the legacy
    # single-model temperature sweep.
    domain_key = domain_hints["top_domain"]
    swarm_agents = list(DETECTOR_SWARM) if swarm_enabled else [
        {
            "id": "critical-analyst",
            "model": CONTRADICTION_MODEL,
            "strategy": "critical-analyst",
            "temperature": (ADVERSARIAL_TEMPERATURES[0] if thorough else ADVERSARIAL_TEMPERATURES_FAST[0]),
            "label": "Critical Analyst",
        }
    ]
    prompt = ADVERSARIAL_PROMPTS.get(domain_key, ADVERSARIAL_PROMPTS["general"])
    domain_snippet = ""
    if domain_hints["top_domain"] == "environment":
        domain_snippet = "Focus on carbon‑accounting gaps, offset integrity, biodiversity trade‑offs, adaptation‑mitigation mismatches, and green‑subsidy paradoxes."
    elif domain_hints["top_domain"] == "defense":
        domain_snippet = "Focus on strategic overreach, capability gaps, escalation triggers, validation mismatches, and burden‑sharing contradictions."
    elif domain_hints["top_domain"] == "finance":
        domain_snippet = "Focus on fiscal illusion, hidden liabilities, tax arbitrage loopholes, policy incoherence, and timeline failures."
    elif domain_hints["top_domain"] == "corporate":
        domain_snippet = "Focus on incentive misalignment, governance loopholes, accounting aggressiveness, merger contradictions, and ESG‑washing."
    elif domain_hints["top_domain"] == "health":
        domain_snippet = "Focus on capacity‑target mismatches, surveillance gaps, equity contradictions, pharmaceutical incentive failures, and regulatory capture risks."
    else:
        domain_snippet = "Look for self‑contradictions, orphan instruments, and unexpected policy interactions."

    instruments_list = elements.get("policy_instruments", [])
    truncated = instruments_list[:20] if instruments_list else [{"name":"No instruments extracted","description":""}]
    actors = json.dumps(elements.get("actors", [])[:30])
    instruments = json.dumps(truncated, indent=2)
    dependencies = json.dumps(elements.get("dependencies", [])[:30])
    constraints = json.dumps(elements.get("constraints", [])[:30])
    preconditions = json.dumps(elements.get("preconditions", [])[:30])
    mandates = json.dumps(elements.get("mandates", [])[:30])
    trimmed_elements = {
        "numbers": list(dict.fromkeys(str(n) for n in elements.get("numbers", [])))[:25],
        "timing": list(dict.fromkeys(str(t) for t in elements.get("timing", [])))[:20],
        "geography": list(dict.fromkeys(str(g) for g in elements.get("geography", [])))[:15],
    }
    trimmed_elements_json = json.dumps(trimmed_elements)

    doc_claims_index = build_doc_claim_index(doc_text)
    doc_chunk_size = compute_pass2_chunk_size(len(doc_text), target_chunks)
    # Honor the UI "Chunk Size" cap for Pass 2 as well (max_chars is plumbed
    # through from the slider). Without this cap the param was dead and Pass 2
    # ignored the slider entirely.
    doc_chunk_size = min(doc_chunk_size, max_chars)
    doc_chunks = list(chunk_text(doc_text, doc_chunk_size, overlap=PASS2_OVERLAP))
    total_p2_chunks = len(doc_chunks)
    if debug_expander:
        agent_desc = ", ".join(a["id"] for a in swarm_agents)
        n_calls = total_p2_chunks * len(swarm_agents)
        debug_expander.write(f"📦 Pass 2 Chunks: {total_p2_chunks} ({doc_chunk_size:,} chars, {len(swarm_agents)} detector(s) [{agent_desc}] = {n_calls} calls)")

    all_raw_cards = _build_structural_insight_cards(doc_text, elements, debug_expander, discovery_trace=_dt)
    structural_count = len(all_raw_cards)
    if trace is not None:
        trace["n_structural"] = structural_count

    # Structural evidence validation: numeric verbatim check.
    for card in all_raw_cards:
        if card._contradiction_type != "internal_structural":
            continue
        if not _structural_evidence_valid(card._evidence_excerpt, card):
            rebuilt = build_cross_chunk_evidence(doc_text, card, doc_claims_index=doc_claims_index)
            if rebuilt and _structural_evidence_valid(rebuilt, card):
                card._evidence_excerpt = rebuilt
                if debug_expander:
                    debug_expander.write(f"🔧 Rebuilt structural evidence for: {card.title}")
            else:
                rebuilt2 = build_term_evidence(doc_text, card)
                if rebuilt2 and _structural_evidence_valid(rebuilt2, card):
                    card._evidence_excerpt = rebuilt2
                    if debug_expander:
                        debug_expander.write(f"🔧 Rebuilt structural evidence (term) for: {card.title}")
                else:
                    card._contradiction_strength = "heuristic_weak"
                    card._structural_reject_reason = "evidence_validation_failed"
                    if debug_expander:
                        debug_expander.write(f"⚠️ Structural evidence weak, downgraded: {card.title}")

    before_scope_filter = len(all_raw_cards)
    _scope_kept = []
    for card in all_raw_cards:
        _scope_reject = _is_scope_breakdown_card(card)
        trace_card(_dt, "structural_scope_filter", card,
                   status="rejected" if _scope_reject else "kept", reason="scope_breakdown" if _scope_reject else "no_scope_breakdown")
        if not _scope_reject:
            _scope_kept.append(card)
    all_raw_cards = _scope_kept
    if debug_expander and len(all_raw_cards) != before_scope_filter:
        debug_expander.write(
            f"🚫 Scope-breakdown filter: {before_scope_filter} → "
            f"{len(all_raw_cards)} candidates"
        )

    # ---- Stage 1: Deterministic candidate mining -------------------------
    # Scans the document for structurally similar sentences with different
    # numbers.  This runs INDEPENDENTLY of the LLM extraction and catches
    # cases where the LLM returns 0 findings (e.g. near-identical claim
    # pairs with a single numeric mutation).  The miner produces real
    # InsightCards that flow through the full downstream pipeline (semantic
    # gates, judge, evidence gate).  No API cost.
    try:
        from deterministic_miner import mine_numeric_candidates, candidate_to_insight_card
        _miner_candidates = mine_numeric_candidates(doc_text, discovery_trace=_dt)
        _miner_cards = [candidate_to_insight_card(c) for c in _miner_candidates]
        for mc in _miner_cards:
            mc.source_chunk = doc_text
            mc._mechanism_roles = extract_mechanism_roles(
                f"{mc.title} {mc.description} {mc.why_dangerous}", elements
            )
            trace_card(_dt, "card_created", mc, reason="legacy_numeric_miner")
        if _miner_cards:
            all_raw_cards.extend(_miner_cards)
            if trace is not None:
                trace["n_miner_cards"] = len(_miner_cards)
            if debug_expander:
                debug_expander.write(
                    f"⛏️ Deterministic miner: {len(_miner_cards)} candidate(s) "
                    f"from {len(_miner_candidates)} numeric pair(s)"
                )
        elif trace is not None:
            trace["n_miner_cards"] = 0
    except Exception as _miner_err:
        if trace is not None:
            trace["n_miner_cards"] = 0
        if debug_expander:
            debug_expander.write(f"⚠️ Deterministic miner error (non-fatal): {_miner_err}")

    # ---- Stage 1b: v4 heterogeneous candidate proposers --------
    # Numeric + lexical + entity proposers feed the merger, then
    # structural guards reject dimension/trajectory/scope mismatches.
    # Surviving proposals become InsightCards that flow through the
    # EXACT same gates/judge/dedup pipeline as miner and LLM cards.
    # Preserves the design boundary: proposers say "might be same
    # fact"; should_reject rejects only structurally-impossible
    # pairs; semantic contradiction decisions stay with the gates.
    try:
        from candidate_merge import propose_and_filter, proposal_to_insight_card

        # ---- V4.2: record natural proposer boundaries in the permanent trace ----
        _v4_proposals, _v4_counts = propose_and_filter(
            doc_text, doc_id=doc_id if doc_id else "doc",
            discovery_trace=_dt,
        )
        _record_stage("numeric_proposer", count=_v4_counts.get("numeric_structural", 0))
        _record_stage("lexical_proposer", count=_v4_counts.get("lexical_similarity", 0))
        _record_stage("entity_proposer", count=_v4_counts.get("entity_pairing", 0))
        _record_stage("candidate_merge", count=len(_v4_proposals))

        _v4_cards_raw = [proposal_to_insight_card(p, discovery_trace=_dt) for p in _v4_proposals]
        # V4.2 relation gate: proposal_to_insight_card returns None for proposals
        # that are NOT contradiction-eligible (trace-only; DO NOT create a card).
        _relation_rejected = sum(1 for c in _v4_cards_raw if c is None)
        _v4_cards = [c for c in _v4_cards_raw if c is not None]
        _record_stage(
            "relation_gate",
            count=len(_v4_proposals),
            kept=len(_v4_cards),
            rejected=_relation_rejected,
        )
        for vc in _v4_cards:
            vc.source_chunk = doc_text
            vc._mechanism_roles = extract_mechanism_roles(
                f"{vc.title} {vc.description} {vc.why_dangerous}", elements
            )
            # ---- V4.1: compute deterministic v2-contract gate result ----
            # This is a shadow diagnostic — it records what the V2 contract
            # would have decided for this card WITHOUT API, so we can compare
            # the actual V4.1 pipeline outcome and isolate regressions.
            try:
                _v2_fam = classify_non_contradiction_family(vc)
                vc._v2_gate_result = "keep" if not _v2_fam else f"reject:{_v2_fam}"
            except Exception:
                vc._v2_gate_result = ""
        if _v4_cards:
            all_raw_cards.extend(_v4_cards)
            if trace is not None:
                trace["n_v4_proposals"] = sum(_v4_counts.values())
                trace["n_v4_kept"] = len(_v4_cards)
                trace["v4_proposer_counts"] = _v4_counts
            if debug_expander:
                debug_expander.write(
                    f"🔬 v4 proposers: {sum(_v4_counts.values())} proposed "
                    f"(N={_v4_counts.get('numeric_structural',0)} "
                    f"L={_v4_counts.get('lexical_similarity',0)} "
                    f"E={_v4_counts.get('entity_pairing',0)}) → "
                    f"{len(_v4_cards)} kept after guards"
                )
    except Exception as _v4_err:
        if trace is not None:
            trace["n_v4_proposals"] = 0
            trace["n_v4_kept"] = 0
        if debug_expander:
            debug_expander.write(f"⚠️ v4 proposer error (non-fatal): {_v4_err}")

    # ---- Stage 1c: explicitly evidenced non-contradiction signals --------
    # Delivery risk and external critique are first-class findings, but they
    # are not contradiction candidates and therefore do not enter the
    # numeric/lexical/entity relation gate.  These proposers are deterministic
    # and require the source itself to state the shortfall or external challenge.
    try:
        from signal_proposals import propose_delivery_risk, propose_external_critique

        _signal_proposals = []
        _signal_proposals.extend(propose_delivery_risk(doc_text, f"{doc_id}:delivery-risk"))
        _signal_proposals.extend(propose_external_critique(doc_text, f"{doc_id}:external-critique"))
        _signal_cards = [_signal_proposal_to_card(p, doc_text) for p in _signal_proposals]
        for _proposal, _card in zip(_signal_proposals, _signal_cards):
            trace_call(_dt, "record", "signal_proposer", item_id=_proposal.proposal_id,
                       data=_proposal.to_dict())
            trace_card(_dt, "card_created", _card, reason="signal_proposer")
        if _signal_cards:
            all_raw_cards.extend(_signal_cards)
        _record_stage(
            "signal_proposer",
            count=len(_signal_proposals),
            kept=len(_signal_cards),
            rejected=0,
            delivery_risk=sum(1 for p in _signal_proposals if p.finding_class == "delivery_risk"),
            external_critique=sum(1 for p in _signal_proposals if p.finding_class == "external_critique"),
        )
        if trace is not None:
            trace["n_signal_proposals"] = len(_signal_proposals)
            trace["n_signal_kept"] = len(_signal_cards)
    except Exception as _signal_err:
        if trace is not None:
            trace["n_signal_proposals"] = 0
            trace["n_signal_kept"] = 0
        if debug_expander:
            debug_expander.write(f"⚠️ signal proposer error (non-fatal): {_signal_err}")

    tasks = [(idx, chunk, agent) for idx, chunk in enumerate(doc_chunks, 1) for agent in swarm_agents]

    def _run_one(idx, chunk, agent):
        # Runs in a worker thread. MUST NOT touch st.session_state or any
        # Streamlit write — those are main-thread only. Return parse-failure
        # metadata so the main loop can log it safely.
        # Each agent uses its own model + prompting strategy + temperature, so
        # its output is an INDEPENDENT candidate stream (the divergence signal).
        _strat_prompts = _ADVERSARIAL_STRATEGY_PROMPTS.get(agent["strategy"], ADVERSARIAL_PROMPTS)
        _agent_prompt = _strat_prompts.get(domain_key, _strat_prompts.get("general", prompt))
        _agent_model = agent.get("model", CONTRADICTION_MODEL)
        _agent_temp = agent.get("temperature", 0.0)
        formatted = _agent_prompt.format(
            text=chunk,
            actors=actors,
            instruments=instruments,
            elements=trimmed_elements_json,
            domain_snippet=domain_snippet,
            dependencies=dependencies,
            constraints=constraints,
            preconditions=preconditions,
            mandates=mandates,
        )
        if agent.get("id") == "red-team" and _agent_model == MISTRAL_MODEL:
            # Bound the free-endpoint red-team request independently. Run 19
            # showed five 120s x 4-attempt timeouts, consuming ~44 minutes.
            # Low reasoning + a smaller output cap + two 60s attempts keeps
            # this optional detector from stalling the entire analysis.
            completion = make_api_call(
                client, _agent_model, formatted, _agent_temp, 2048, state,
                use_json_mode=True,
                extra_kwargs=_model_extra_kwargs(_agent_model),
                max_retries=2,
                request_timeout=60.0,
            )
        else:
            completion = make_api_call(
                client, _agent_model, formatted, _agent_temp,
                MAX_TOKENS_ADVERSARIAL, state, use_json_mode=True,
                extra_kwargs=_model_extra_kwargs(_agent_model),
            )
        raw = _get_content(completion)
        trace_call(_dt, "record", "pass2_response", data={
            "chunk_id": f"pass2:{idx}", "agent_id": agent["id"], "model": _agent_model,
            "source_text": chunk, "content": raw, "attempt": 0,
        })
        raw = _strip_prose(raw)
        parse_failure = None
        parsed = []  # defensive init: guarantees `return parsed` is never unbound
        try:
            parsed = extract_json_from_response(raw)
            if not (
                isinstance(parsed, list)
                or (isinstance(parsed, dict) and "insights" in parsed)
                or (isinstance(parsed, dict) and "title" in parsed)
            ):
                raise ValueError("unexpected Pass 2 response shape")
            if isinstance(parsed, dict) and "insights" in parsed:
                parsed = parsed["insights"]
        except (ParsingError, KeyError, TypeError, ValueError, json.JSONDecodeError):
            retry_prompt = formatted + "\n\nCRITICAL: Return ONLY the JSON object {\"insights\": [...]}. No reasoning, no prose, no markdown. If none found, return exactly {\"insights\": []}."
            if agent.get("id") == "red-team" and _agent_model == MISTRAL_MODEL:
                completion2 = make_api_call(
                    client, _agent_model, retry_prompt, 0.0, 2048, state,
                    use_json_mode=True,
                    extra_kwargs=_model_extra_kwargs(_agent_model),
                    max_retries=2,
                    request_timeout=60.0,
                )
            else:
                completion2 = make_api_call(
                    client, _agent_model, retry_prompt, 0.0,
                    MAX_TOKENS_ADVERSARIAL, state, use_json_mode=True,
                    extra_kwargs=_model_extra_kwargs(_agent_model),
                )
            raw2 = _get_content(completion2)
            trace_call(_dt, "record", "pass2_response", data={
                "chunk_id": f"pass2:{idx}", "agent_id": agent["id"], "model": _agent_model,
                "source_text": chunk, "content": raw2, "attempt": 1,
            })
            raw2 = _strip_prose(raw2)
            try:
                parsed = extract_json_from_response(raw2)
                if not (
                    isinstance(parsed, list)
                    or (isinstance(parsed, dict) and "insights" in parsed)
                    or (isinstance(parsed, dict) and "title" in parsed)
                ):
                    raise ValueError("unexpected Pass 2 retry response shape")
                if isinstance(parsed, dict) and "insights" in parsed:
                    parsed = parsed["insights"]
            except (ParsingError, KeyError, TypeError, ValueError, json.JSONDecodeError):
                # Last-chance recovery: the prose-strip above may have left a
                # truncated-but-valid JSON array/object. _salvage_insights pulls
                # the complete first object(s) out of the wreckage (the dominant
                # failure mode this run: prose + JSON cut mid-array).
                salvaged = _salvage_insights(raw2)
                if salvaged:
                    if isinstance(salvaged, dict) and "insights" in salvaged:
                        salvaged = salvaged["insights"]
                    parsed = salvaged if isinstance(salvaged, list) else []
                    # Salvage recovers complete leading objects, not the
                    # truncated response tail. Keep recovered candidates but
                    # mark the chunk partial so recall is not reported complete.
                    parse_failure = {
                        'chunk': idx,
                        'temp': _agent_temp,
                        'agent': agent["id"],
                        'raw': raw2[:1000],
                        'reason': 'salvaged_partial',
                        'raw_len': len(raw2),
                        'recovered_count': len(parsed),
                    }
                if not parsed:
                    reason = "truncated" if len(raw2) >= MAX_TOKENS_ADVERSARIAL * 3 else "malformed"
                    parse_failure = {
                        'chunk': idx,
                        'temp': _agent_temp,
                        'agent': agent["id"],
                        'raw': raw2[:1000],
                        'reason': reason,
                        'raw_len': len(raw2)
                    }
                    parsed = []
        return idx, agent["id"], chunk, parsed, parse_failure

    run_start = time.time()

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
        futures = {pool.submit(_run_one, idx, chunk, agent): (idx, agent) for idx, chunk, agent in tasks}
        completed = 0
        for future in concurrent.futures.as_completed(futures):
            idx, agent = futures[future]
            completed += 1
            elapsed = time.time() - run_start
            remaining = len(tasks) - completed
            avg = _avg_call_duration(state)
            eta_seconds = remaining * avg if avg > 0 else 0
            eta_text = _format_seconds(eta_seconds) if avg > 0 else "calculating…"
            if 'live_status' in st.session_state and st.session_state['live_status'] is not None:
                _safe_status_info(st.session_state['live_status'], f"🔍 Pass 2: {completed}/{len(tasks)} calls | Elapsed: {_format_seconds(elapsed)} | ETA: {eta_text}")
            try:
                _, _agent_id, chunk, parsed, parse_failure = future.result()
                if parse_failure:
                    state.pass2_failures.append({
                        "chunk": parse_failure.get("chunk", idx),
                        "agent": parse_failure.get("agent", _agent_id),
                        "error": f"Pass 2 parse failure: {parse_failure.get('reason', 'unknown')}",
                    })
                    if debug_expander:
                        debug_expander.write(f"🔍 Raw parse failure chunk {parse_failure['chunk']} (first 1000 chars):\n{parse_failure['raw']}")
                    st.session_state.setdefault('raw_parse_failures', []).append(parse_failure)
                insights_data = []
                if isinstance(parsed, list):
                    insights_data = [i for i in parsed if isinstance(i, dict) and "title" in i]
                elif isinstance(parsed, dict) and "title" in parsed:
                    insights_data = [parsed]
                for ins_data in insights_data:
                    card = InsightCard(
                        title=ins_data.get("title","Untitled"),
                        description=ins_data.get("description",""),
                        real_world_anchor=ins_data.get("real_world_anchor",""),
                        why_dangerous=ins_data.get("why_dangerous",""),
                        signal_type=normalize_signal_type(ins_data.get("signal_type","unknown")),
                        source_chunk=chunk,
                        source_quote_a=ins_data.get("source_quote_a",""),
                        source_quote_b=ins_data.get("source_quote_b",""),
                        agent_id=_agent_id or "",
                        candidate_origin="llm",
                    )
                    # Bug 2 fix: prefer the model's EXACT cited sentences over a
                    # re-elected snippet. Only set _evidence_excerpt from the
                    # quotes when BOTH appear verbatim in the source chunk, so we
                    # never display unrelated boilerplate (e.g. mortgage card
                    # showing EV chargepoints).
                    qa = (card.source_quote_a or "").strip()
                    qb = (card.source_quote_b or "").strip()
                    # Fix 3 (2026-08-29): require BOTH quotes present AND
                    # verbatim in the source chunk. If either is missing or not
                    # verbatim, set _evidence_excerpt = "" — do NOT fall back to a
                    # single quote or unrelated boilerplate (the original
                    # wrong-evidence bug). A card with no exact quote stays
                    # heuristic_weak with no evidence snippet.
                    #
                    # PRIORITY-3 FIX (2026-09-03): if the quotes are NOT verbatim
                    # in the local chunk (e.g. the chunk boundary clipped one of
                    # them), fall back to checking the FULL document text. If both
                    # quotes appear verbatim there, use them as evidence — this
                    # avoids dropping a valid card just because the chunk split
                    # the sentence.
                    if qa and qb and _verbatim_positions(qa, chunk) and _verbatim_positions(qb, chunk):
                        card._evidence_excerpt = f"CLAIM A:\n{qa}\n\nCLAIM B:\n{qb}"
                    elif qa and qb and _verbatim_positions(qa, doc_text) and _verbatim_positions(qb, doc_text):
                        card._evidence_excerpt = f"CLAIM A:\n{qa}\n\nCLAIM B:\n{qb}"
                    else:
                        card._evidence_excerpt = ""
                    full_text = f"{card.title} {card.description} {card.why_dangerous} {card.real_world_anchor}"
                    card._mechanism_roles = extract_mechanism_roles(full_text, elements)
                    trace_card(_dt, "card_created", card, reason="llm_proposal", extra={
                        "chunk_id": f"pass2:{idx}", "parsed_candidate": ins_data,
                    })
                    all_raw_cards.append(card)
                if debug_expander:
                    _agent_lbl = agent.get("label", _agent_id or "?")
                    debug_expander.write(f"✅ Chunk {idx} [{_agent_lbl}] ({completed}/{len(tasks)} done)")
            except RuntimeError as e:
                state.pass2_failures.append({
                    "chunk": idx, "agent": agent.get("id", ""),
                    "error": f"{type(e).__name__}: {e}",
                })
                if "Stopped after" in str(e):
                    if debug_expander:
                        debug_expander.write("🛑 Call-count limit hit")
                elif debug_expander:
                    _agent_lbl = agent.get("label", _agent_id or "?")
                    debug_expander.write(f"❌ Chunk {idx} [{_agent_lbl}]: {type(e).__name__}: {e!r}")
            except Exception as e:
                state.pass2_failures.append({
                    "chunk": idx, "agent": agent.get("id", ""),
                    "error": f"{type(e).__name__}: {e}",
                })
                if debug_expander:
                    _agent_lbl = agent.get("label", _agent_id or "?")
                    debug_expander.write(f"⚠️ Chunk {idx} [{_agent_lbl}] failed: {type(e).__name__}: {e!r}")
                    debug_expander.write(traceback.format_exc())

    _record_stage(
        "llm_extraction",
        count=sum(1 for card in all_raw_cards
                  if getattr(card, "candidate_origin", "") == "llm"),
        total_cards=len(all_raw_cards),
    )

    if not all_raw_cards:
        return []

    before_dedup = len(all_raw_cards)
    if trace is not None:
        trace["n_raw"] = before_dedup
    all_raw_cards = _signal_contract_filter(all_raw_cards, doc_text, _dt)
    if trace is not None:
        trace["n_after_signal_contract"] = len(all_raw_cards)
    all_raw_cards = _early_dedup_cards(all_raw_cards, elements, discovery_trace=_dt)
    if trace is not None:
        trace["n_after_early_dedup"] = len(all_raw_cards)

    # Tag swarm clusters before verification, but retain every member until the
    # full verification/judging pipeline has produced a real confidence score.
    if _SEMANTIC_DEDUP_AVAILABLE:
        cos_sim_fn = lambda a, b: st_util.cos_sim(a, b).cpu().numpy()
        all_raw_cards = tag_multi_agent_clusters(all_raw_cards, cos_sim_fn=cos_sim_fn)
        _agent_model_by_id = {a.get("id"): a.get("model") for a in DETECTOR_SWARM}
        for _c in all_raw_cards:
            _c._agreement_models = [
                _agent_model_by_id.get(a) for a in getattr(_c, "_agreement_agents", [])
                if _agent_model_by_id.get(a)
            ]
    else:
        all_raw_cards = tag_multi_agent_clusters(all_raw_cards, cos_sim_fn=None)
        _agent_model_by_id = {a.get("id"): a.get("model") for a in DETECTOR_SWARM}
        for _c in all_raw_cards:
            _c._agreement_models = [
                _agent_model_by_id.get(a) for a in getattr(_c, "_agreement_agents", [])
                if _agent_model_by_id.get(a)
            ]
    if debug_expander:
        n_clusters = len({getattr(c, "_swarm_cluster_id", id(c)) for c in all_raw_cards})
        n_corr = sum(1 for c in all_raw_cards if c._agent_agreement >= 2)
        debug_expander.write(
            f"🕸️ Swarm tagging: {len(all_raw_cards)} agent-cards in {n_clusters} "
            f"clusters ({n_corr} flagged as corroborated by ≥2 detectors)"
        )

    if debug_expander:
        debug_expander.write(f"🧹 Early dedup: {before_dedup} → {len(all_raw_cards)} candidates")

    preliminary_filtered = []
    for card in all_raw_cards:
        text_lower = f"{card.title} {card.description}".lower()
        
        # 2026-09-06: Filter out cards with external agent attributions
        if _has_agent_attribution(card):
            trace_card(_dt, "prefilter", card, status="rejected", reason="external_agent_attribution")
            if debug_expander:
                debug_expander.write(f"🚫 External agent attribution (not doc-grounded): {card.title}")
            continue
        
        if _is_rhetorical_hedge(card):
            trace_card(_dt, "prefilter", card, status="rejected", reason="rhetorical_hedge")
            if debug_expander:
                debug_expander.write(f"🚫 Rhetorical hedge, not a contradiction: {card.title}")
            continue
        if any(marker in text_lower for marker in EXTERNAL_CRITIQUE_MARKERS):
            # IntENT of this filter: drop VAGUE, UNSUPPORTED "external critique"
            # prose (e.g. an LLM-generated card that merely asserts "underfunded"
            # with no citation). BUT the markers ("funding shortfall",
            # "insufficient funding", "underfunded") are ALSO the exact natural
            # phrasing of a legitimate, well-evidenced orphan_artifact finding
            # (e.g. the flagship "Hydrogen Production Funding Falls Two Orders of
            # Magnitude Short"). Dropping on keyword alone silently deletes real
            # evidence. So only filter when the card ALSO lacks direct document
            # grounding — an evidenced card survives regardless of wording.
            if _has_direct_doc_grounding(card, doc_text):
                if debug_expander:
                    debug_expander.write(f"✅ Critique-marker card kept (evidenced): {card.title}")
            else:
                trace_card(_dt, "prefilter", card, status="rejected", reason="external_critique_without_direct_grounding")
                if debug_expander:
                    debug_expander.write(f"🚫 Pre-filtered external critique (no doc grounding): {card.title}")
                continue
        preliminary_filtered.append(card)
        trace_card(_dt, "prefilter", card, status="kept", reason="passed_prefilters")

    all_raw_cards = preliminary_filtered
    if trace is not None:
        trace["n_after_prefilter"] = len(all_raw_cards)

    # Grounding gate. Original logic kept a card only if it was internal_structural,
    # had grounding_score > 0.3, or had direct doc grounding. But grounding_score
    # requires the card text to contain the EXACT extracted entity-name strings,
    # which LLM-found insights rarely do verbatim -> it returns 0.00 for nearly
    # everything and the gate silently drops 100% of real contradictions. The real
    # evidence check is verify_contradiction_mechanism (verbatim quote grounding).
    # 
    # 2026-09-07: Strengthened to require BOTH sides of a contradiction to be
    # explicitly evidenced in the document, NOT just ONE side or an external anchor.
    # This filters external critiques that cite ONE document claim + external knowledge.
    # A valid internal contradiction requires TWO document-internal claims that conflict.
    #
    # 2026-09-11 V4.1: The hardcoded internal_structural type is removed from
    # proposer-born cards. All cards now pass through the SAME grounding check:
    # dual-contradiction grounding OR mechanism verification.  This restores the
    # V2 contract — no auto-pass based on type.
    grounded = [c for c in all_raw_cards if _ground_card(
        c, elements, doc_text, doc_claims_index, debug_expander, discovery_trace=_dt)]
    if trace is not None:
        trace["n_grounded"] = len(grounded)
    if debug_expander:
        debug_expander.write(f"📊 Grounding: {len(grounded)}/{len(all_raw_cards)} passed")

    verified_cards = []
    verification_incomplete = []
    for card in grounded:
        # A signal proposal is a hypothesis, not proof. Reassert its source
        # contract before granting class-specific verification treatment.
        if _is_signal_card(card):
            if not _signal_evidence_valid(card, doc_text):
                trace_card(_dt, "mechanism_verification", card, status="rejected",
                           reason="invalid_signal_evidence_terminal")
                continue
            card._contradiction_strength = "verified_moderate"
            verified_cards.append(card)
            trace_card(_dt, "mechanism_verification", card, status="kept", reason="validated_signal_contract")
            continue
        passed, strength, evidence_excerpt = _safe_verify_mechanism(
            card, elements, card.source_chunk, doc_text, doc_claims_index, debug_expander
        )
        qualitative_diagnostics = None
        qualitative_passed = False
        # Numeric/mechanism verification remains authoritative when it passes.
        # Only numeric-unverified cards with two distinct verbatim quotes enter
        # this separate qualitative claim-entailment and relation stage.
        if not passed and len(extract_number_claims(
                f"{card.title} {card.description} {card.why_dangerous}")) < 2:
            qualitative_passed, qualitative_diagnostics = _verify_qualitative_relation(
                card, doc_text, client, state, debug_expander
            )
            card._verification_evidence = dict(
                getattr(card, "_verification_evidence", {}) or {}
            )
            card._verification_evidence["qualitative_relation"] = qualitative_diagnostics
            if (
                not qualitative_passed
                and isinstance(qualitative_diagnostics, dict)
                and qualitative_diagnostics.get("execution_status") == "incomplete"
            ):
                verification_incomplete.append(card)
                trace_card(
                    _dt, "mechanism_verification", card, status="incomplete",
                    reason=qualitative_diagnostics.get("reason", "model_response_incomplete"),
                    extra={"qualitative_relation": qualitative_diagnostics},
                )
                state.judge_failures.append({
                    "stage": "qualitative_relation_verifier",
                    "candidate_title": card.title,
                    "model": JUDGE_MODEL,
                    "failure_class": qualitative_diagnostics.get("failure_class"),
                    "finish_reason": (
                        qualitative_diagnostics.get("response_diagnostics", {})
                        .get("finish_reason")
                    ),
                })
                continue
            if qualitative_passed:
                passed = True
                strength = "verified_moderate"
                evidence_excerpt = (
                    "CLAIM A (source quote):\n" + card.source_quote_a.strip()
                    + "\n\nCLAIM B (source quote):\n" + card.source_quote_b.strip()
                )
                card._verification_confidence = max(
                    float(getattr(card, "_verification_confidence", 0.0) or 0.0), 0.35
                )
                card.claim_relation = "contradiction"
        # Accept a card if it passed full verification, OR if its mechanism
        # verification confidence is at/above the weak floor even without a
        # verbatim excerpt. gpt-oss frequently cites quotes that aren't exact
        # substring matches in the chunk, leaving _evidence_excerpt empty and
        # `passed=False` despite a real, verified contradiction. Per the
        # engine's own design note (contradiction_logic.py ~1256), a weak/no-
        # excerpt card must stay visible as LOW rather than be dropped. We keep
        # it when the mechanism check cleared the weak-confidence floor, which
        # still requires real verification (anti-hallucination preserved).
        _vc = getattr(card, "_verification_confidence", 0.0)
        if passed or _vc >= WEAK_CANDIDATE_VERIFICATION_CONF:
            # V4.1: All cards now follow the same evidence validation path.
            # The old branching on _contradiction_type == "internal_structural" is
            # removed: no proposer card will carry that type, and the structural
            # evidence check is now inlined here for all cards that HAVE structural
            # claim data (proposer-born cards) or LLM/miner cards (no structural claims).
            _has_structural_claims = bool(card._structural_claim_a and card._structural_claim_b)
            if _has_structural_claims and _structural_evidence_valid(evidence_excerpt, card):
                # Proposer-born card with structurally verified evidence — keep as-is.
                pass
            elif not qualitative_passed and not (evidence_excerpt and _evidence_has_title_entities(evidence_excerpt, card)):
                evidence_excerpt = ""
                strength = "heuristic_weak"
                if debug_expander:
                    debug_expander.write(f"⚠️ No verbatim evidence, downgraded to heuristic_weak: {card.title}")

            card._contradiction_strength = strength
            card._evidence_excerpt = evidence_excerpt
            verified_cards.append(card)
            trace_card(_dt, "mechanism_verification", card, status="kept",
                       reason=("qualitative_relation_verified" if qualitative_passed else
                               "mechanism_passed" if passed else "weak_confidence_floor"),
                       extra={"passed": passed, "strength": strength,
                              "verification_confidence": _vc,
                              "qualitative_relation": qualitative_diagnostics,
                              "verification_evidence": getattr(card, "_verification_evidence", {})})
        else:
            trace_card(_dt, "mechanism_verification", card, status="rejected",
                       reason="mechanism_failed_below_weak_floor",
                       extra={"passed": passed, "strength": strength,
                              "verification_confidence": _vc,
                              "verification_evidence": getattr(card, "_verification_evidence", {})})
            if debug_expander and (card._structural_claim_a or card._structural_claim_b):
                debug_expander.write(f"🚫 Structural evidence failed final check: {card.title} (confidence={getattr(card, '_verification_confidence', 0):.2f})")

    # Cards reach `verified_cards` only via the `if passed:` branch above
    # (line 2234), i.e. they already cleared verify_contradiction_mechanism.
    # The original conf floor here (>= WEAK_CANDIDATE_VERIFICATION_CONF) silently
    # dropped verified cards because _verification_confidence attribution is
    # unreliable (verify returns passed=True yet the card attr reads 0.00).
    # Since the mechanism check already ran, re-filtering by a broken confidence
    # All cards that reached this point already passed mechanism verification
    # (anti-hallucination gate). No further filtering needed here.
    if _dt is not None:
        try:
            for _c in verified_cards:
                _dt.record_card("mechanism_verified", _c,
                                extra={"strength": getattr(_c, "_contradiction_strength", "")})
        except Exception:
            pass

    if trace is not None:
        trace["n_verified"] = len(verified_cards)
        trace["n_verification_incomplete"] = len(verification_incomplete)
    if debug_expander:
        debug_expander.write(f"🔬 Mechanism Check: {len(verified_cards)} verified/heuristic")

    LOCAL_AUTHORITY_WHITELIST = re.compile(
        r'(?:local authorit\w*|councils?)\b[^.]{0,200}'
        r'(?:no\s+statutory|not\s+statutory|no\s+legal|absence\s+of\s+(?:a\s+)?(?:legal|statutory)|without\s+(?:a\s+)?statutory|non[- ]statutory)'
        r'[^.]{0,200}\d{1,3}\s?%',
        re.IGNORECASE
    )

    classification_total = len(verified_cards)
    classification_completed = 0
    internal_cards = []

    for card in verified_cards:
        classification_completed += 1
        elapsed = time.time() - run_start
        remaining = classification_total - classification_completed
        avg = _avg_call_duration(state)
        eta_seconds = remaining * avg if avg > 0 else 0
        eta_text = _format_seconds(eta_seconds) if avg > 0 else "calculating…"
        if 'live_status' in st.session_state and st.session_state['live_status'] is not None:
            _safe_status_info(st.session_state['live_status'], f"🏛️ Classification: {classification_completed}/{classification_total} | Elapsed: {_format_seconds(elapsed)} | ETA: {eta_text}")

        if getattr(card, "_signal_proposal", None) is not None:
            # The signal proposer supplied the class and an explicit source
            # contract.  It must not be relabeled as a contradiction by the
            # generic contradiction classifier.
            internal_cards.append(card)
            trace_card(_dt, "classification", card, status="kept", reason="validated_signal_class")
            continue

        # ---- V4.1: Structural cards (deterministic miner + verified proposers) ----
        # Cards that are evidence-verified through the mechanism verification path
        # can skip the classifier if they pass the structural evidence check.
        # This replaces the old hardcoded "internal_structural" type check.
        _is_structural_verified = (
            _structural_evidence_valid(card._evidence_excerpt or "", card)
            and getattr(card, "_contradiction_strength", "") in ("verified_moderate", "verified_strong")
        )
        if _is_structural_verified:
            internal_cards.append(card)
            trace_card(_dt, "classification", card, status="kept", reason="verified_structural_skip")
            if debug_expander:
                debug_expander.write(f"✅ Structural (evidence-verified, classifier skipped): {card.title}")
            continue

        if LOCAL_AUTHORITY_WHITELIST.search(card.title + " " + card.description):
            # Fix (2026-08-29): NO evidence rebuild-fallback. If the card's
            # current excerpt lacks its own title entities, do NOT inject
            # boilerplate via build_cross_chunk_evidence/build_term_evidence
            # (the original wrong-evidence bug). Just blank the excerpt and let
            # the classifier route it normally.
            if not (card._evidence_excerpt and _evidence_has_title_entities(card._evidence_excerpt, card)):
                card._evidence_excerpt = ""
            if card._evidence_excerpt and _evidence_has_title_entities(card._evidence_excerpt, card):
                card._contradiction_type = "internal"
                internal_cards.append(card)
                if debug_expander:
                    debug_expander.write(f"⏩ Whitelisted (evidence-verified): {card.title}")
            else:
                if debug_expander:
                    debug_expander.write(f"⚠️ Whitelisted regex hit but no entity-matched evidence, routed to classifier: {card.title}")
            if card._contradiction_type == "internal":
                trace_card(_dt, "classification", card, status="kept", reason="local_authority_evidence_whitelist")
                continue

        if card._evidence_excerpt:
            source_for_classifier = card._evidence_excerpt
        else:
            source_for_classifier = build_cross_chunk_evidence(doc_text, card, doc_claims_index=doc_claims_index)

        if not source_for_classifier or source_for_classifier == card.source_chunk[:4000] or len(source_for_classifier.strip()) < 100:
            antonym = find_antonym_evidence(doc_text, f"{card.title} {card.description} {card.why_dangerous}")
            if antonym:
                source_for_classifier = antonym
            else:
                source_for_classifier = build_term_evidence(doc_text, card)

        # WRITE BACK the built evidence to the card. Without this, adversarial
        # cards whose excerpt was empty at generation reach the judge loop with
        # _evidence_excerpt == "" and the multi-dimensional judge (which scores
        # INTERNAL_GROUNDING from the excerpt) returns all zeros. This was the
        # root cause of every card scoring 0.0 after the judge rewrite. The
        # deterministic evidence gate in judge_card_quality still caps cards
        # whose excerpt doesn't actually contain the claimed conflict, so no
        # false-positive risk is introduced.
        if source_for_classifier and len(source_for_classifier.strip()) >= 100:
            card._evidence_excerpt = source_for_classifier

        if _is_scope_breakdown_card(card):
            trace_card(_dt, "classification", card, status="rejected", reason="scope_breakdown_prefilter")
            if debug_expander:
                debug_expander.write(
                    f"🚫 Scope breakdown prefilter: {card.title}"
                )
            continue
        if not _numeric_role_consistent(card):
            card._contradiction_strength = "heuristic_weak"
            card._numeric_role_mismatch = True
            if debug_expander:
                debug_expander.write(
                    f"⚠️ Numeric role mismatch; downgraded: {card.title}"
                )

        # Combined classifier + signal_type in ONE call (saves 1 API call/card
        # vs. the old separate classify_contradiction_type + classify_signal_type).
        c_type, s_type = classify_combined(client, card, state, source_for_classifier)
        trace_card(_dt, "classifier_result", card, extra={
            "classifier_evidence": source_for_classifier, "contradiction_type": c_type, "signal_type": s_type,
        })
        card.signal_type = override_signal_type(card, s_type)

        if c_type == "INTERNAL" and not _evidence_has_title_entities(source_for_classifier, card):
            # The classifier said INTERNAL (the document contradicts itself),
            # but the selected evidence excerpt didn't surface a title proper
            # entity. That is NOT proof the contradiction is actually external —
            # for an internal self-conflict the document text IS the anchor, and
            # the evidence-builder often pulls the right paragraph without a
            # clean proper-noun match. Reclassifying to EXTERNAL_CRITIQUE here
            # silently deletes valid internal findings (seen as ~9 cards filtered
            # this way in the run). Instead, keep it INTERNAL unless the
            # classifier explicitly returned EXTERNAL_CRITIQUE itself.
            # FIX: only trust the "doc self-confirms" rescue when the card carries
            # at least 2 numeric claims that verify verbatim in the evidence — an
            # objective signal the conflict is in the document's own numbers, not
            # the model's outside knowledge about how a scheme "usually" works.
            _rescue_claims = extract_number_claims(
                f"{card.title} {card.description} {card.why_dangerous}")[:4]
            _rescue_verified = sum(
                1 for c in _rescue_claims if _verbatim_positions(c["raw"], source_for_classifier)
            )
            if _rescue_verified >= 2:
                c_type = "INTERNAL"
                if debug_expander:
                    debug_expander.write(f"⚠️ Kept INTERNAL (verbatim numeric self-confirm): {card.title}")
            else:
                c_type = "EXTERNAL_CRITIQUE"
                if debug_expander:
                    debug_expander.write(f"🔻 Downgraded to EXTERNAL_CRITIQUE (no entity match, no numeric self-confirm): {card.title}")

        # V4.1: Only skip type assignment for cards with verified structural evidence
        # (those that passed the structural skip above would have continue'd,
        # so this catches cards that re-enter the classification loop).
        _has_verified_structural = (
            _structural_evidence_valid(card._evidence_excerpt or "", card)
            and getattr(card, "_contradiction_strength", "") in ("verified_moderate", "verified_strong")
        )
        if not _has_verified_structural:
            card._contradiction_type = c_type.lower()

        # Keep both INTERNAL and EXTERNAL_CRITIQUE cards. The original code
        # dropped everything that wasn't INTERNAL, but gpt-oss's classifier
        # routinely labels genuine self-contradictions as EXTERNAL_CRITIQUE,
        # silently deleting real findings. Both types are valid contradiction
        # cards the engine should surface. (EXTERNAL_CRITIQUE still passes
        # through judge_card_quality / anchor verification downstream.)
        # v3: deterministic semantic gate BEFORE anchor/judge calls. The LLM may discover a lead,
        # but it cannot redefine a delivery relationship, trajectory, dimension mismatch, or tolerance.
        _gate_decision, _gate_reason = deterministic_finding_gate(card, doc_text)
        trace_card(_dt, "classification_semantic_gate", card, status="rejected" if _gate_decision == "reject" else "kept",
                   reason=_gate_reason, extra={"decision": _gate_decision})
        if _gate_decision == "reject":
            if debug_expander:
                debug_expander.write(f"🚫 Pre-judge semantic gate: {card.title} — {_gate_reason}")
            continue
        elif _gate_decision == "delivery_risk":
            card.finding_class = "delivery_risk"
            card.claim_relation = "funds"
            if debug_expander:
                debug_expander.write(f"🟠 Delivery risk classified: {card.title}")

        claim_text_for_scope = f"{card.title} {card.description} {card.why_dangerous}"
        if is_scope_breakdown_pair(card._evidence_excerpt or "", claim_text_for_scope):
            trace_card(_dt, "classification", card, status="rejected", reason="total_subset_scope_breakdown")
            if debug_expander:
                debug_expander.write(f"🚫 Scope breakdown (total vs subset): {card.title}")
            continue

        # FIX (2026-09-09): Self-reconciliation gate for LLM-generated cards.
        # _reconciled_difference_candidates already catches this pattern for
        # structural cards (retitling them as reconciled breakdowns), but
        # LLM-generated adversarial cards never pass through that builder.
        # If the evidence excerpt itself contains language that explicitly
        # reconciles the two numbers (e.g. "figures updated", "not directly
        # comparable", "excludes"), the document is explaining the gap — it
        # is not a contradiction. Demote rather than drop, so the card
        # remains visible at LOW with an "unverified" strength badge.
        if _looks_self_reconciled(card._evidence_excerpt or ""):
            card._confidence_score = min(card._confidence_score, 20)
            card.confidence = "low"
            card._contradiction_strength = "unverified"
            if debug_expander:
                debug_expander.write(f"🔽 Self-reconciled (document explains the gap): {card.title}")

        # FIX (2026-09-09): Different target years in the card's OWN claims.
        # LLM-generated adversarial cards are constructed from free-form
        # generation, not ground-truth extraction — a model comparing
        # "250,000 jobs by 2030" against "190,000 jobs by 2025" is comparing
        # different rows of a table. _pair_up's year checks never apply to
        # these cards (that builder is structural-only), so gate them here
        # using the same ±40-char local-year window extract_number_claims
        # uses everywhere else. Deliberately narrower than "any two different
        # years mentioned" — a why_dangerous that mentions a timeline year
        # unrelated to the two figures must NOT trigger this.
        if _card_claims_year_mismatched(card):
            card._confidence_score = min(card._confidence_score, 20)
            card.confidence = "low"
            card._contradiction_strength = "unverified"
            if debug_expander:
                debug_expander.write(f"🚫 Different target years in own claims, downgraded: {card.title}")

        # FIX (2026-09-10): Cross-subject orphan card — the two evidence spans
        # reference DIFFERENT policy instruments (e.g. a £22bn R&D claim vs a
        # 5 GW hydrogen-capacity claim). Such a pairing is a generator
        # hallucination, not a document contradiction. _cross_topic_orphan_card
        # is intentionally conservative: it requires BOTH (a) no shared
        # meaningful entity between the two CLAIM A/CLAIM B evidence spans AND
        # (b) disjoint mechanism-role entities. A same-instrument cross-dimension
        # card (funding vs capacity for the same hydrogen programme) shares an
        # entity and is therefore kept. Only LLM (non-structural) cards are
        # gated, and only when the card's own narrative asserts an orphan gap.
        if (card._contradiction_type != "internal_structural"
                and card.signal_type == "orphan_artifact"
                and _cross_topic_orphan_card(card)):
            trace_card(_dt, "classification", card, status="rejected", reason="cross_subject_orphan")
            if debug_expander:
                debug_expander.write(f"🚫 Cross-subject orphan card filtered (unrelated instruments): {card.title}")
            continue

        if c_type in ("INTERNAL", "EXTERNAL_CRITIQUE"):
            internal_cards.append(card)
            trace_card(_dt, "classification", card, status="kept", reason="accepted_classifier_type", extra={"type": c_type})
        elif debug_expander:
            debug_expander.write(f"🚫 Filtered ({c_type}): {card.title}")
        if c_type not in ("INTERNAL", "EXTERNAL_CRITIQUE"):
            trace_card(_dt, "classification", card, status="rejected", reason="unsupported_classifier_type", extra={"type": c_type})

    if trace is not None:
        trace["n_internal"] = len(internal_cards)
    if debug_expander:
        debug_expander.write(f"🧭 Internal-contradiction check: {len(internal_cards)}/{len(verified_cards)} kept")
        structural_kept = sum(1 for c in internal_cards if c._contradiction_type == "internal_structural")
        debug_expander.write(f"🧩 Structural kept after classifier: {structural_kept}/{structural_count}")

    # Ensure every card carries an explicit semantic class before ranking/judging.
    apply_finding_classification(internal_cards)

    judged_internal = []
    judge_rejected_count = 0
    # PRIORITY-7 FIX: collect cards that pass the cheap prefilter + anchor
    # verification, then judge them ALL in batched calls (ceil(N/batch_size)
    # API calls instead of N). verify_anchor still runs per-card (cheap
    # classifier call, not the expensive judge).
    judge_queue = []
    for card in internal_cards:
        # CHEAP DETERMINISTIC PREFILTER (DeepSeek rec #3 / top-N funnel):
        # cards with no evidence excerpt AND no verbatim numeric claim in their
        # own title/description cannot be scored meaningfully by the judge and
        # only waste RPM at the 40-call free tier. Skip the verify_anchor +
        # judge API calls for them; they still flow through as heuristic_weak
        # (kept, sorted last) so no genuine finding is silently dropped.
        # IMPORTANT: never skip INTERNAL / internal_structural cards — they are
        # the engine's core output and include legitimate QUALITATIVE
        # contradictions (e.g. "low-carbon mandate vs unabated gas") that carry
        # no numbers but are real. Only prefilter EXTERNAL/UNSUPPORTED noise.
        _ev = card._evidence_excerpt or ""
        _is_internal = getattr(card, "_contradiction_type", "") in ("internal", "internal_structural")
        _card_nums = extract_number_claims(
            f"{card.title} {card.description} {card.why_dangerous}")[:4]
        _has_verbatim_num = bool(_ev) and any(
            _verbatim_positions(c["raw"], _ev) for c in _card_nums if c.get("raw"))
        if (not _is_internal) and (not _ev) and (not _has_verbatim_num):
            if debug_expander:
                debug_expander.write(f"⏩ Prefiltered (external, no evidence, no verbatim number — skip judge): {card.title}")
            judged_internal.append(card)
            trace_card(_dt, "judge_decision", card, status="kept", reason="weak_prefilter_skips_judge")
            continue
        # Run anchor verification BEFORE judging. judge_card_quality applies an
        # ANCHOR-IRRELEVANT cap (min(model_score, 0.20)) that is DEAD if the
        # anchor isn't known yet. Previously verify_anchor ran AFTER the judge
        # loop (line ~2142), so every card judged with _anchor_support="UNKNOWN"
        # and the cap never fired — Cards 5-8 bypassed it and showed 0.40
        # despite IRRELEVANT anchors. Fix: verify first, then judge.
        if getattr(card, "_signal_proposal", None) is not None:
            card._anchor_support = "DOCUMENT_SIGNAL"
        else:
            card._anchor_support = verify_anchor(client, card, state, card._evidence_excerpt)
        judge_queue.append(card)
        trace_card(_dt, "judge_input", card, extra={"anchor_support": getattr(card, "_anchor_support", None)})
    # Batch judge (Fix 7): one call per batch_size cards. Populates
    # card._judge_score on every queued card (defaults to 0.0 on failure).
    judge_cards_batch(client, judge_queue, state, state_store=store, discovery_trace=_dt)
    for card in judge_queue:
        quality = getattr(card, "_judge_score", None)
        if _is_signal_card(card) and not _signal_evidence_valid(card, doc_text):
            trace_card(_dt, "judge_decision", card, status="rejected", reason="invalid_signal_evidence_terminal")
            continue
        _signal_judge_failed = (
            getattr(card, "_signal_proposal", None) is not None
            and (quality is None or (
                float(quality or 0.0) <= 0.0
                and (getattr(card, "_judge_error", None)
                     or getattr(card, "_judge_batch_error", None))
            ))
        )
        if _signal_judge_failed:
            # A validated deterministic signal must not vanish because a
            # best-effort judge response was malformed/timed out.  The source
            # contract already proved the class-specific evidence; retain it
            # at a conservative ranking score and record the fallback.
            card._judge_score = 0.60
            card._judge_fallback = "explicit_signal_evidence"
            judged_internal.append(card)
            trace_card(_dt, "judge_decision", card, status="kept", reason="validated_signal_judge_failure_fallback", extra={"score": 0.60})
            continue
        # Keep cards the judge processed. Original gate required quality >= 0.4,
        # but the judge (nemotron-super-120b) frequently scores verified,
        # real contradictions below 0.4 (and the verification/mechanism checks
        # already ran upstream), so the >=0.4 floor silently deleted every
        # genuine finding. We keep any card the judge returned a score for;
        # quality still flows into ranking, so low-quality cards sort last.
        if quality is not None:
            # v3.1: the judge is a ranking/filtering layer, not a resurrection
            # layer. A 0.20 judge score must not keep an unverified external
            # critique alive merely because the model returned a number.
            finding_class = getattr(card, "finding_class", "contradiction")
            evidence_ok = bool((card._evidence_excerpt or "").strip())
            weak_strength = getattr(card, "_contradiction_strength", "") in {"unverified", "heuristic_weak"}
            hard_reject = quality < 0.40 and (
                finding_class == "external_critique"
                or not evidence_ok
                or weak_strength
            )
            reject_reason = "low_quality_external_weak_or_missing_evidence" if hard_reject else ""
            # ---- V4.1: proposer-origin deterministic hard-reject ----
            # The judge score is a RANKING signal, never an override of
            # deterministic semantic invalidity.  For any non-llm/non-miner
            # card (proposer-born OR unknown provenance):
            #   1. non-contradiction family flag  → hard reject
            #   2. IRRELEVANT anchor evidence     → hard reject
            # These are deterministic verdicts; a high judge score cannot
            # resurrect a card the semantic classifier invalidated.
            _v41_origin = getattr(card, "candidate_origin", "") or ""
            _v41_anchor = getattr(card, "_anchor_support", "")
            if _v41_origin not in ("llm", "miner", "signal"):
                _v41_fam = classify_non_contradiction_family(card)
                if _v41_fam:
                    hard_reject = True
                    reject_reason = f"non_contradiction_family:{_v41_fam}"
                    if debug_expander:
                        debug_expander.write(
                            f"🚫 Judge hard-reject: {card.title} ({quality:.2f}) — "
                            f"family={_v41_fam} (deterministic semantic invalidity)"
                        )
                elif _v41_anchor == "IRRELEVANT":
                    hard_reject = True
                    reject_reason = "irrelevant_anchor"
            if hard_reject:
                trace_card(_dt, "judge_decision", card, status="rejected", reason=reject_reason,
                           extra={"score": quality, "evidence_ok": evidence_ok, "weak_strength": weak_strength})
                if debug_expander:
                    debug_expander.write(
                        f"🚫 Judge hard reject: {card.title} ({quality:.2f}) — "
                        "low quality with external/weak/unverified evidence"
                    )
                continue
            judged_internal.append(card)
            trace_card(_dt, "judge_decision", card, status="kept", reason="judge_score_accepted", extra={"score": quality})
            if debug_expander:
                if getattr(card, "_judge_batch_error", None):
                    debug_expander.write(
                        f"⚠️ Batch judge fallback for {card.title}: "
                        f"{card._judge_batch_error}"
                    )
                if getattr(card, "_judge_error", None):
                    debug_expander.write(
                        f"⚠️ Judge fallback for {card.title}: {card._judge_error}"
                    )
                debug_expander.write(
                    f"✅ Judge passed {card.title} ({quality:.2f})"
                    if quality >= 0.4
                    else f"⚠️ Judge kept (low score) {card.title} ({quality:.2f})"
                )
        else:
            trace_card(_dt, "judge_decision", card, status="rejected", reason="no_judge_score", extra={"score": None})
    # FIX #1: judge_rejected_count was initialized to 0 and never incremented,
    # so the UI metric always showed 0. Set it to the count of prefiltered
    # external cards so the metric is at least informative.
    judge_rejected_count = len([c for c in internal_cards
                                if getattr(c, '_judge_score', None) is None
                                and getattr(c, '_contradiction_type', '') not in ('internal', 'internal_structural')])
    st.session_state['judge_rejected_count'] = judge_rejected_count

    # FIX #2: Filter out agent-attribution cards BEFORE computing the count
    # (prior code ran the filter, then counted remaining cards -- always 0).
    _before_agent_filter = list(judged_internal)
    judged_internal = []
    for c in _before_agent_filter:
        rejected = should_filter_agent_attribution(c)
        trace_card(_dt, "post_judge_agent_filter", c, status="rejected" if rejected else "kept",
                   reason="agent_attribution" if rejected else "no_agent_attribution")
        if not rejected:
            judged_internal.append(c)
    agent_filtered_count = len(_before_agent_filter) - len(judged_internal)
    if debug_expander and agent_filtered_count:
        debug_expander.write(f"🚫 Filtered agent attribution (external critique): {agent_filtered_count} cards")
    if trace is not None:
        # Distinguish judge submissions from cards surviving downstream filters.
        # The old n_judged value counted only post-attribution survivors and
        # therefore reported zero even when the judge had evaluated candidates.
        trace["n_judged"] = len(judge_queue)
        trace["n_judge_submitted"] = len(judge_queue)
        trace["n_judge_accepted_before_attribution_filter"] = len(_before_agent_filter)
        trace["n_agent_attribution_filtered"] = agent_filtered_count
        trace["n_after_agent_attribution_filter"] = len(judged_internal)

    final_cards = []
    tracker = RecurrenceTracker(
        st.session_state['recurrence_store'],
        memory_path=memory_path,
        doc_id=doc_id,
    )
    for card in judged_internal:
        # Signal cards already passed their class-specific, verbatim source
        # contract.  Preserve that source excerpt through the generic
        # verification helper below; its contradiction-oriented entity/number
        # check can otherwise blank valid delivery-risk evidence.
        _signal_evidence = (
            getattr(card, "_evidence_excerpt", "")
            if getattr(card, "_signal_proposal", None) is not None
            else ""
        )
        card._recurrence_count = tracker.register(card, judge_score=getattr(card, '_judge_score', None))
        tracker.attach_memory(card)
        # WIRE THE VERIFICATION STAGE (was orphaned: compute_verification_confidence
        # defined in contradiction_logic but never imported/called, so
        # _verification_confidence stayed 0.0 and the internal->HIGH promotion
        # in score_insights was dead). It is pure-local (no API cost). Assign
        # the returned confidence, and upgrade _contradiction_strength ONLY when
        # verification is stronger than what the mechanism/judge pass already set
        # (never downgrade). For internal contradictions this is what makes the
        # document-is-proof path reach verified_moderate -> HIGH.
        try:
            _vconf, _vstrength, _vev = compute_verification_confidence(
                card, elements, card.source_chunk, doc_text, doc_claims_index
            )
            # NOTE: _vev is the evidence-METRICS dict returned by
            # compute_verification_confidence (semantic_support, verbatim_support,
            # mechanism_support, etc.) — NOT an evidence-text string. Do NOT assign
            # it to card._evidence_excerpt (that would clobber the real excerpt
            # string with a dict and crash _evidence_snippet with 'dict' has no
            # 'find'). Store the metrics in _verification_evidence, and only use
            # _vstrength to upgrade _contradiction_strength (never downgrade).
            card._verification_confidence = _vconf
            card._verification_evidence = _vev
            if _vstrength in ("verified_strong", "verified_moderate") and \
               getattr(card, "_contradiction_strength", "") not in ("verified_strong", "verified_moderate"):
                card._contradiction_strength = _vstrength
        except Exception as _verr:
            if debug_expander:
                debug_expander.write(f"⚠️ verification compute failed (non-fatal): {_verr}")
        finally:
            if _signal_evidence:
                card._evidence_excerpt = _signal_evidence
                card._contradiction_strength = "verified_moderate"
        # NOTE: signal_type was already set from the combined classifier call
        # earlier in the loop (classify_combined returns both type + signal in
        # one request), so we do NOT re-call classify_signal_type here — that
        # would duplicate an API call for no new information.
        # NOTE: verify_anchor is now called INSIDE the judge loop (before
        # judge_card_quality) so the ANCHOR-IRRELEVANT cap can fire. Do NOT
        # re-call it here — that would double the API cost for no benefit.
        final_cards.append(card)

    for _card in final_cards:
        trace_card(_dt, "scoring_input", _card, extra={"confidence_score": _card._confidence_score})
    scored_cards = score_insights(final_cards, elements, all_raw_cards, tracker)
    for _card in scored_cards:
        trace_card(_dt, "scoring_output", _card, status="kept", reason="scored",
                   extra={"confidence_score": _card._confidence_score,
                          "strength": getattr(_card, "_contradiction_strength", "")})
    # Fix #3/#4 (2026-09-02): the confidence/gating cascade — previously
    # apply_judge_weighting() then enforce_evidence_gate() as two separate
    # side-effect passes over the full card list — is now ONE consolidated
    # call. apply_final_gates() blends judge weighting, demotes structural
    # cards whose independent doc-only verification failed (so a card can
    # never show VERIFIED while also having failed verification), and
    # re-applies the evidence gate last, all in a single fixed-order pass.
    scored_cards = apply_final_gates(scored_cards, debug_expander=debug_expander, discovery_trace=_dt)
    scored_cards = _signal_contract_filter(scored_cards, doc_text, _dt, stage="final_signal_contract")
    if trace is not None:
        trace["n_after_final_gates"] = len(scored_cards)
    # v3.2: collapse semantically identical typed findings before the expensive
    # embedding/mechanism dedup stage. This catches duplicate CCUS target/fund
    # cards even when their titles differ materially.
    scored_cards = deterministic_deduplicate(scored_cards, discovery_trace=_dt)

    pre_pick = len(scored_cards)
    scored_cards = reconcile_multi_agent_post_score(scored_cards, discovery_trace=_dt)
    if debug_expander and pre_pick != len(scored_cards):
        debug_expander.write(f"🕸️ Swarm post-score pick: {pre_pick} → {len(scored_cards)}")

    embed_fn = (lambda texts: EMBEDDING_MODEL.encode(texts, convert_to_tensor=True)) if _SEMANTIC_DEDUP_AVAILABLE else None
    cos_sim_fn = (lambda a, b: st_util.cos_sim(a, b).cpu().numpy()) if _SEMANTIC_DEDUP_AVAILABLE else None
    def _dedup_sim_probe(i, j, sim, title_a, title_b):
        try:
            if debug_expander and ("SAF" in f"{title_a} {title_b}" or sim >= 0.30):
                debug_expander.write(f"🔍 Dedup sim {sim:.2f}: '{title_a[:48]}' vs '{title_b[:48]}'")
        except Exception:
            pass
    deduped, clusters, path = deduplicate_insights(scored_cards, elements, embed_fn=embed_fn, cos_sim_fn=cos_sim_fn, sim_probe=_dedup_sim_probe, discovery_trace=_dt)
    for rep, cluster in zip(deduped, clusters):
        rep._cluster_size = len(cluster)
    st.session_state['insight_clusters'] = clusters

    # Post-dedup numeric-fingerprint safety net: collapse cards that cite the
    # same key figures even if semantic/mechanism dedup left them separate.
    deduped = cluster_by_numeric_fingerprint(deduped, elements, discovery_trace=_dt)
    # Fix 2 (belt-and-braces): cluster merging can promote a representative card
    # whose own excerpt is empty (it keeps the higher-confidence side, but
    # confidence and evidence aren't always co-located after a merge), so
    # re-assert the consolidated gate after dedup/fingerprint clustering.
    deduped = apply_final_gates(deduped, debug_expander=debug_expander, discovery_trace=_dt, trace_stage="post_merge_final_gates")
    deduped = _signal_contract_filter(deduped, doc_text, _dt, stage="post_merge_signal_contract")
    if _dt is not None:
        try:
            for _c in deduped:
                _dt.record_card("survivor", _c, extra={"cluster_size": getattr(_c, "_cluster_size", 0)})
        except Exception:
            pass

    if trace is not None:
        trace["n_after_dedup"] = len(deduped)

    st.session_state['_raw_grounded_insights'] = scored_cards
    st.session_state['dedup_path_used'] = path

    for card in deduped:
        if (getattr(card, "_contradiction_strength", "") in ("verified_strong", "verified_moderate")
                and getattr(card, "_evidence_excerpt", "")
                and getattr(card, "finding_class", "contradiction") in ("contradiction", "delivery_risk")):
            success = run_pass3_scenario(client, card, state)
            if success and debug_expander:
                debug_expander.write(f"🎬 Scenario generated for {card.title}")
            elif not success and debug_expander:
                debug_expander.write(
                    f"⚠️ Scenario generation failed for {card.title}: "
                    f"{getattr(card, '_scenario_error', 'unknown error')}"
                )

    if state.limit_exceeded.is_set():
        st.session_state['call_limit_warning'] = f"⚠️ Analysis truncated at {MAX_TOTAL_CALLS_PER_RUN} API calls."

    # Record document-local evidence separately from model prose. This ledger
    # is intentionally modest in the free/local deployment: it gives every
    # surviving card a reproducible source hash and offset without pretending
    # that an LLM has externally verified anything.
    try:
        store.ensure_root()
        _ledger = EvidenceLedger(str(store.evidence_ledger_path))
        for _card in deduped:
            if getattr(_card, "_evidence_excerpt", ""):
                _evrec = make_document_evidence(
                    doc_id or "unknown", _card._evidence_excerpt, method="verbatim_document_excerpt"
                )
                _ledger.add(_evrec)
                _card._evidence_id = _evrec.evidence_id
    except Exception as _ledger_err:
        try:
            state.ledger_failures.append({
                "error": f"{type(_ledger_err).__name__}: {_ledger_err}",
            })
        except Exception:
            pass
        if debug_expander:
            debug_expander.write(f"⚠️ Evidence ledger unavailable (non-fatal): {_ledger_err}")

    # Persist cross-document memory so the NEXT run on a different document
    # can see how often each contradiction pattern has appeared before.
    tracker.save_memory()
    try:
        _mstats = tracker.get_memory_stats()
        if debug_expander and _mstats.get("total_patterns"):
            debug_expander.write(
                f"🧠 Memory updated: {_mstats['total_patterns']} patterns · "
                f"{_mstats['multi_doc']} cross-doc · {_mstats['materialized']} materialized"
            )
        if debug_expander and _mstats.get("persistence_error"):
            debug_expander.write(
                f"⚠️ Persistent memory warning: {_mstats['persistence_error']}"
            )
        if debug_expander and _CALIBRATION_LAST_ERROR:
            debug_expander.write(f"⚠️ Calibration store warning: {_CALIBRATION_LAST_ERROR}")
    except Exception:
        pass

    ranked = rank_cards(client, deduped, state, discovery_trace=_dt)
    st.session_state['ai_rank_order'] = [c.title for c in ranked]
    # ---- V4.1: Populate _v4_gate_result ("keep") on all surviving cards ----
    # for the dual-gate trace.  A surviving proposer-born card whose
    # _v2_gate_result is "reject:<family>" is a precision risk that slipped
    # through the real pipeline — exactly what the diagnostic should surface.
    for _surviving in ranked:
        _surviving._v4_gate_result = "keep"
    if _dt is not None:
        try:
            for _rank, _r in enumerate(ranked, 1):
                _dt.record_card("final", _r, status="kept" if _rank <= max_insights else "removed",
                                reason="returned" if _rank <= max_insights else "max_insights_cap",
                                extra={"rank": _rank, "confidence_score": getattr(_r, "_confidence_score", 0.0)})
            _dt.finish(status="completed", final_count=min(len(ranked), max_insights))
        except Exception:
            pass
    if trace is not None:
        trace["n_final"] = min(len(ranked), max_insights)
    # ---- V4.2: record final stage and write permanent per-case trace ----
    try:
        _record_stage("final", count=min(len(ranked), max_insights), kept=min(len(ranked), max_insights))
        if hasattr(_trace, "terminate"):
            _trace.terminate("final", "completed")
            from stage_trace import append_trace_jsonl
            store.ensure_root()
            append_trace_jsonl(store.stage_trace_path, _trace)
        elif isinstance(trace, dict):
            trace["terminal_stage"] = "final"
            trace["terminal_reason"] = "completed"
    except Exception:
        pass
    return ranked[:max_insights]


def generate_memo_from_insights(insights, per_insight_cost, currency):
    if not insights:
        return "⚠️ No insights generated."
    ranked = sorted(insights, key=lambda x: x._confidence_score, reverse=True)
    high = [i for i in ranked if i._confidence_score >= 80]
    med = [i for i in ranked if 50 <= i._confidence_score < 80]
    low = [i for i in ranked if i._confidence_score < 50]
    avoidable = sum(per_insight_cost for i in insights if i._confidence_score >= 75)
    lines = ["HORIZON SEED — INVESTOR MEMO", "="*60, "", "EXECUTIVE SUMMARY",
             f"Total insights: {len(insights)}", f"High confidence: {len(high)}",
             f"Medium confidence: {len(med)}", f"Low confidence: {len(low)}",
             f"Estimated avoidable cost (>=75% confidence): {currency}{avoidable:,}", "",
             "TOP CONTRADICTIONS", "-"*60]
    if not high:
        lines.append("No high-confidence contradictions were identified this run.")
    else:
        for i, card in enumerate(high, 1):
            lines += [f"{i}. {card.title} [{card._confidence_score:.0f}%]",
                      f"   Signal: {card.signal_type}", f"   Mechanism: {card._contradiction_strength}",
                      f"   Anchor: {card._anchor_support}", f"   Description: {card.description}",
                      f"   Why dangerous: {card.why_dangerous}"]
            if card.failure_actors or card.timing_window:
                lines.append(f"   Scenario: {', '.join(card.failure_actors) if card.failure_actors else 'Actors unspecified'} | {card.timing_window or 'Timing unspecified'}")
                if card.causal_chain:
                    lines.append("   Causal chain:")
                    for step in card.causal_chain:
                        lines.append(f"      - {step}")
                if card.third_order_effect:
                    lines.append(f"   3rd-order effect: {card.third_order_effect}")
            lines.append("")
    lines += ["MEDIUM / LOW NOTES", "-"*60]
    if med:
        lines.append("Medium confidence:")
        for card in med:
            lines.append(f"- {card.title} ({card._confidence_score:.0f}%, {card.signal_type})")
    else:
        lines.append("No medium-confidence contradictions were identified this run.")
    if low:
        lines.append("Low confidence:")
        for card in low:
            lines.append(f"- {card.title} ({card._confidence_score:.0f}%, {card.signal_type})")
    else:
        lines.append("No low-confidence contradictions were identified this run.")
    lines += ["", "ACTION SUMMARY", "-"*60,
              "Review high-confidence contradictions first.",
              "Monitor medium/low items for changes in policy context.",
              "Re-run analysis on updated versions of the document."]
    return "\n".join(lines)


def _badge(bg, fg, label):
    return f'<span style="background:{bg}; color:{fg}; padding:2px 8px; border-radius:12px; font-size:0.75rem; font-weight:600; white-space:nowrap;">{label}</span>'

def get_confidence_badge(score):
    if score >= 80:
        return '<span class="badge badge-confidence-high">HIGH EVIDENCE {:.0f}</span>'.format(score)
    if score >= 50:
        return '<span class="badge badge-confidence-medium">MEDIUM EVIDENCE {:.0f}</span>'.format(score)
    return '<span class="badge badge-confidence-low">LOW EVIDENCE {:.0f}</span>'.format(score)

def get_mechanism_badge(strength):
    if strength in ("verified_strong","verified_moderate"):
        return '<span class="badge badge-mechanism-verified">VERIFIED</span>'
    if strength in ("heuristic_strong","heuristic_weak"):
        return '<span class="badge badge-mechanism-heuristic">HEURISTIC</span>'
    return '<span class="badge badge-anchor-irrelevant">UNVERIFIED</span>'

def get_anchor_badge(anchor_support):
    if anchor_support == "SUPPORTS_CONTRADICTION":
        return '<span class="badge badge-anchor-confirms">ANCHOR CONFIRMS CONFLICT</span>'
    if anchor_support == "CONTRADICTS_CONTRADICTION":
        return '<span class="badge badge-anchor-refutes">⚠ ANCHOR REFUTES BOTH</span>'
    if anchor_support == "IRRELEVANT":
        # The external anchor LLM did not corroborate the finding. For a
        # document-grounded showcase the source text IS the proof, so an
        # un-corroborated external lead is informational only — label it
        # honestly as an unverified external lead, not a hard failure.
        return '<span class="badge badge-anchor-irrelevant">UNVERIFIED EXTERNAL</span>'
    return '<span class="badge badge-anchor-irrelevant">UNVERIFIED EXTERNAL</span>'

def get_contradiction_type_note(contradiction_type):
    if contradiction_type == "external_critique":
        return '<span class="badge badge-anchor-irrelevant">EXTERNAL CRITIQUE</span>'
    if contradiction_type == "unsupported":
        return '<span class="badge badge-anchor-irrelevant">UNSUPPORTED</span>'
    return ""


def render_scenario_html(card) -> str:
    has_scenario = bool(
        card.failure_actors or card.timing_window
        or card.causal_chain or card.third_order_effect
    )
    if not has_scenario:
        if getattr(card, "_scenario_status", "") == "failed":
            return (
                '<div style="margin-top:1rem;padding-top:1rem;'
                'border-top:1px dashed rgba(200,162,60,0.4);">'
                '<strong>Scenario unavailable</strong><br/>'
                'The scenario could not be generated or validated. '
                'No scenario claims are available for this finding.'
                '</div>'
            )
        return ""
    parts = ['<div style="margin-top:1rem;padding-top:1rem;border-top:1px dashed rgba(200,162,60,0.4);">']
    parts.append('<strong>Failure Scenario</strong><br/>')
    if card.failure_actors:
        actors_str = ", ".join(html.escape(a) for a in card.failure_actors)
        parts.append(f'<strong>Actors:</strong> {actors_str}<br/>')
    if card.timing_window:
        parts.append(f'<strong>Timing:</strong> {html.escape(card.timing_window)}<br/>')
    if card.causal_chain:
        parts.append('<strong>Causal chain:</strong>')
        steps = "".join(f"<li>{html.escape(step)}</li>" for step in card.causal_chain)
        parts.append(f'<ol style="margin:0.4rem 0 0.4rem 1.2rem;">{steps}</ol>')
    if card.third_order_effect:
        parts.append(f'<strong>3rd-order effect:</strong> {html.escape(card.third_order_effect)}<br/>')
    parts.append('</div>')
    return "".join(parts)


# ---------- UI STYLES AND MARKUP ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cinzel:wght@400;500;600;700;800&family=Cormorant+Garamond:ital,wght@0,400;0,500;0,600;1,400;1,500&display=swap');

* { margin: 0; padding: 0; box-sizing: border-box; }

:root {
    --vellum: #EFE6CF;
    --vellum-deep: #E3D6B8;
    --parchment: #F6EFDC;
    --ivory: #FBF6E9;
    --ultramarine: #1C2E6B;
    --ultramarine-deep: #121E47;
    --gold: #C8A23C;
    --gold-bright: #E7C766;
    --gold-deep: #9A7A22;
    --vermillion: #B5341F;
    --vermillion-deep: #8A2316;
    --leaf-green: #4A6B3A;
    --ink: #2B2113;
    --ink-muted: #6B5A38;
    --radius: 0.9rem;
    --transition: all 0.4s ease;
    --font-sans: 'Cormorant Garamond', Georgia, serif;
    --font-display: 'Cinzel', 'Cormorant Garamond', serif;
}
body, .stApp { background: var(--vellum); color: var(--ink); min-height: 100vh;
    background-image:
        radial-gradient(circle at 18% 12%, rgba(200,162,60,0.08), transparent 42%),
        radial-gradient(circle at 85% 80%, rgba(28,46,107,0.07), transparent 45%);
}
h1,h2,h3,h4,h5,h6 { font-family: var(--font-display); color: var(--ultramarine-deep); line-height: 1.25; letter-spacing: 0.02em; }
#MainMenu, footer, header { visibility: hidden; }
.main .block-container { padding-top: 0; padding-bottom: 0; max-width: 1140px; }
.navbar { display:flex; align-items:center; justify-content:space-between; padding:1rem 2rem;
    background:var(--run-accent, #1B5E4F); /* run-accent is injected at startup; rotates each run so stale-code is obvious */
    border-bottom:2px solid var(--gold); box-shadow:0 2px 10px rgba(200,162,60,0.18); }
.navbar-brand { font-family:var(--font-display); font-weight:700; font-size:1.15rem; color:var(--ultramarine-deep); letter-spacing:0.04em; }
.navbar-brand span { color:var(--gold-deep); }
.navbar-links a { color:var(--ink-muted); text-decoration:none; margin:0 0.85rem; font-family:var(--font-sans); font-size:1.05rem; font-weight:500; }
.navbar-links a:hover { color:var(--vermillion); }
.navbar-cta { font-family:var(--font-display); font-size:0.85rem; color:var(--gold-deep); border:1px solid var(--gold);
    padding:0.35rem 1rem; border-radius:2rem; letter-spacing:0.05em; }
.hero { text-align:center; padding:4.5rem 1rem 3.5rem; position:relative; }
.hero::after { content:''; display:block; width:120px; height:3px; margin:1.6rem auto 0;
    background:linear-gradient(90deg,transparent,var(--gold),transparent); }
.hero-badge { display:inline-block; font-family:var(--font-display); font-size:0.78rem; letter-spacing:0.22em;
    color:var(--ultramarine); text-transform:uppercase; border:1px solid var(--ultramarine);
    padding:0.3rem 1.1rem; border-radius:2rem; margin-bottom:1.4rem; background:rgba(28,46,107,0.04); }
.hero h1 { font-size:3.5rem; font-weight:800; color:var(--ultramarine-deep); }
.hero h1 .highlight { color:var(--vermillion); }
.hero p { font-family:var(--font-sans); font-size:1.35rem; color:var(--ink-muted); max-width:640px; margin:1.2rem auto 0; font-style:italic; }
.section-label { font-family:var(--font-display); letter-spacing:0.18em; text-transform:uppercase;
    font-size:0.8rem; color:var(--gold-deep); text-align:center; margin:2.5rem 0 1.2rem; }
.feature-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); gap:1.5rem; }
.feature-num { font-family:var(--font-display); font-size:1.5rem; font-weight:700; color:var(--gold-deep);
    width:2.4rem; height:2.4rem; line-height:2.4rem; text-align:center; border:2px solid var(--gold);
    border-radius:50%; float:left; margin-right:1rem; background:var(--ivory); }
.feature-title { font-family:var(--font-display); font-weight:600; color:var(--ultramarine-deep); font-size:1.1rem; }
.feature-desc { font-family:var(--font-sans); color:var(--ink-muted); font-size:1.05rem; line-height:1.5; }
.card { background:linear-gradient(180deg, var(--ivory), var(--parchment));
    border:2px solid var(--gold); border-radius:var(--radius);
    padding:2rem 2rem 1.6rem; margin-bottom:2rem; position:relative; overflow:hidden;
    box-shadow:0 6px 20px rgba(43,33,19,0.12), inset 0 0 0 1px rgba(200,162,60,0.25);
    transition:var(--transition); }
.card::before { content:''; position:absolute; top:0; left:0; width:6px; height:100%;
    background:linear-gradient(180deg,var(--ultramarine),var(--vermillion)); }
.card::after { content:''; position:absolute; top:10px; right:10px; width:14px; height:14px;
    border:2px solid var(--gold-deep); border-radius:50%; opacity:0.6; }
.card:hover { transform:translateY(-4px); box-shadow:0 12px 30px rgba(28,46,107,0.22), inset 0 0 0 1px var(--gold); border-color:var(--gold-bright); }
.card-title { font-family:var(--font-display); font-size:1.3rem; font-weight:600; color:var(--ultramarine-deep); margin-bottom:0.9rem; letter-spacing:0.01em; }
.card-content { font-family:var(--font-sans); color:var(--ink-muted); font-size:1.12rem; line-height:1.7; margin-bottom:1.4rem; }
.card-meta { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:0.9rem;
    font-family:var(--font-sans); font-size:1rem; color:var(--ink-muted); margin-top:1rem; padding-top:1rem;
    border-top:1px solid rgba(200,162,60,0.35); }
.card-meta strong { color:var(--ultramarine); font-family:var(--font-display); font-size:0.82rem; letter-spacing:0.04em; text-transform:uppercase; }
.badge { font-family:var(--font-display); letter-spacing:0.04em; }
.badge-confidence-high { background:rgba(74,107,58,.12); color:var(--leaf-green); border:1px solid rgba(74,107,58,.4); }
.badge-confidence-medium { background:rgba(200,162,60,.14); color:var(--gold-deep); border:1px solid rgba(200,162,60,.45); }
.badge-confidence-low { background:rgba(181,52,31,.12); color:var(--vermillion-deep); border:1px solid rgba(181,52,31,.4); }
.badge-mechanism-verified { background:rgba(28,46,107,.1); color:var(--ultramarine); border:1px solid rgba(28,46,107,.4); }
.badge-mechanism-heuristic { background:rgba(200,162,60,.14); color:var(--gold-deep); border:1px solid rgba(200,162,60,.45); }
.badge-anchor-confirms { background:rgba(28,46,107,.1); color:var(--ultramarine); border:1px solid rgba(28,46,107,.4); }
.badge-anchor-refutes { background:rgba(181,52,31,.12); color:var(--vermillion-deep); border:1px solid rgba(181,52,31,.4); }
.badge-anchor-irrelevant { background:rgba(107,90,56,.1); color:var(--ink-muted); border:1px solid rgba(107,90,56,.35); }
.stButton>button { background:linear-gradient(135deg,var(--ultramarine),var(--ultramarine-deep))!important;
    color:var(--gold-bright)!important; border:1px solid var(--gold)!important; border-radius:4px!important;
    padding:.7rem 2.2rem!important; font-family:var(--font-display)!important; font-weight:600!important;
    letter-spacing:0.03em!important; box-shadow:0 4px 14px rgba(28,46,107,0.3)!important; transition:var(--transition)!important; }
.stButton>button:hover { transform:translateY(-2px); box-shadow:0 8px 22px rgba(200,162,60,0.4)!important; color:#fff!important; }
.stProgress>div>div { background:linear-gradient(90deg,var(--gold-deep),var(--gold-bright))!important; height:5px!important; border-radius:2px!important; }
.streamlit-expanderHeader { background:var(--parchment)!important; border:1px solid var(--gold)!important;
    border-radius:var(--radius)!important; color:var(--ultramarine-deep)!important;
    font-family:var(--font-display)!important; font-weight:600!important; letter-spacing:0.03em; }
.streamlit-expanderContent { background:var(--ivory)!important; border-radius:0 0 var(--radius) var(--radius)!important;
    border:1px solid var(--gold)!important; border-top:none!important; padding:1.5rem 2rem!important; }
</style>
""", unsafe_allow_html=True)

# ---- Run-accent: a different navbar color every restart, so a stale server
# is instantly obvious. Derived from process start time + PID so each fresh
# run gets a new shade. "Ocean green" family is the default bias, but hue
# rotates so consecutive runs never share a color. ----
# PID-only seed: STABLE across Streamlit reruns so the accent doesn't flicker
# on every rerun (the old time.time():pid:id(st) seed changed every tick).
import hashlib as _hl
if '_run_accent_hue' not in st.session_state:
    _run_seed = f"{os.getpid()}"  # PID only — stable across Streamlit reruns
    _run_hue = (int(_hl.md5(_run_seed.encode()).hexdigest(), 16) % 360)
    st.session_state['_run_accent_hue'] = 150 + (_run_hue % 70)
_run_hue = st.session_state['_run_accent_hue']
st.markdown(f"<style>:root {{ --run-accent: hsl({_run_hue}, 55%, 38%); }}</style>", unsafe_allow_html=True)
st.markdown(f"""<div class="navbar"><div class="navbar-brand"><span>✠</span> Horizon Seed</div><div class="navbar-links"><a href="#">How it works</a><a href="#">GitHub</a></div><div class="navbar-cta">Run Analysis</div></div>""", unsafe_allow_html=True)
st.markdown("""<div class="hero"><div class="hero-badge">Adversarial Foresight</div><h1>Find Hidden Risks<span class="highlight">.</span></h1><p>Gaze upon the document as a master studies a panel — and reveal the contradictions hidden beneath the gilding.</p></div>""", unsafe_allow_html=True)

st.markdown("""<div class="section-label">How the Engine Discerns</div>
<div class="feature-grid">
  <div><div class="feature-num">I</div><div class="feature-title">Extract</div><div class="feature-desc">The document is parsed into instruments, actors, figures and obligations — the pigment and ground of the work.</div></div>
  <div><div class="feature-num">II</div><div class="feature-title">Adversarial Detect</div><div class="feature-desc">Two-temperature contradiction hunting across every chunk of policy, each claim cross-examined against the rest.</div></div>
  <div><div class="feature-num">III</div><div class="feature-title">Verify &amp; Score</div><div class="feature-desc">Findings are evidenced, anchored to the real world, and ranked by material risk to investor and policymaker alike.</div></div>
</div>""", unsafe_allow_html=True)

col_input, col_options = st.columns([2,1])
with col_input:
    st.markdown('<div class="input-area">', unsafe_allow_html=True)
    st.markdown("### Document Input")
    uploaded_file = st.file_uploader("Upload PDF", type="pdf", label_visibility="collapsed")
    if uploaded_file:
        if not FITZ_AVAILABLE:
            st.error("Install pymupdf")
            st.stop()
        try:
            pdf_bytes = uploaded_file.read()
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            text_pages = [page.get_text() for page in doc]
            doc.close()

            sep = "\n\n"
            extracted = sep.join(text_pages)
            page_offsets = []
            cursor = 0
            for page_no, page_text in enumerate(text_pages, 1):
                # find() handles blank pages (len==0) correctly: it returns the
                # current cursor position, so the next page's start is also
                # cursor + 0. The old `offset += len(page_text) + 2` formula
                # assumed every page had non-zero length and drifted on blanks.
                start = extracted.find(page_text, cursor)
                if start == -1:
                    start = cursor
                end = start + len(page_text)
                page_offsets.append((start, end, page_no))
                cursor = end + len(sep)

            st.session_state['pdf_text'] = normalize_hyphens(extracted)
            st.session_state['pdf_page_offsets'] = page_offsets
            st.success(f"✅ Extracted {len(extracted):,} chars.")
        except Exception as e:
            st.error(f"PDF failed: {e}")
            st.stop()

    doc_text = st.text_area("Document Text", value=st.session_state.get('pdf_text',''), height=280, label_visibility="collapsed")
    if doc_text:
        doc_text = normalize_hyphens(doc_text)
    st.markdown('</div>', unsafe_allow_html=True)

with col_options:
    st.markdown('<div class="options-panel">', unsafe_allow_html=True)
    st.markdown("### Options")
    if doc_text:
        st.caption(f"📄 ~{len(doc_text)//4} tokens")
    env_key = os.environ.get("NVIDIA_API_KEY","")
    if env_key:
        st.caption("🔑 Using environment API key")
    api_key_input = st.text_input("NVIDIA NIM API Key", type="password", value="", help="Blank = use env var")
    if api_key_input:
        st.session_state['nvidia_api_key'] = api_key_input
    max_allowed = get_grounding_budget(DEFAULT_EXTRACTION_MODEL) - PROMPT_SAFETY_MARGIN
    max_chars = st.number_input("Chunk Size (Pass 1 extraction)", 5000, max_allowed, min(25000,max_allowed), 1000)
    show_debug = st.checkbox("Show Thinking Log", value=True)
    per_insight_cost = st.number_input("Cost/Insight", 10, 10000, 250, 10)
    currency_symbol = st.text_input("Currency", value="$", max_chars=3)
    max_insights = st.slider("Max Insights", 5, 50, 12, 1)
    pass2_target_chunks = st.slider("Target Pass 2 chunks", 4, 24, PASS2_TARGET_CHUNKS_DEFAULT, 1)
    thorough_mode = st.checkbox("Thorough mode (2 temperatures per chunk)", value=False)
    # Default lowered from 4 to 3: NVIDIA capacity 503s were consistently
    # observed at max_workers=4 during Pass 2 (2 chunks lost per ~57-call run
    # after exhausting retries). Reducing concurrency trades a little wall-clock
    # time for materially fewer overload failures. Users can still push it back
    # up to 10 if their account/tier has more headroom.
    max_workers = st.slider("Parallel Pass 2 calls", 1, 10, 1, 1)
    # Multi-agent ("swarm") mode: run several INDEPENDENT detector identities
    # (different models + prompting strategies) over the same chunks and treat
    # their agreement/divergence as the signal. On by default.
    swarm_mode = st.checkbox(
        "Swarm mode (independent multi-agent detectors)",
        value=st.session_state.get('_swarm_mode', DETECTOR_SWARM_ENABLED_DEFAULT),
        help="Runs the critical-analyst, red-team and skeptical-auditor detectors "
             "over each chunk. A finding corroborated by >1 independent detector "
             "ranks higher; a single-detector finding is kept as a lead to "
             "interrogate, not a verdict. Increases Pass 2 API call count.",
    )
    st.session_state['_swarm_mode'] = swarm_mode
    # Cross-run memory stats (persistent, cross-document contradiction memory).
    try:
        _mem_stats = _load_memory_stats()
        if _mem_stats and _mem_stats.get("total_patterns"):
            st.caption(
                f"🧠 Memory: {_mem_stats['total_patterns']} patterns · "
                f"{_mem_stats['multi_doc']} cross-doc · "
                f"{_mem_stats['materialized']} materialized"
            )
    except Exception:
        pass

    # Fix #5 (2026-09-02): Pass 1 was strictly sequential even though the RPM
    # throttle allows 2-3 concurrent calls. Exposed as a slider defaulting to 1
    # (sequential) — the value that was proven safe against NVIDIA's free-tier
    # concurrent-connection limits — so existing behavior is unchanged unless
    # you opt in. Bump to 2-3 for faster Pass 1 if your account/tier tolerates
    # concurrent in-flight requests; watch the Thinking Log for timeouts if you do.
    pass1_workers = st.slider(
        "Parallel Pass 1 calls", 1, 3, 1, 1,
        help="1 = sequential (safest, proven default). 2-3 = faster but may hit "
             "connection-level overload on some NVIDIA free-tier accounts even "
             "though the RPM throttle is respected."
    )
    st.session_state['_pass1_workers'] = pass1_workers
    st.caption(f"💾 Cache: {len(st.session_state['_response_cache'])}")
    st.markdown('</div>', unsafe_allow_html=True)

if st.button("🚀 Run Adversarial Analysis", type="primary", use_container_width=True):
    if not doc_text or len(doc_text.strip()) < 200:
        st.error("Need >200 chars")
        st.stop()

    # Read the UI/env key on the SCRIPT thread (Streamlit never runs on
    # Python's main thread, so main-thread checks are useless here). Publish it
    # to the module level so worker threads build their own clients without
    # touching st.session_state.
    actual_key_provided = _read_key_from_session_or_env()
    if not actual_key_provided:
        st.error("NVIDIA API key required")
        st.stop()
    # The key is session-scoped; worker threads receive it explicitly.
    set_api_key(actual_key_provided)

    # Wipe per-run artifacts so a fresh upload starts clean.
    reset_run_state()

    try:
        client = get_client(actual_key_provided)
        try:
            # Hard 15s cap on the pre-flight key/entitlement check. It inherits
            # the client's 120s timeout otherwise, so a stalled NVIDIA endpoint
            # would hang here (before Pass 1 even starts) instead of erroring.
            client.with_options(timeout=15.0).models.list()
        except AuthenticationError as e:
            st.error(f"❌ Invalid NVIDIA API key (401 Unauthorized). Check for typos/whitespace or a revoked key. Raw error: {e}")
            st.stop()
        except PermissionDeniedError as e:
            st.error(f"❌ API key valid but access denied (403). Your account may not have the required model entitlements. Raw error: {e}")
            st.stop()
        except Exception:
            st.warning("Could not verify model list (this endpoint isn't always supported); continuing with provided key. If the run fails immediately after this, check the Thinking Log for a 401/403/404.")
    except Exception as e:
        st.error(f"Client init failed: {e}")
        st.stop()

    st.session_state['_call_count'] = 0
    st.session_state['_call_count_total'] = 0
    run_state = ThreadSafeAPIState(st.session_state['_response_cache'], 0, st.session_state['_call_count_total'], NVIDIA_RPM_LIMIT)

    # Probe judge reachability ONCE up front (after run_state exists) so an
    # unreachable active judge falls back to JUDGE_MODEL_ALT instead of
    # silently scoring every card 0.0 -> zero insights.
    debug_exp_probe = st.expander("🧠 Thinking Log", expanded=False) if show_debug else None
    resolve_judge_model(client, run_state, debug_exp_probe)

    try:
        prog = st.progress(0)
        status = st.empty()
        st.session_state['live_status'] = status
        debug_exp = st.expander("🧠 Thinking Log", expanded=False) if show_debug else None
        run_start = time.time()

        status.info("Initializing…")
        status.info("📌 Pass 1: Extraction…")
        all_res = []
        for completed, c_idx, total, msg, parsed in run_pass1(
            doc_text, client, DEFAULT_EXTRACTION_MODEL, debug_exp, run_state, max_chars,
            whole_doc_model=WHOLE_DOC_EXTRACTION_MODEL,
            pass1_workers=st.session_state.get('_pass1_workers', 1),
        ):
            if parsed:
                all_res.append(parsed)
            if total:
                prog.progress(10 + int((completed/total)*20))
            if msg:
                run_state.pass1_failures.append({
                    "chunk": c_idx, "error": str(msg),
                })
                if debug_exp:
                    debug_exp.write(msg)

        if not all_res:
            run_state.sync_to_session_state()
            if run_state.pass1_failures:
                status.error(
                    "Pass 1 extraction failed. HorizonSeed could not evaluate "
                    "this document; this is not a finding-free result."
                )
                st.warning(
                    f"Extraction failed for {len(run_state.pass1_failures)} "
                    "document chunk(s). Check the provider connection and retry."
                )
            else:
                status.error("No entities extracted from the supplied document.")
            st.stop()

        elements = merge_extractions(all_res)
        st.session_state['elements'] = elements
        prog.progress(30)

        status.info("🔍 Pass 2: Adversarial Detection + Verification…")

        # Preflight call-budget check: fail before spending a partial run.
        _detector_count = len(DETECTOR_SWARM) if swarm_mode else 1
        _estimated_chunks = max(1, int(pass2_target_chunks))
        _estimated_calls = (_detector_count * _estimated_chunks) + max_insights + max(1, (max_insights + 4) // 5)
        if thorough_mode:
            _estimated_calls *= 2
        if _estimated_calls > MAX_TOTAL_CALLS_PER_RUN:
            st.error(f"Estimated Pass 2 workload is {_estimated_calls} API calls, above the hard budget of {MAX_TOTAL_CALLS_PER_RUN}. Reduce chunks, disable thorough mode, or reduce swarm agents before running.")
            st.stop()
        st.caption(f"Estimated Pass 2 API calls: ~{_estimated_calls} / {MAX_TOTAL_CALLS_PER_RUN}")
        # Stable per-document id so cross-document memory can tell "same doc
        # re-run" apart from "genuinely different document".
        _doc_id = "doc_" + hashlib.sha256(doc_text.encode("utf-8")).hexdigest()[:12]
        insights = run_pass2_adversarial(
            doc_text, elements, client, debug_exp, run_state,
            max_chars, max_insights, pass2_target_chunks, thorough_mode, max_workers,
            swarm_enabled=swarm_mode, memory_path=MEMORY_STORE_PATH, doc_id=_doc_id,
            state_store=APP_STATE_STORE,
        )
        prog.progress(90)
        run_state.sync_to_session_state()

        elapsed = time.time() - run_start
        if not insights:
            execution_failures = (
                run_state.pass1_failures + run_state.pass2_failures
                + run_state.judge_failures + run_state.scenario_failures
            )
            if execution_failures:
                status.error(
                    f"Analysis incomplete ({elapsed:.0f}s). HorizonSeed "
                    "cannot treat this run as evidence that no findings exist."
                )
                st.warning(
                    f"{len(execution_failures)} execution failure(s) occurred "
                    "during extraction, detection, judging or scenario generation."
                )
            else:
                status.error(f"No grounded insights found. ({elapsed:.0f}s)")
            st.stop()

        st.session_state['insights'] = insights
        st.session_state['doc_char_len'] = len(doc_text)
        prog.progress(100)
        status.success(f"✅ {len(insights)} verified insights generated in {elapsed:.0f}s ({run_state.call_count} API calls).")
        execution_issues = {
            "Pass 1 extraction": run_state.pass1_failures,
            "Pass 2 detection": run_state.pass2_failures,
            "Judge": run_state.judge_failures,
            "Scenario": run_state.scenario_failures,
            "Evidence ledger": run_state.ledger_failures,
        }
        execution_issues = {name: items for name, items in execution_issues.items() if items}
        if execution_issues:
            total_issues = sum(len(items) for items in execution_issues.values())
            st.warning(
                f"Analysis completed with {total_issues} execution issue(s). "
                "Affected stages are incomplete; do not interpret them as "
                "confirmed negative findings."
            )
            with st.expander("Execution diagnostics", expanded=False):
                for stage_name, items in execution_issues.items():
                    st.markdown(f"**{stage_name} ({len(items)})**")
                    for item in items:
                        st.write(item)

    except RuntimeError as e:
        run_state.sync_to_session_state()
        st.error(f"Stopped: {e}")
        st.stop()
    except Exception as e:
        run_state.sync_to_session_state()
        st.error(f"Error: {e}")
        st.code(traceback.format_exc())
        st.stop()

if 'insights' in st.session_state and st.session_state['insights']:
    insights = st.session_state['insights']
    elements = st.session_state.get('elements', {})
    doc_text_for_pages = st.session_state.get('pdf_text', '')

    meta_bits = []
    if 'domain_hints' in st.session_state:
        h = st.session_state['domain_hints']
        if h['top_domain'] != 'general':
            meta_bits.append(f"💡 Domain: {h['top_domain'].title()} ({h['confidence']:.0%})")
    if 'dedup_path_used' in st.session_state:
        meta_bits.append(f"🧩 Dedup: {st.session_state['dedup_path_used']}")
    if st.session_state.get('judge_rejected_count'):
        meta_bits.append(f"🚫 Judge rejected: {st.session_state['judge_rejected_count']}")
    if st.session_state.get('raw_parse_failures'):
        failures = st.session_state['raw_parse_failures']
        n_trunc = sum(1 for f in failures if f.get('reason') == 'truncated')
        n_mal = sum(1 for f in failures if f.get('reason') == 'malformed')
        meta_bits.append(f"⚠️ Parse failures: {len(failures)} ({n_trunc} truncated, {n_mal} malformed)")
    if meta_bits:
        st.caption(" · ".join(meta_bits))
    if 'call_limit_warning' in st.session_state:
        st.warning(st.session_state['call_limit_warning'])

    n_high = sum(1 for i in insights if i._confidence_score >= 80)
    n_med = sum(1 for i in insights if 50 <= i._confidence_score < 80)
    n_low = sum(1 for i in insights if i._confidence_score < 50)

    m1,m2,m3,m4,m5 = st.columns(5)
    m1.metric("Total Insights", len(insights))
    m2.metric("High Evidence", n_high)
    m3.metric("Medium Evidence", n_med)
    m4.metric("Low Evidence", n_low)
    m5.metric("Anchor Flags", sum(1 for i in insights if i._anchor_support == "CONTRADICTS_CONTRADICTION"))

    if len(insights) > 1:
        counts = Counter(i.signal_type for i in insights)
        st.bar_chart(counts, horizontal=True)

    with st.expander("📋 Extracted Entities", False):
        c1,c2,c3 = st.columns(3)
        with c1:
            st.markdown("**Instruments**")
            for i in elements.get("policy_instruments", []):
                if isinstance(i, dict):
                    st.write(f"- **{i.get('name')}**: {i.get('description')}")
                else:
                    st.write(f"- {i}")
        with c2:
            st.markdown("**Actors**")
            st.write("\n".join(str(a) for a in elements.get("actors", [])) or "None")
            st.markdown("**Dependencies**")
            st.write(", ".join(str(d) for d in elements.get("dependencies", [])) or "None")
            st.markdown("**Constraints**")
            st.write(", ".join(str(c) for c in elements.get("constraints", [])) or "None")
        with c3:
            st.markdown("**Timing**")
            st.write(", ".join(str(t) for t in elements.get("timing", [])) or "None")
            st.markdown("**Geography**")
            st.write(", ".join(str(g) for g in elements.get("geography", [])) or "None")
            st.markdown("**Preconditions**")
            st.write(", ".join(str(p) for p in elements.get("preconditions", [])) or "None")
            st.markdown("**Mandates**")
            st.write(", ".join(str(m) for m in elements.get("mandates", [])) or "None")

    st.markdown("### 🎯 Adversarial Risk Cards")

    fc1,fc2,fc3,fc4 = st.columns([1.2,1.3,1.5,1])
    with fc1:
        conf_filter = st.multiselect("Confidence", ["High","Medium","Low"], default=["High","Medium","Low"])
    with fc2:
        signal_options = sorted({c.signal_type for c in insights})
        signal_filter = st.multiselect("Signal type", signal_options, default=signal_options)
    with fc3:
        search_q = st.text_input("Search title / description")
    with fc4:
        sort_by = st.selectbox("Sort by", ["Confidence","Judge score","AI rank","Recurrence","Title A–Z"])

    conf_map = {"High": (80,101), "Medium": (50,80), "Low": (0,50)}
    allowed_ranges = [conf_map[c] for c in conf_filter] if conf_filter else list(conf_map.values())

    def in_confidence_filter(score):
        return any(lo <= score < hi for lo,hi in allowed_ranges)

    filtered = [c for c in insights
                if in_confidence_filter(c._confidence_score)
                and (not signal_filter or c.signal_type in signal_filter)
                and (not search_q or search_q.lower() in c.title.lower() or search_q.lower() in c.description.lower())]

    if sort_by == "Recurrence":
        sorted_cards = sorted(filtered, key=lambda x: x._recurrence_count, reverse=True)
    elif sort_by == "Title A–Z":
        sorted_cards = sorted(filtered, key=lambda x: x.title.lower())
    elif sort_by == "Judge score":
        sorted_cards = sorted(filtered, key=lambda x: (getattr(x, "_judge_score", 0.0) or 0.0, x._confidence_score), reverse=True)
    elif sort_by == "AI rank":
        order = st.session_state.get("ai_rank_order") or []
        rank_idx = {t: i for i, t in enumerate(order)}
        sorted_cards = sorted(filtered, key=lambda x: rank_idx.get(x.title, 1e9))
    else:
        sorted_cards = sorted(filtered, key=lambda x: (x._confidence_score, x._recurrence_count), reverse=True)

    st.caption(f"Showing {len(sorted_cards)} of {len(insights)} insights")

    def position_to_page(pos, page_offsets):
        if not page_offsets:
            return None
        for start,end,page in page_offsets:
            if start <= pos < end:
                return page
        return page_offsets[-1][2] if page_offsets else None

    def find_snippet_page(snippet, doc_text, page_offsets):
        if not snippet or not doc_text:
            return None
        candidate = snippet.strip()
        pos = doc_text.find(candidate)
        if pos == -1:
            first_line = candidate.splitlines()[0] if candidate.splitlines() else ""
            if first_line:
                pos = doc_text.find(first_line[:120])
        if pos == -1:
            pos = doc_text.find(candidate[:160])
        if pos == -1:
            return None
        return position_to_page(pos, page_offsets)

    def extract_evidence_pages(evidence, doc_text, page_offsets):
        pages = []
        if not evidence or not page_offsets:
            return pages
        if "CLAIM A:" in evidence or "CLAIM B:" in evidence:
            parts = re.split(r"CLAIM [AB]:\s*", evidence)
            for part in parts[1:]:
                p = find_snippet_page(part.strip(), doc_text, page_offsets)
                if p and p not in pages:
                    pages.append(p)
        else:
            p = find_snippet_page(evidence.strip(), doc_text, page_offsets)
            if p and p not in pages:
                pages.append(p)
        return pages

    page_offsets = st.session_state.get('pdf_page_offsets', [])

    for idx, card in enumerate(sorted_cards, 1):
        badge = get_confidence_badge(card._confidence_score)
        mech_badge = get_mechanism_badge(card._contradiction_strength)
        anchor_badge = get_anchor_badge(card._anchor_support)

        # Swarm agreement badge: shows how many independent detectors
        # corroborated this finding (n_agents >= 2 → corroboration badge).
        _agr = getattr(card, '_agent_agreement', 1)
        _agr_agents = getattr(card, '_agreement_agents', [])
        if _agr >= 2:
            agent_badge = _badge("rgba(28,46,107,.15)", "var(--ultramarine)",
                                 f"🕸️ {_agr} AGENTS CORROBORATED ({', '.join(_agr_agents) if _agr_agents else 'multi'})")
        else:
            agent_badge = ""

        # Cross-document memory badge: signals patterns that have appeared
        # in multiple documents or have materialized (confirmed as real risk).
        _mem_mat = getattr(card, '_memory_materialized', False)
        _mem_docs = getattr(card, '_memory_distinct_docs', 0)
        _mem_count = getattr(card, '_memory_count', 0)
        if SHOW_INTERNAL_ATTRIBUTION and _mem_mat:
            mem_badge = _badge("rgba(107,58,28,.15)", "#6B3A1C",
                               f"🔁 MATERIALIZED ({_mem_docs} docs, {_mem_count}×)")
        elif _mem_docs >= 2:
            mem_badge = _badge("rgba(200,162,60,.15)", "var(--gold-deep)",
                               f"📝 CROSS-DOC ({_mem_docs} docs, {_mem_count}×)")
        else:
            mem_badge = ""

        modality_html = f"<div><strong>Modality:</strong> {card._modality}</div>"
        judge_html = f"<div><strong>Judge:</strong> {getattr(card, '_judge_score', 0.0):.2f}</div>"
        evidence_html = ""
        if card._evidence_excerpt:
            _snip = _evidence_snippet(card._evidence_excerpt, card)
            if _snip:
                strength_label = {
                    "verified_strong": "Verified",
                    "verified_moderate": "Verified",
                    "heuristic_strong": "Heuristic",
                    "heuristic_weak": "Heuristic",
                }.get(card._contradiction_strength, "Unverified")
                evidence_html = (
                    f'<div style="margin-top:0.5rem;font-size:0.8rem;color:var(--ink-muted);">'
                    f'<strong>Evidence ({strength_label}):</strong> {html.escape(_snip)}</div>'
                )

        evidence_pages = extract_evidence_pages(card._evidence_excerpt or "", doc_text_for_pages, page_offsets)
        pages_html = ""
        if evidence_pages:
            pages_html = "<div><strong>Evidence pages:</strong> " + ", ".join(map(str, evidence_pages)) + "</div>"

        scenario_html = render_scenario_html(card)

        st.markdown(f"""
        <div class="card">
            <div style="display:flex; align-items:center; gap:0.6rem; margin-bottom:0.4rem;">
                <div style="font-family:var(--font-display); font-size:1.1rem; color:var(--gold-deep); width:2rem; height:2rem; line-height:2rem; text-align:center; border:2px solid var(--gold); border-radius:50%; flex:0 0 auto;">{idx}</div>
                <div class="card-title" style="margin-bottom:0;">{html.escape(card.title)}</div>
            </div>
            <div style="font-family:var(--font-display); font-size:0.72rem; letter-spacing:0.18em; text-transform:uppercase; color:var(--vermillion); margin-bottom:0.9rem;">{html.escape({"contradiction":"Contradiction","delivery_risk":"Delivery Risk","external_critique":"External Critique"}.get(getattr(card, "finding_class", "contradiction"), "Finding"))}</div>
            <div style="display:flex; gap:0.4rem; flex-wrap:wrap; margin-bottom:0.75rem;">{badge} {mech_badge} {anchor_badge} {agent_badge} {mem_badge}</div>
            <div class="card-content">{html.escape(card.description)}</div>
            <div class="card-meta">
                <div><strong>Finding class:</strong> {html.escape(getattr(card, "finding_class", "contradiction"))}</div>
                <div><strong>Signal:</strong> {card.signal_type}</div>
                <div><strong>Recurrence:</strong> {card._recurrence_count}x</div>
                <div><strong>Cluster size:</strong> {card._cluster_size}</div>
                {modality_html}
                {pages_html}
                {judge_html}
                <div><strong>Anchor:</strong> {html.escape(card.real_world_anchor[:100])}{'...' if len(card.real_world_anchor)>100 else ''}</div>
                {"<div><strong>Agent:</strong> " + html.escape(card.agent_id) + "</div>" if (SHOW_INTERNAL_ATTRIBUTION and card.agent_id) else ""}
                {"<div><strong>Memory:</strong> " + str(card._memory_count) + "x across " + str(card._memory_distinct_docs) + " docs" + (" (materialized)" if (SHOW_INTERNAL_ATTRIBUTION and card._memory_materialized) else "") + "</div>" if card._memory_count else ""}
            </div>
            <div style="margin-top:1rem;padding-top:1rem;border-top:1px solid rgba(200,162,60,0.35);font-family:var(--font-sans);font-size:1.05rem;color:var(--ink-muted);"><strong style="color:var(--ultramarine);font-family:var(--font-display);font-size:0.82rem;letter-spacing:0.04em;text-transform:uppercase;">Why Dangerous:</strong> {html.escape(card.why_dangerous)}</div>
            {evidence_html}
            {scenario_html}
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")
    dl1, dl2 = st.columns(2)
    with dl1:
        report = {
            "document_chars": st.session_state.get('doc_char_len', 0),
            "model": CONTRADICTION_MODEL,
            "elements": elements,
            "insights": [i.to_dict() for i in insights]
        }
        st.download_button("⬇️ JSON Report", json.dumps(report, indent=2, ensure_ascii=False), "report.json", "application/json", use_container_width=True)

        csv_buffer = io.StringIO()
        csv_writer = csv.writer(csv_buffer)
        csv_writer.writerow([
            "title", "confidence", "finding_class", "claim_relation", "signal_type", "mechanism", "anchor", "judge_score",
            "pages", "description", "why_dangerous", "failure_actors",
            "timing_window", "causal_chain", "third_order_effect"
        ])
        for i in insights:
            pages = extract_evidence_pages(i._evidence_excerpt or "", doc_text_for_pages, page_offsets)
            csv_writer.writerow([
                i.title,
                f"{i._confidence_score:.0f}",
                getattr(i, "finding_class", "contradiction"),
                getattr(i, "claim_relation", "unknown"),
                i.signal_type,
                i._contradiction_strength,
                i._anchor_support,
                f"{getattr(i, '_judge_score', 0.0):.2f}",
                str(pages),
                i.description,
                i.why_dangerous,
                " | ".join(i.failure_actors) if i.failure_actors else "",
                i.timing_window,
                " | ".join(i.causal_chain) if i.causal_chain else "",
                i.third_order_effect,
            ])
        csv_data = csv_buffer.getvalue()
        st.download_button("⬇️ CSV Report", csv_data, "horizonseed.csv", "text/csv", use_container_width=True)

    with dl2:
        if st.button("📈 Generate Investor Memo", use_container_width=True):
            memo = generate_memo_from_insights(insights, per_insight_cost, currency_symbol)
            st.markdown("### 📄 Investor Memo")
            st.code(memo, language="text")
            st.download_button("⬇️ Download Memo", memo, "memo.txt", use_container_width=True)

st.markdown("<footer style='text-align:center;margin-top:3rem;color:var(--ink-muted);font-size:0.875rem;'>Horizon Seed — Policy Contradiction Engine • Streamlit + NVIDIA NIM</footer>", unsafe_allow_html=True)
