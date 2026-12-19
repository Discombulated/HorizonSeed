"""Piece C security tests: disabled-by-default local/open-model client,
model-identity logging, /version + /openapi.json, UI/API polish guards,
and static Docker/CI/compose/docs hardening checks.

No test makes a network/model call: the transport is always a fake, and
the disabled-path tests assert the transport is never invoked.
"""
import json
import logging
import os
import sys
import threading
import urllib.request

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from horizonseed_engine.model_client import (  # noqa: E402
    ModelCallError, ModelClient, ModelClientDisabled, ModelConfig,
    ModelIdentityMismatch, identity_log_record)
from horizonseed_engine.server import Config, create_server  # noqa: E402

MESSAGES = [{"role": "user", "content": "secret document text here"}]


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def fake_transport(payload, status=200, capture=None):
    def transport(url, body, headers, timeout):
        if capture is not None:
            capture.update(url=url, body=json.loads(body),
                           headers=headers, timeout=timeout)
        return status, json.dumps(payload).encode()
    return transport


# -- disabled by default ---------------------------------------------------

def test_model_disabled_by_default_and_never_calls_transport():
    cfg = ModelConfig.from_env({})
    assert cfg.enabled is False and cfg.provider == ""
    assert cfg.public_status()["provider"] == "none"
    assert cfg.public_status()["extraction_enabled"] is False
    called = []
    client = ModelClient(cfg, transport=lambda *a: called.append(a))
    with pytest.raises(ModelClientDisabled):
        client.chat(MESSAGES)
    assert called == [] and client.calls_made == 0


def test_configured_but_disabled_still_refuses():
    cfg = ModelConfig.from_env({
        "HS_MODEL_PROVIDER": "ollama", "HS_MODEL_NAME": "llama3.1:8b"})
    assert cfg.enabled is False
    assert cfg.base_url == "http://127.0.0.1:11434"
    with pytest.raises(ModelClientDisabled):
        ModelClient(cfg, transport=fake_transport({})).chat(MESSAGES)


@pytest.mark.parametrize("env", [
    {"HS_MODEL_ENABLED": "1"},  # no provider/model
    {"HS_MODEL_ENABLED": "1", "HS_MODEL_PROVIDER": "ollama"},  # no model
    {"HS_MODEL_PROVIDER": "some-cloud"},
    {"HS_MODEL_PROVIDER": "ollama", "HS_MODEL_NAME": "a b"},
    {"HS_MODEL_PROVIDER": "ollama",
     "HS_MODEL_BASE_URL": "http://user:pass@127.0.0.1:11434"},
    {"HS_MODEL_PROVIDER": "ollama",
     "HS_MODEL_BASE_URL": "http://127.0.0.1:11434?key=abc"},
    {"HS_MODEL_PROVIDER": "ollama",
     "HS_MODEL_BASE_URL": "ftp://127.0.0.1:11434"},
    # Remote plain http, and remote at all without the explicit gate:
    {"HS_MODEL_PROVIDER": "openai-compatible",
     "HS_MODEL_BASE_URL": "http://models.example.com/v1",
     "HS_MODEL_ALLOW_REMOTE": "1"},
    {"HS_MODEL_PROVIDER": "openai-compatible",
     "HS_MODEL_BASE_URL": "https://models.example.com/v1"},
    {"HS_MODEL_TIMEOUT_SECONDS": "0"},
    {"HS_MODEL_TIMEOUT_SECONDS": "soon"},
])
def test_model_config_fails_closed(env):
    with pytest.raises(ValueError):
        ModelConfig.from_env(env)


def test_remote_https_requires_and_accepts_explicit_gate():
    cfg = ModelConfig.from_env({
        "HS_MODEL_ENABLED": "1", "HS_MODEL_PROVIDER": "openai-compatible",
        "HS_MODEL_NAME": "open-model-x",
        "HS_MODEL_BASE_URL": "https://models.example.com/v1",
        "HS_MODEL_ALLOW_REMOTE": "1"})
    assert cfg.endpoint_host == "models.example.com"
    # Public status never leaks the key or full URL.
    assert "models.example.com/v1" not in json.dumps(cfg.public_status())


# -- identity-checked calls via fake transport (no network) ----------------

def test_ollama_call_identity_match_and_log_record():
    cfg = ModelConfig.from_env({
        "HS_MODEL_ENABLED": "1", "HS_MODEL_PROVIDER": "ollama",
        "HS_MODEL_NAME": "llama3.1:8b"})
    capture = {}
    client = ModelClient(cfg, transport=fake_transport({
        "model": "llama3.1:8b", "done_reason": "stop",
        "message": {"role": "assistant", "content": "{}"},
        "prompt_eval_count": 10, "eval_count": 2}, capture=capture))
    content, record = client.chat(MESSAGES)
    assert content == "{}"
    assert capture["url"] == "http://127.0.0.1:11434/api/chat"
    assert capture["body"]["stream"] is False
    assert capture["body"]["options"]["temperature"] == 0
    assert record["identity_match"] is True
    assert record["requested_model"] == record["returned_model"]
    assert record["usage"] == {"prompt_eval_count": 10, "eval_count": 2}
    # Log record carries no prompt/document content.
    assert "secret document" not in json.dumps(record)


def test_openai_compatible_call_and_key_header_only():
    cfg = ModelConfig.from_env({
        "HS_MODEL_ENABLED": "1", "HS_MODEL_PROVIDER": "openai-compatible",
        "HS_MODEL_NAME": "qwen2.5:14b",
        "HS_MODEL_API_KEY": "local-test-key-not-real"})
    capture = {}
    client = ModelClient(cfg, transport=fake_transport({
        "model": "qwen2.5:14b",
        "choices": [{"message": {"content": "ok"},
                     "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 1,
                  "total_tokens": 4, "echo": "secret document"}},
        capture=capture))
    content, record = client.chat(MESSAGES)
    assert content == "ok"
    assert capture["url"].endswith("/v1/chat/completions")
    assert capture["headers"]["Authorization"] == \
        "Bearer local-test-key-not-real"
    assert "local-test-key" not in json.dumps(record)
    assert "secret document" not in json.dumps(record)
    assert "local-test-key" not in repr(cfg)


@pytest.mark.parametrize("returned", ["other-model:8b", None, ""])
def test_identity_mismatch_discards_content(returned):
    cfg = ModelConfig.from_env({
        "HS_MODEL_ENABLED": "1", "HS_MODEL_PROVIDER": "ollama",
        "HS_MODEL_NAME": "llama3.1:8b"})
    payload = {"message": {"content": "must be discarded"}}
    if returned is not None:
        payload["model"] = returned
    client = ModelClient(cfg, transport=fake_transport(payload))
    with pytest.raises(ModelIdentityMismatch):
        client.chat(MESSAGES)
    assert client.last_identity_record["identity_match"] is False


def test_http_error_and_empty_content_fail_closed():
    cfg = ModelConfig.from_env({
        "HS_MODEL_ENABLED": "1", "HS_MODEL_PROVIDER": "ollama",
        "HS_MODEL_NAME": "llama3.1:8b"})
    with pytest.raises(ModelCallError):
        ModelClient(cfg, transport=fake_transport(
            {"error": "secret document"}, status=500)).chat(MESSAGES)
    with pytest.raises(ModelCallError):
        ModelClient(cfg, transport=fake_transport({
            "model": "llama3.1:8b", "done_reason": "length",
            "message": {"content": ""}})).chat(MESSAGES)


def test_identity_log_record_is_metadata_only():
    cfg = ModelConfig.from_env({
        "HS_MODEL_PROVIDER": "ollama", "HS_MODEL_NAME": "m:1",
        "HS_MODEL_API_KEY": "never-log-this"})
    record = identity_log_record(cfg, "m:1", http_status=200)
    assert record["identity_match"] is True
    assert "never-log-this" not in json.dumps(record)


# -- server surface --------------------------------------------------------

def _serve(config):
    server = create_server(config)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def _get(url):
    with urllib.request.urlopen(url, timeout=5) as resp:
        return resp.status, resp.headers, resp.read().decode()


def test_version_openapi_ready_and_analyse_meta_identity():
    server, base = _serve(Config(port=0))
    try:
        _, _, body = _get(base + "/version")
        version = json.loads(body)
        assert version["extraction_mode"] == "offline"
        assert version["model"]["enabled"] is False
        assert version["model"]["extraction_enabled"] is False

        _, _, body = _get(base + "/openapi.json")
        spec = json.loads(body)
        assert "/analyse" in spec["paths"]
        assert "not" in spec["info"]["description"].lower()
        assert "93.94" not in body  # no pilot headline

        _, _, body = _get(base + "/ready")
        ready = json.loads(body)
        assert ready["checks"]["model_client"].startswith("none")
        assert ready["model"]["provider"] == "none"

        _, _, ui = _get(base + "/")
        assert "Model client: disabled by default" in ui
        assert 'id="maxfindings"' in ui and 'id="download"' in ui
        assert ui.index("Read this first") < ui.index('id="docs"')

        payload = json.dumps({"documents": [
            {"name": "a.txt",
             "text": "The target is production capacity of 100 units "
                     "per year by 2028."},
            {"name": "b.txt",
             "text": "Supply chain capacity is limited to 40 units "
                     "per year."}]}).encode()
        req = urllib.request.Request(
            base + "/analyse", data=payload, method="POST",
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            result = json.loads(resp.read())
        assert result["meta"]["extraction_mode"] == "offline"
        identity = result["meta"]["model_identity"]
        assert identity["calls_made"] == 0
        assert identity["returned_model"] is None
    finally:
        server.shutdown(); server.server_close()


def test_server_config_parses_model_env_and_logs_no_key(caplog):
    cfg = Config.from_env({
        "HS_MODEL_PROVIDER": "ollama", "HS_MODEL_NAME": "llama3.1:8b",
        "HS_MODEL_API_KEY": "never-log-this-key"})
    assert cfg.model.enabled is False  # configured != enabled
    server, base = _serve(Config(port=0, model=cfg.model))
    try:
        with caplog.at_level(logging.INFO,
                             logger="horizonseed_engine.server"):
            _get(base + "/ready")
        assert "never-log-this-key" not in caplog.text
    finally:
        server.shutdown(); server.server_close()
    with pytest.raises(ValueError):
        Config.from_env({"HS_MODEL_ENABLED": "1"})


# -- static hardening guards (Docker/CI/compose/docs) -----------------------

def test_compose_and_dockerfile_model_disabled_by_default():
    compose = read("docker-compose.yml")
    assert 'HS_MODEL_ENABLED: "${HS_MODEL_ENABLED:-0}"' in compose
    assert "HS_MODEL_ALLOW_REMOTE" in compose
    dockerfile = read("Dockerfile")
    assert "HS_MODEL_ENABLED=0" in dockerfile
    assert "USER 10001:10001" in dockerfile


def test_ci_proof_steps_present():
    ci = read(".github", "workflows", "engine-ci.yml")
    assert "pytest==9.2.0" in ci            # exact, locally verified pin
    assert "sha256sum" in ci                # proof fingerprints recorded
    assert "RepoDigests" in ci              # base/image digest recorded
    assert "/version" in ci and "/openapi.json" in ci
    assert "docs/REVERSE_PROXY_TLS.md" in ci
    assert "docs/RELEASE_CHECKLIST.md" in ci
    assert "permissions:\n  contents: read" in ci


def test_release_and_owner_docs_exist_with_blockers():
    release = read("docs", "RELEASE_CHECKLIST.md")
    for needle in ("198/200", "G3", "IR2023", "Docker", "digest",
                   "not production-ready", "rollback"):
        assert needle.lower() in release.lower(), needle
    owner = read("docs", "OWNER_DECISIONS_IR2023.md")
    for needle in ("freeze", "held-out", "protocol", "sign",
                   "no freeze is approved"):
        assert needle.lower() in owner.lower(), needle
    proxy = read("docs", "REVERSE_PROXY_TLS.md")
    for needle in ("Strict-Transport-Security", "HS_API_KEY",
                   "X-Forwarded-For", "client_max_body_size"):
        assert needle in proxy, needle
    proof = read("docs", "CI_DOCKER_PROOF.md")
    assert "engine-ci" in proof and "digest" in proof.lower()
