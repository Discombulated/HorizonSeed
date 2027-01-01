"""Production auth (multi-key/scopes/audit), opt-in local-model wiring,
and supply-chain pinning guards.

No test makes a network/model call: the model transport is always a
fake injected via create_server(model_transport=...).
"""
import hashlib
import json
import logging
import os
import re
import sys
import threading
import urllib.error
import urllib.request

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from horizonseed_engine.auth import (  # noqa: E402
    audit_record, authenticate, load_api_keys, parse_api_keys_env)
from horizonseed_engine.model_client import ModelConfig  # noqa: E402
from horizonseed_engine.model_extraction import parse_quotes  # noqa: E402
from horizonseed_engine.model_client import ModelCallError  # noqa: E402
from horizonseed_engine.server import Config, create_server  # noqa: E402

ALICE = "a" * 32
BOB = "b" * 32
CAROL = "c" * 32
KEYS = (f"alice:{ALICE}:analyse;bob:{BOB}:analyse+model;"
        f"carol:{CAROL}:model")
DOCS = {"documents": [
    {"name": "a.txt",
     "text": "The target is production capacity of 100 units per "
             "year by 2028. The government will achieve domestic "
             "semiconductor independence by 2028."},
    {"name": "b.txt",
     "text": "Supply chain capacity is limited to 40 units per year."}]}


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def serve(config, transport=None):
    server = create_server(config, model_transport=transport)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def post(base, payload, key=None):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(
        base + "/analyse", data=json.dumps(payload).encode(),
        method="POST", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


# -- auth parsing / authentication ------------------------------------------

def test_parse_scoped_keys_and_authenticate():
    records = load_api_keys({"HS_API_KEYS": KEYS})
    assert [r.key_id for r in records] == ["alice", "bob", "carol"]
    ok = authenticate(records, BOB)
    assert ok.authenticated and ok.key_id == "bob"
    assert ok.has_scope("analyse") and ok.has_scope("model")
    assert not authenticate(records, ALICE).has_scope("model")
    assert authenticate(records, "wrong-" + "x" * 26).reason == \
        "invalid_key"
    assert authenticate(records, "").reason == "no_credentials"
    # Secrets/digests never appear in repr or audit records.
    assert ALICE not in repr(records)
    audit = audit_record(ok, route="/analyse", required_scope="analyse")
    assert audit["key_id"] == "bob" and BOB not in json.dumps(audit)


def test_legacy_key_is_admin_and_coexists():
    records = load_api_keys({"HS_API_KEY": "legacy-secret-0123456789",
                             "HS_API_KEYS": KEYS})
    legacy = authenticate(records, "legacy-secret-0123456789")
    assert legacy.key_id == "legacy" and legacy.has_scope("model")


@pytest.mark.parametrize("env", [
    {"HS_API_KEYS": "alice:short:analyse"},                    # weak
    {"HS_API_KEYS": f"alice:{ALICE}:everything"},              # scope
    {"HS_API_KEYS": f"alice:{ALICE}:analyse;alice:{BOB}:analyse"},
    {"HS_API_KEYS": f"alice:{ALICE}:analyse;bob:{ALICE}:analyse"},
    {"HS_API_KEYS": "alice-no-colons"},
    {"HS_API_KEYS": f"bad id!:{ALICE}:analyse"},
])
def test_auth_config_fails_closed(env):
    with pytest.raises(ValueError):
        load_api_keys(env)


def test_hash_only_keys_file(tmp_path):
    path = tmp_path / "keys.json"
    path.write_text(json.dumps([{
        "id": "dave",
        "sha256": hashlib.sha256(ALICE.encode()).hexdigest(),
        "scopes": ["analyse"]}]))
    os.chmod(path, 0o600)
    records = load_api_keys({"HS_API_KEYS_FILE": str(path)})
    assert authenticate(records, ALICE).key_id == "dave"
    os.chmod(path, 0o644)
    with pytest.raises(ValueError, match="world-accessible"):
        load_api_keys({"HS_API_KEYS_FILE": str(path)})
    with pytest.raises(ValueError):
        load_api_keys({"HS_API_KEYS_FILE": str(tmp_path / "missing")})


# -- server scope enforcement + audit ----------------------------------------

def test_server_scopes_401_403_and_audit(caplog):
    cfg = Config.from_env({"HS_PORT": "0", "HS_API_KEYS": KEYS})
    server, base = serve(cfg)
    try:
        with caplog.at_level(logging.INFO,
                             logger="horizonseed_engine.server"):
            assert post(base, DOCS)[0] == 401
            assert post(base, DOCS, key="z" * 32)[0] == 401
            # carol has model but not analyse:
            assert post(base, DOCS, key=CAROL)[0] == 403
            status, body = post(base, DOCS, key=ALICE)
            assert status == 200
            assert body["meta"]["key_id"] == "alice"
            assert body["meta"]["extraction_mode"] == "offline"
            assert body["meta"]["model_identity"]["calls_made"] == 0
        audits = [json.loads(r.message) for r in caplog.records
                  if '"auth_audit"' in r.message]
        outcomes = [(a["key_id"], a["auth_outcome"]) for a in audits]
        assert (None, "rejected") in outcomes
        assert ("carol", "forbidden_scope") in outcomes
        assert ("alice", "authenticated") in outcomes
        for secret in (ALICE, BOB, CAROL):
            assert secret not in caplog.text
    finally:
        server.shutdown(); server.server_close()


def test_rate_limit_bucket_is_per_key_not_shared_ip():
    cfg = Config.from_env({"HS_PORT": "0", "HS_API_KEYS": KEYS,
                           "HS_RATE_LIMIT_PER_MINUTE": "1"})
    server, base = serve(cfg)
    try:
        assert post(base, DOCS, key=ALICE)[0] == 200
        assert post(base, DOCS, key=ALICE)[0] == 429
        assert post(base, DOCS, key=BOB)[0] == 200  # own bucket
    finally:
        server.shutdown(); server.server_close()


# -- model opt-in wiring ------------------------------------------------------

def model_env(**extra):
    env = {"HS_PORT": "0", "HS_API_KEYS": KEYS,
           "HS_MODEL_ENABLED": "1", "HS_MODEL_PROVIDER": "ollama",
           "HS_MODEL_NAME": "llama3.1:8b"}
    env.update(extra)
    return env


def fake_ollama(quotes, model="llama3.1:8b", calls=None):
    def transport(url, body, headers, timeout):
        if calls is not None:
            calls.append(json.loads(body))
        payload = {"model": model, "done_reason": "stop",
                   "message": {"role": "assistant",
                               "content": json.dumps({"quotes": quotes})},
                   "prompt_eval_count": 5, "eval_count": 2}
        return 200, json.dumps(payload).encode()
    return transport


MODEL_DOCS = dict(DOCS, options={"extraction": "model"})


def test_model_request_without_second_optin_fails_no_fallback():
    cfg = Config.from_env(model_env())  # extraction not enabled
    calls = []
    server, base = serve(cfg, fake_ollama([], calls=calls))
    try:
        status, body = post(base, MODEL_DOCS, key=BOB)
        assert status == 503
        assert body["error"]["code"] == "model_not_enabled"
        assert calls == []
        # analyse-only key cannot even ask:
        assert post(base, MODEL_DOCS, key=ALICE)[0] == 403
    finally:
        server.shutdown(); server.server_close()


def test_model_extraction_optin_identity_and_validator():
    cfg = Config.from_env(model_env(HS_MODEL_EXTRACTION_ENABLED="1"))
    quote = ("The target is production capacity of 100 units per "
             "year by 2028.")
    invented = "Production will definitely reach 999 units per year."
    calls = []
    server, base = serve(
        cfg, fake_ollama([quote, invented], calls=calls))
    try:
        # Offline request on a model-enabled server makes no call.
        status, body = post(base, DOCS, key=BOB)
        assert status == 200 and calls == []
        assert body["meta"]["model_identity"]["calls_made"] == 0
        status, body = post(base, MODEL_DOCS, key=BOB)
        assert status == 200, body
        assert body["meta"]["extraction_mode"] == "model"
        identity = body["meta"]["model_identity"]
        assert identity["identity_match"] is True
        assert identity["requested_model"] == "llama3.1:8b"
        assert identity["returned_model"] == "llama3.1:8b"
        assert identity["calls_made"] == len(calls) >= 1
        assert "local-model" in body["demo_label"]
        # Invented quote was validator-rejected, never a claim.
        assert body["extraction"]["rejection_reasons"]["unsupported"] >= 1
        assert all(invented != c["quote"] for c in body["claims"])
    finally:
        server.shutdown(); server.server_close()


def test_model_identity_mismatch_is_502_no_result():
    cfg = Config.from_env(model_env(HS_MODEL_EXTRACTION_ENABLED="1"))
    server, base = serve(cfg, fake_ollama([], model="other:1b"))
    try:
        status, body = post(base, MODEL_DOCS, key=BOB)
        assert status == 502
        assert body["error"]["code"] == "model_identity_mismatch"
        assert "candidate_pairs" not in body
    finally:
        server.shutdown(); server.server_close()


def test_model_budget_and_config_gates():
    with pytest.raises(ValueError):
        ModelConfig.from_env({"HS_MODEL_EXTRACTION_ENABLED": "1"})
    with pytest.raises(ValueError):
        ModelConfig.from_env({"HS_MODEL_MAX_CALLS_PER_REQUEST": "0"})
    cfg = Config.from_env(model_env(
        HS_MODEL_EXTRACTION_ENABLED="1",
        HS_MODEL_MAX_CALLS_PER_REQUEST="1"))
    # Two documents -> at least two chunks -> budget exceeded on call 2.
    server, base = serve(cfg, fake_ollama([]))
    try:
        status, body = post(base, MODEL_DOCS, key=BOB)
        assert status == 502
        assert body["error"]["code"] == "model_call_failed"
    finally:
        server.shutdown(); server.server_close()


@pytest.mark.parametrize("content", [
    "not json", '{"quotes": "x"}', '{"quotes": [1]}',
    '{"quotes": [], "extra": 1}', '["a"]',
])
def test_parse_quotes_strict(content):
    with pytest.raises(ModelCallError):
        parse_quotes(content, 500)


def test_parse_quotes_dedupes_and_keeps_overlength_for_validator():
    long_q = "x" * 600
    assert parse_quotes(json.dumps({"quotes": ["a", "a", long_q]}),
                        500) == ["a", long_q]


# -- supply-chain status guards ------------------------------------------------

def test_dockerfile_and_supply_chain_limitations_are_explicit():
    dockerfile = read("Dockerfile")
    readiness = read("docs", "PRODUCTION_READINESS.md")
    proof = read("docs", "CI_DOCKER_PROOF.md")
    assert "FROM python:3.12-slim" in dockerfile
    assert "HS_MODEL_EXTRACTION_ENABLED=0" in dockerfile
    # Never accept fabricated pin values: disclose each unpinned layer
    # and the evidence required before pinning it.
    assert "Supply chain partially pinned" in readiness
    assert "sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76" in dockerfile
    assert "apt Poppler remains unpinned" in readiness
    for item in ("Base image", "apt", "GitHub Actions", "Build backend"):
        assert item in proof
    assert "never invent a digest or SHA" in proof

def test_engine_ci_actions_and_test_dependency_are_honestly_labelled():
    ci = read(".github", "workflows", "engine-ci.yml")
    uses = re.findall(r"uses:\s*(\S+)", ci)
    assert uses, "engine-ci must use actions"
    assert all(re.fullmatch(r"actions/[a-z-]+@[0-9a-f]{40}", ref) for ref in uses)
    assert "upstream-verified full commit SHAs" in ci
    assert "tag-pinned, not SHA-pinned" not in ci
    assert "pytest==9.2.0" in ci

def test_pyproject_dependency_ranges_match_readiness_record():
    pyproject = read("pyproject.toml")
    assert 'requires = ["setuptools>=61"]' in pyproject
    assert 'test = ["pytest>=8,<10"]' in pyproject
    readiness = read("docs", "PRODUCTION_READINESS.md")
    assert "Build backend" in readiness

def test_compose_scoped_keys_and_model_defaults():
    compose = read("docker-compose.yml")
    assert 'HS_API_KEYS: "${HS_API_KEYS:-}"' in compose
    assert 'HS_MODEL_EXTRACTION_ENABLED: "${HS_MODEL_EXTRACTION_ENABLED:-0}"' \
        in compose
