"""Optional local / open-model client (Ollama or OpenAI-compatible).

DISABLED BY DEFAULT. ``POST /analyse`` uses the offline deterministic
selector unless every opt-in gate below holds AND the authenticated
caller (``model`` scope) explicitly requests
``options.extraction="model"`` for that request. There is no silent
fallback in either direction.

Gates (all must hold before a server model call can happen):
  1. ``HS_MODEL_ENABLED=1`` explicitly (default: disabled).
  2. ``HS_MODEL_EXTRACTION_ENABLED=1`` explicitly (default: disabled;
     enabling the client alone does not wire it into /analyse).
  3. ``HS_MODEL_PROVIDER=ollama`` or ``openai-compatible``.
  4. ``HS_MODEL_NAME`` set to the exact model id to pin.
  5. Endpoint is loopback, or ``HS_MODEL_ALLOW_REMOTE=1`` is also set
     (remote endpoints then require https). Plain http is loopback-only.
  6. Per-request call budget ``HS_MODEL_MAX_CALLS_PER_REQUEST``
     (default 20) enforced before each call; output must parse as
     strict JSON quotes and pass the deterministic validator
     (model_extraction.py). See docs/PRODUCTION.md.

Model identity: every response must report the exact pinned model id.
A missing or different ``model`` field raises ``ModelIdentityMismatch``
and the content is discarded -- results must never be reported under a
model name the endpoint did not actually serve. (Ollama may echo a tag
such as ``name:latest`` for a request for ``name``; pin the full tag in
HS_MODEL_NAME so the comparison stays exact. No normalisation is done
silently.)

Logging: ``identity_log_record()`` returns operational metadata only --
provider, requested/returned model, match flag, endpoint host (never
credentials, query strings, prompts, or document text). The API key, if
any, is sent only as an Authorization header and never logged.

Stdlib only. The transport is injectable so tests exercise request
building, parsing, and identity checks with a fake -- no sockets, no
model calls, in the test suite or by default at runtime.
"""
import ipaddress
import json
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

PROVIDERS = ("ollama", "openai-compatible")
_DEFAULT_BASE_URLS = {
    "ollama": "http://127.0.0.1:11434",
    "openai-compatible": "http://127.0.0.1:11434/v1",
}
# Hard cap on a model endpoint response body. 20 quotes of <=500 chars
# plus envelope is far below this; an endpoint streaming unbounded
# bytes must not be able to exhaust server memory.
MAX_RESPONSE_BYTES = 4 * 1024 * 1024


class ModelClientDisabled(RuntimeError):
    """Raised when a call is attempted while the client is disabled."""


class ModelIdentityMismatch(RuntimeError):
    """Endpoint reported a model other than the pinned HS_MODEL_NAME."""


class ModelCallError(RuntimeError):
    """Transport/HTTP/shape failure. Messages never echo prompt content."""


def _truthy(raw):
    return (raw or "").strip().lower() in ("1", "true", "yes")


def _is_loopback(hostname):
    host = (hostname or "").strip().lower().strip("[]")
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


@dataclass(frozen=True)
class ModelConfig:
    enabled: bool = False
    provider: str = ""            # "" | "ollama" | "openai-compatible"
    model_name: str = ""          # exact pinned model id
    base_url: str = ""            # normalised, no trailing slash
    api_key: str = field(default="", repr=False)  # never logged/repr'd
    allow_remote: bool = False
    extraction_enabled: bool = False
    max_calls_per_request: int = 20
    timeout_seconds: float = 120.0

    @classmethod
    def from_env(cls, env=None):
        env = os.environ if env is None else env
        enabled = _truthy(env.get("HS_MODEL_ENABLED"))
        provider = (env.get("HS_MODEL_PROVIDER") or "").strip().lower()
        if provider in ("", "none", "offline"):
            provider = ""
        elif provider not in PROVIDERS:
            raise ValueError(
                "HS_MODEL_PROVIDER must be ollama, openai-compatible, or "
                f"unset/none, got {provider!r}")
        model_name = (env.get("HS_MODEL_NAME") or "").strip()
        base_url = (env.get("HS_MODEL_BASE_URL") or "").strip().rstrip("/")
        if provider and not base_url:
            base_url = _DEFAULT_BASE_URLS[provider]
        allow_remote = _truthy(env.get("HS_MODEL_ALLOW_REMOTE"))
        raw_timeout = (env.get("HS_MODEL_TIMEOUT_SECONDS") or "").strip()
        try:
            timeout = float(raw_timeout) if raw_timeout else 120.0
        except ValueError:
            raise ValueError(
                "HS_MODEL_TIMEOUT_SECONDS must be a number, got "
                f"{raw_timeout!r}") from None
        if not 1 <= timeout <= 3600:
            raise ValueError(
                f"HS_MODEL_TIMEOUT_SECONDS must be 1-3600, got {timeout}")
        extraction_enabled = _truthy(
            env.get("HS_MODEL_EXTRACTION_ENABLED"))
        raw_max = (env.get("HS_MODEL_MAX_CALLS_PER_REQUEST") or "").strip()
        try:
            max_calls = int(raw_max) if raw_max else 20
        except ValueError:
            raise ValueError(
                "HS_MODEL_MAX_CALLS_PER_REQUEST must be an integer, got "
                f"{raw_max!r}") from None
        if not 1 <= max_calls <= 200:
            raise ValueError(
                "HS_MODEL_MAX_CALLS_PER_REQUEST must be 1-200, got "
                f"{max_calls}")
        cfg = cls(enabled=enabled, provider=provider,
                  model_name=model_name, base_url=base_url,
                  api_key=(env.get("HS_MODEL_API_KEY") or "").strip(),
                  allow_remote=allow_remote, extraction_enabled=extraction_enabled,
                  max_calls_per_request=max_calls,
                  timeout_seconds=timeout)
        cfg.validate()
        return cfg

    def validate(self):
        """Fail closed on any config that could call the wrong place or
        report the wrong model. Runs even when disabled, so a typo'd
        config is caught at startup, not at first call."""
        if self.base_url:
            parsed = urllib.parse.urlsplit(self.base_url)
            if parsed.scheme not in ("http", "https") or not parsed.hostname:
                raise ValueError(
                    "HS_MODEL_BASE_URL must be an http(s) URL with a host")
            if parsed.username or parsed.password:
                raise ValueError(
                    "HS_MODEL_BASE_URL must not contain credentials; use "
                    "HS_MODEL_API_KEY")
            if parsed.query or parsed.fragment:
                raise ValueError(
                    "HS_MODEL_BASE_URL must not contain a query or fragment")
            loopback = _is_loopback(parsed.hostname)
            if parsed.scheme == "http" and not loopback:
                raise ValueError(
                    "HS_MODEL_BASE_URL: plain http is loopback-only; use "
                    "https for a remote endpoint")
            if not loopback and not self.allow_remote:
                raise ValueError(
                    "HS_MODEL_BASE_URL is not loopback; set "
                    "HS_MODEL_ALLOW_REMOTE=1 only after provider terms, "
                    "retention, and document consent are approved")
        if self.enabled:
            if not self.provider:
                raise ValueError(
                    "HS_MODEL_ENABLED=1 requires HS_MODEL_PROVIDER=ollama "
                    "or openai-compatible")
            if not self.model_name:
                raise ValueError(
                    "HS_MODEL_ENABLED=1 requires HS_MODEL_NAME set to the "
                    "exact model id to pin (identity is checked per call)")
            if not self.base_url:
                raise ValueError("HS_MODEL_ENABLED=1 requires a base URL")
        if self.extraction_enabled and not self.enabled:
            raise ValueError(
                "HS_MODEL_EXTRACTION_ENABLED=1 requires "
                "HS_MODEL_ENABLED=1 (two separate opt-ins; neither "
                "implies the other)")
        if isinstance(self.max_calls_per_request, bool) or not isinstance(
                self.max_calls_per_request, int) or not (
                1 <= self.max_calls_per_request <= 200):
            raise ValueError(
                "HS_MODEL_MAX_CALLS_PER_REQUEST must be an integer 1-200")
        if isinstance(self.timeout_seconds, bool) or not isinstance(
                self.timeout_seconds, (int, float)) or not math.isfinite(
                self.timeout_seconds) or not (
                1 <= self.timeout_seconds <= 3600):
            raise ValueError(
                "HS_MODEL_TIMEOUT_SECONDS must be a finite number "
                "1-3600")
        if any(c.isspace() or ord(c) < 0x20 or ord(c) == 0x7f
               for c in self.api_key):
            # The key goes into an Authorization header; whitespace /
            # control characters are a header-injection attempt or a
            # paste error. Never echo the key in the error.
            raise ValueError(
                "HS_MODEL_API_KEY must not contain whitespace or "
                "control characters")
        if len(self.model_name) > 200 or any(
                c.isspace() for c in self.model_name):
            raise ValueError("HS_MODEL_NAME must be a single model id")

    @property
    def endpoint_host(self):
        if not self.base_url:
            return None
        return urllib.parse.urlsplit(self.base_url).hostname

    def public_status(self):
        """Safe for /ready and startup logs: no key, no full URL."""
        extraction = ("local model (opt-in per request, model scope)"
                      if self.extraction_enabled
                      else "offline deterministic selector")
        base = {"provider": self.provider or "none",
                "enabled": self.enabled,
                "extraction_enabled": self.extraction_enabled,
                "extraction": extraction,
                "model_name": self.model_name or None,
                "identity_logging": True,
                "max_calls_per_request": self.max_calls_per_request}
        if not self.provider and not self.enabled:
            return base
        return {**base,
                "endpoint_host": self.endpoint_host,
                "allow_remote": self.allow_remote,
                "note": ("configured but disabled; server makes no model "
                         "calls" if not self.enabled else
                         "enabled for explicit caller use only; "
                         "/analyse remains offline"
                         if not self.extraction_enabled else
                         "extraction opt-in enabled; /analyse uses the "
                         "model only for authenticated model-scope "
                         "requests naming options.extraction=model")}


def identity_log_record(config, returned_model, *, http_status=None,
                        duration_ms=None, finish_reason=None, usage=None):
    """Operational metadata only. Never include prompts, document text,
    response content, or the API key in a log record."""
    # returned_model is untrusted endpoint output headed for logs and
    # API responses: keep it only if it is a plausible model id, so a
    # hostile/broken endpoint cannot inject log lines or megabytes.
    if not isinstance(returned_model, str) or len(returned_model) > 200 \
            or any(c.isspace() or ord(c) < 0x20 or ord(c) == 0x7f
                   for c in returned_model):
        returned_model = None
    record = {
        "event": "model_call",
        "provider": config.provider or "none",
        "requested_model": config.model_name or None,
        "returned_model": returned_model,
        "identity_match": bool(config.model_name)
        and returned_model == config.model_name,
        "endpoint_host": config.endpoint_host,
    }
    if http_status is not None:
        record["http_status"] = http_status
    if duration_ms is not None:
        record["duration_ms"] = round(duration_ms, 1)
    if finish_reason is not None:
        record["finish_reason"] = finish_reason
    if isinstance(usage, dict):
        # Token counts only; drop anything else a provider might echo.
        record["usage"] = {k: usage[k] for k in
                           ("prompt_tokens", "completion_tokens",
                            "total_tokens", "prompt_eval_count",
                            "eval_count")
                           if isinstance(usage.get(k), int)
                           and not isinstance(usage.get(k), bool)}
    return record


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects. urllib would otherwise follow a 30x from the
    pinned (loopback/approved) endpoint to an arbitrary host --
    defeating the endpoint pin and potentially forwarding the
    Authorization header. A redirecting model endpoint is a
    misconfiguration; fail closed instead of following it."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ModelCallError(
            f"model endpoint returned HTTP {code} redirect; "
            "redirects are not followed (pin the final base URL)")


def _default_transport(url, body_bytes, headers, timeout):
    request = urllib.request.Request(url, data=body_bytes, method="POST",
                                     headers=headers)
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(request, timeout=timeout) as resp:
            body = resp.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise ModelCallError(
                    "model endpoint response exceeds "
                    f"{MAX_RESPONSE_BYTES} bytes; discarded")
            return resp.status, body
    except ModelCallError:
        raise
    except urllib.error.HTTPError as exc:
        # Status only: error bodies can echo request content.
        raise ModelCallError(
            f"model endpoint returned HTTP {exc.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ModelCallError(
            f"model endpoint unreachable ({type(exc).__name__})") from None


class ModelClient:
    """One chat call, identity-checked. ``transport`` is injectable for
    tests: callable(url, body_bytes, headers, timeout) -> (status, bytes).
    Constructing a client makes no network request."""

    def __init__(self, config, transport=None):
        config.validate()
        self.config = config
        self._transport = transport or _default_transport
        self.calls_made = 0
        self.last_identity_record = None

    def _request(self, messages):
        cfg = self.config
        if cfg.provider == "ollama":
            url = cfg.base_url + "/api/chat"
            payload = {"model": cfg.model_name, "messages": messages,
                       "stream": False,
                       "options": {"temperature": 0}}
        else:  # openai-compatible (incl. Ollama's /v1 surface)
            url = cfg.base_url + "/chat/completions"
            payload = {"model": cfg.model_name, "messages": messages,
                       "temperature": 0}
        headers = {"Content-Type": "application/json"}
        if cfg.api_key:
            headers["Authorization"] = "Bearer " + cfg.api_key
        return url, json.dumps(payload).encode("utf-8"), headers

    def chat(self, messages):
        """Return (content, identity_record). Raises ModelClientDisabled
        unless explicitly enabled; ModelIdentityMismatch (content
        discarded) if the endpoint reports any other model."""
        cfg = self.config
        if not cfg.enabled:
            raise ModelClientDisabled(
                "model client is disabled (HS_MODEL_ENABLED is not set); "
                "offline extraction is the default; model extraction needs "
                "HS_MODEL_ENABLED=1 + HS_MODEL_EXTRACTION_ENABLED=1")
        if (not isinstance(messages, list) or not messages or any(
                not isinstance(m, dict)
                or m.get("role") not in ("system", "user", "assistant")
                or not isinstance(m.get("content"), str)
                for m in messages)):
            raise ValueError(
                "messages must be a non-empty list of {role, content}")
        url, body, headers = self._request(messages)
        started = time.monotonic()
        # Count the attempt BEFORE the transport runs: a failing
        # endpoint must still consume the per-request call budget,
        # otherwise failures are free and the budget is unenforceable.
        self.calls_made += 1
        status, raw = self._transport(url, body, headers,
                                      cfg.timeout_seconds)
        duration_ms = (time.monotonic() - started) * 1000
        if isinstance(raw, (bytes, bytearray)) and \
                len(raw) > MAX_RESPONSE_BYTES:
            raise ModelCallError(
                "model endpoint response exceeds "
                f"{MAX_RESPONSE_BYTES} bytes; discarded")
        if status != 200:
            record = identity_log_record(cfg, None, http_status=status,
                                         duration_ms=duration_ms)
            self.last_identity_record = record
            raise ModelCallError(f"model endpoint returned HTTP {status}")
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
            raise ModelCallError(
                "model endpoint returned non-JSON output") from None
        if not isinstance(data, dict):
            raise ModelCallError("model endpoint returned a non-object")
        returned_model = data.get("model")
        if cfg.provider == "ollama":
            message = data.get("message") or {}
            content = message.get("content")
            finish = data.get("done_reason")
            usage = {k: data[k] for k in ("prompt_eval_count", "eval_count")
                     if k in data}
        else:
            choices = data.get("choices") or []
            first = choices[0] if choices and isinstance(choices[0], dict) \
                else {}
            content = (first.get("message") or {}).get("content")
            finish = first.get("finish_reason")
            usage = data.get("usage")
        record = identity_log_record(
            cfg, returned_model if isinstance(returned_model, str) else None,
            http_status=status, duration_ms=duration_ms,
            finish_reason=finish if isinstance(finish, str) else None,
            usage=usage)
        self.last_identity_record = record
        if not record["identity_match"]:
            raise ModelIdentityMismatch(
                f"endpoint reported model {record['returned_model']!r}, "
                f"pinned HS_MODEL_NAME is {cfg.model_name!r}; content "
                "discarded, do not report results under either name "
                "until resolved")
        if not isinstance(content, str) or not content:
            raise ModelCallError(
                "model endpoint returned no message content "
                f"(finish_reason={finish!r})")
        return content, record
