"""Multi-key API authentication with scopes and audit records.

Stdlib only. Secrets are never stored in clear beyond config parsing:
each record keeps only the SHA-256 digest of its key, and audit records
carry the key *id* and scopes, never the secret or its digest.

Configuration (environment; see docs/PRODUCTION.md):
  HS_API_KEY        legacy single key -> id ``legacy``, scope ``admin``
                    (backwards compatible; prefer scoped keys).
  HS_API_KEYS       ``id:secret:scope+scope;id2:secret2:analyse``
                    Secrets: 16-256 chars of [A-Za-z0-9._~-] (use
                    ``openssl rand -hex 32``). Scopes: analyse, model,
                    admin (admin implies every scope).
  HS_API_KEYS_FILE  path to a JSON file:
                    [{"id": "alice", "sha256": "<hex of key>",
                      "scopes": ["analyse"]}]
                    Hash-only at rest; preferred for production. The
                    file must not be world-readable (checked where the
                    OS reports mode bits).

Rotation: add the new key id, deploy, move clients, remove the old id,
redeploy. Overlapping ids make rotation a config change, not downtime.
Revocation is removing the id and restarting (no live reload by design:
config is immutable for the life of the process, so the audit trail of
"which keys existed" is the deployment record).
"""
import hashlib
import hmac
import json
import os
import re
from dataclasses import dataclass

SCOPES = frozenset({"analyse", "model", "admin"})
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_SECRET_RE = re.compile(r"^[A-Za-z0-9._~-]{16,256}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
MAX_KEYS = 256


def _digest(secret):
    return hashlib.sha256(secret.encode("utf-8")).digest()


@dataclass(frozen=True)
class ApiKeyRecord:
    key_id: str
    digest: bytes            # sha256(secret); secret itself never kept
    scopes: frozenset
    source: str = "env"      # legacy | env | file (for startup audit)

    def has_scope(self, scope):
        return "admin" in self.scopes or scope in self.scopes

    def __repr__(self):      # never leak digest material into logs
        return (f"ApiKeyRecord(key_id={self.key_id!r}, "
                f"scopes={sorted(self.scopes)!r}, source={self.source!r})")


@dataclass(frozen=True)
class AuthResult:
    authenticated: bool
    key_id: str | None = None
    scopes: frozenset = frozenset()
    reason: str = "ok"       # ok|no_credentials|invalid_key|duplicate_headers|not_configured

    def has_scope(self, scope):
        return self.authenticated and (
            "admin" in self.scopes or scope in self.scopes)


def _validate_scopes(raw, where):
    if isinstance(raw, str):
        parts = [p.strip().lower() for p in raw.split("+") if p.strip()]
    elif isinstance(raw, (list, tuple)):
        parts = [str(p).strip().lower() for p in raw]
    else:
        raise ValueError(f"{where}: scopes must be a list or 'a+b' string")
    scopes = frozenset(parts)
    if not scopes:
        raise ValueError(f"{where}: at least one scope is required")
    unknown = scopes - SCOPES
    if unknown:
        raise ValueError(
            f"{where}: unknown scope(s) {sorted(unknown)}; "
            f"valid scopes are {sorted(SCOPES)}")
    return scopes


def _check_unique(records):
    if len(records) > MAX_KEYS:
        raise ValueError(f"at most {MAX_KEYS} API keys may be configured")
    ids, digests = set(), set()
    for r in records:
        if r.key_id in ids:
            raise ValueError(f"duplicate API key id {r.key_id!r}")
        if r.digest in digests:
            raise ValueError(
                "two API key ids share the same secret; audit identity "
                "would be ambiguous -- issue distinct keys")
        ids.add(r.key_id)
        digests.add(r.digest)
    return tuple(records)


def parse_api_keys_env(raw):
    """Parse HS_API_KEYS. Error messages name the entry index/id only,
    never the secret."""
    records = []
    for i, entry in enumerate(re.split(r"[;\n]", raw or "")):
        entry = entry.strip()
        if not entry:
            continue
        parts = entry.split(":")
        if len(parts) != 3:
            raise ValueError(
                f"HS_API_KEYS entry {i}: expected id:secret:scope+scope")
        key_id, secret, scopes_raw = (p.strip() for p in parts)
        if not _ID_RE.match(key_id):
            raise ValueError(f"HS_API_KEYS entry {i}: invalid key id")
        if not _SECRET_RE.match(secret):
            raise ValueError(
                f"HS_API_KEYS entry {i} ({key_id}): secret must be "
                "16-256 chars of [A-Za-z0-9._~-] "
                "(e.g. openssl rand -hex 32)")
        records.append(ApiKeyRecord(
            key_id, _digest(secret),
            _validate_scopes(scopes_raw, f"HS_API_KEYS entry {i}"), "env"))
    return records


def load_api_keys_file(path):
    """Load hash-only keys from a JSON file. Fail closed on any defect;
    file contents are never echoed in errors."""
    try:
        st = os.stat(path)
    except OSError:
        raise ValueError("HS_API_KEYS_FILE: file not found/readable") from None
    if st.st_mode & 0o007:
        raise ValueError(
            "HS_API_KEYS_FILE must not be world-accessible "
            "(chmod 600); it holds key hashes and ids")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("HS_API_KEYS_FILE: not valid JSON") from None
    if not isinstance(data, list):
        raise ValueError("HS_API_KEYS_FILE: top level must be a JSON array")
    records = []
    for i, item in enumerate(data):
        where = f"HS_API_KEYS_FILE entry {i}"
        if not isinstance(item, dict) or set(item) - {
                "id", "sha256", "key_sha256", "scopes"}:
            raise ValueError(f"{where}: expected id/sha256/scopes only")
        key_id = item.get("id")
        if not isinstance(key_id, str) or not _ID_RE.match(key_id):
            raise ValueError(f"{where}: invalid key id")
        hex_digest = item.get("sha256") or item.get("key_sha256") or ""
        if not isinstance(hex_digest, str) or not _SHA256_RE.match(
                hex_digest.strip().lower()):
            raise ValueError(
                f"{where} ({key_id}): sha256 must be 64 lowercase hex "
                "chars (sha256 of the key, e.g. printf %s \"$KEY\" | "
                "sha256sum)")
        records.append(ApiKeyRecord(
            key_id, bytes.fromhex(hex_digest.strip().lower()),
            _validate_scopes(item.get("scopes"), where), "file"))
    return records


def load_api_keys(env=None):
    """All configured keys from legacy + multi-key env + hash file."""
    env = os.environ if env is None else env
    records = []
    legacy = (env.get("HS_API_KEY") or "").strip()
    if legacy:
        records.append(ApiKeyRecord("legacy", _digest(legacy),
                                    frozenset({"admin"}), "legacy"))
    records.extend(parse_api_keys_env(env.get("HS_API_KEYS") or ""))
    path = (env.get("HS_API_KEYS_FILE") or "").strip()
    if path:
        records.extend(load_api_keys_file(path))
    return _check_unique(records)


def authenticate(records, supplied, *, duplicate_headers=False):
    """Constant-work over the key set: every record is compared, so
    timing does not reveal which id (if any) matched first."""
    if duplicate_headers:
        return AuthResult(False, reason="duplicate_headers")
    if not records:
        return AuthResult(False, reason="not_configured")
    if not supplied:
        return AuthResult(False, reason="no_credentials")
    supplied_digest = _digest(supplied)
    matched = None
    for record in records:
        if hmac.compare_digest(supplied_digest, record.digest):
            matched = record
    if matched is None:
        return AuthResult(False, reason="invalid_key")
    return AuthResult(True, matched.key_id, matched.scopes, "ok")


def audit_record(result, *, route, required_scope=None, outcome=None):
    """Metadata-only audit fields. Never include the secret, its digest,
    document text, or raw paths (route is a template)."""
    return {
        "auth_outcome": outcome or (
            "authenticated" if result.authenticated else "rejected"),
        "auth_reason": result.reason,
        "key_id": result.key_id,
        "scopes": sorted(result.scopes),
        "required_scope": required_scope,
        "route": route,
    }
