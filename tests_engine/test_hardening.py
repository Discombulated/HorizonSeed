"""Production-hardening regression tests (server/Docker/CI/docs only).

Covers the 2026-12-17 hardening audit fixes: strict loopback detection,
IPv6 bind, clean bind failure, warning-level structured logs, duplicate
credential/Content-Type headers, the concurrency slot covering body read
(memory bound), packaging/compose/CI consistency, and stale-claim guards
in the docs (call cap 198/200, fresh validation 10/14, pairing recall
40%, Docker unverified locally, analysis not production-ready).

Static text assertions are used for Docker/CI/compose because CI installs
only pytest (no PyYAML) and the dev machine has no Docker binary: these
guard the reviewed configuration, they do not prove the image builds.
That proof is the engine-ci docker job.
"""
import http.client
import json
import logging
import os
import socket
import threading
import tomllib
import urllib.request

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
import sys
sys.path.insert(0, ROOT)
from horizonseed_engine import __version__  # noqa: E402
from horizonseed_engine import server as server_module  # noqa: E402
from horizonseed_engine.server import (Config, create_server,  # noqa: E402
                                       is_loopback_host, main)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def start(config):
    server = create_server(config)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, server.server_address[1]


# -- loopback / bind ----------------------------------------------------

@pytest.mark.parametrize("host", ["127.0.0.1", "127.1.2.3", "::1", "[::1]",
                                  "localhost", "LOCALHOST"])
def test_loopback_hosts(host):
    assert is_loopback_host(host)


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "192.168.1.1", "",
                                  # A hostname starting with 127. is not
                                  # loopback: DNS could resolve it publicly.
                                  "127.evil.example", "127.999.1.1",
                                  "localhost.evil.example"])
def test_non_loopback_hosts_fail_closed(host):
    assert not is_loopback_host(host)


def test_config_normalises_host_and_key():
    cfg = Config.from_env({"HS_HOST": " [::1] ",
                           "HS_API_KEY": "  test-key-value\n"})
    assert cfg.host == "::1"
    assert cfg.api_key == "test-key-value"
    # Whitespace-only key means unset (still fails closed non-loopback).
    assert Config.from_env({"HS_API_KEY": "   "}).api_key == ""


def test_ipv6_loopback_server_serves_health():
    try:
        server, port = start(Config(host="::1", port=0))
    except OSError:
        pytest.skip("IPv6 loopback unavailable on this machine")
    try:
        with urllib.request.urlopen(f"http://[::1]:{port}/health",
                                    timeout=5) as resp:
            assert resp.status == 200
            assert resp.headers["Connection"] == "close"
    finally:
        server.shutdown(); server.server_close()


def test_bind_failure_is_clean_exit_2(monkeypatch, capsys):
    monkeypatch.setenv("HS_HOST", "127.999.1.1")
    monkeypatch.setenv("HS_PORT", "18096")
    monkeypatch.setenv("HS_API_KEY", "test-key-value-0123456789")
    assert main() == 2
    err = capsys.readouterr().err
    assert "startup error" in err and "Traceback" not in err


def test_cli_help_does_not_crash(capsys):
    from horizonseed_engine.cli import main as cli_main
    with pytest.raises(SystemExit) as exc:
        cli_main(["--help"])
    assert exc.value.code == 0
    assert "6.06% > 5%" in capsys.readouterr().out


# -- logging --------------------------------------------------------------

def test_warning_log_level_is_honoured(caplog):
    with caplog.at_level(logging.WARNING,
                         logger="horizonseed_engine.server"):
        server_module._log("startup_warning", level="warning",
                           message="example")
        server_module._log("request", request_id="x", status=200)
    records = [json.loads(r.message) for r in caplog.records]
    # The warning survives WARNING level; the info request line does not.
    assert [r["event"] for r in records] == ["startup_warning"]
    assert records[0]["level"] == "warning" and records[0]["ts"]


# -- duplicate headers / concurrency slot --------------------------------

def _raw_request(port, headers, body=b"{}"):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.putrequest("POST", "/analyse")
    for name, value in headers:
        conn.putheader(name, value)
    conn.putheader("Content-Length", str(len(body)))
    conn.endheaders(body)
    resp = conn.getresponse()
    resp.read()
    conn.close()
    return resp.status


def test_duplicate_credential_and_content_type_headers_rejected():
    server, port = start(Config(port=0, api_key="test-key-value-0123456789"))
    try:
        # Even a correct key is rejected when sent twice (ambiguous).
        assert _raw_request(port, [
            ("Content-Type", "application/json"),
            ("Authorization", "Bearer test-key-value-0123456789"),
            ("Authorization", "Bearer test-key-value-0123456789")]) == 401
        assert _raw_request(port, [
            ("Content-Type", "application/json"),
            ("Content-Type", "application/json"),
            ("Authorization", "Bearer test-key-value-0123456789")]) == 400
    finally:
        server.shutdown(); server.server_close()


def test_busy_slot_rejects_before_body_is_read(monkeypatch):
    """Memory bound: with the single analysis slot held, a second request
    gets 503 from its headers alone, without the server reading (and
    buffering) its body first."""
    entered, release = threading.Event(), threading.Event()

    def blocking_analyse(docs, l_max=500, max_findings=10):
        entered.set()
        assert release.wait(timeout=10)
        return {"candidate_pairs": []}

    monkeypatch.setattr(server_module, "analyse_documents",
                        blocking_analyse)
    server, port = start(Config(port=0, max_concurrent=1))
    payload = json.dumps({"documents": [
        {"name": "a.txt", "text": "capacity will increase."}]}).encode()
    first = threading.Thread(
        target=_raw_request,
        args=(port, [("Content-Type", "application/json")], payload),
        daemon=True)
    try:
        first.start()
        assert entered.wait(timeout=5)
        # Headers only, body never sent: old code would block reading the
        # body until the 30 s socket timeout instead of answering 503.
        with socket.create_connection(("127.0.0.1", port), timeout=5) as s:
            s.sendall(b"POST /analyse HTTP/1.0\r\n"
                      b"Content-Type: application/json\r\n"
                      b"Content-Length: 1048576\r\n\r\n")
            chunks = []
            while True:  # server closes after the 503 (Connection: close)
                chunk = s.recv(4096)
                if not chunk:
                    break
                chunks.append(chunk)
            response = b"".join(chunks).decode("latin-1")
        assert " 503 " in response.splitlines()[0]
        assert "busy" in response
    finally:
        release.set()
        first.join(timeout=5)
        server.shutdown(); server.server_close()


# -- packaging / Docker / CI consistency ----------------------------------

def test_packaging_consistency_and_no_publish():
    pyproject = tomllib.loads(read("pyproject.toml"))
    project = pyproject["project"]
    assert project["version"] == __version__
    assert project["dependencies"] == []  # stdlib only
    assert "Private :: Do Not Upload" in project["classifiers"]
    compose = read("docker-compose.yml")
    assert f"horizonseed-engine:{__version__}" in compose


def test_docker_and_compose_hardening_static():
    dockerfile = read("Dockerfile")
    assert "USER 10001:10001" in dockerfile
    assert "HEALTHCHECK" in dockerfile
    assert not any(line.startswith("RUN") and "pip" in line
                   for line in dockerfile.splitlines())  # stdlib only
    dockerignore = read(".dockerignore")
    assert "**/__pycache__" in dockerignore  # nested stale bytecode excluded
    assert "**/*.py[cod]" in dockerignore
    compose = read("docker-compose.yml")
    assert "read_only: true" in compose
    assert "mode=1777" in compose       # UID 10001 can write PDF temp files
    assert "stop_grace_period: 150s" in compose  # > 120 s PDF budget
    assert "127.0.0.1:8000:8000" in compose      # localhost-bound publish
    assert 'HS_API_KEYS: "${HS_API_KEYS:-}"' in compose  # scoped keys
    assert 'HS_API_KEY: "${HS_API_KEY:?' in compose  # required single-key fallback
    assert "refuses to serve /analyse" in compose


def test_ci_covers_docker_compose_pdf_and_packaging():
    ci = read(".github", "workflows", "engine-ci.yml")
    assert "workflow_dispatch" in ci
    assert '"validation_fresh/**"' in ci  # fixture changes trigger tests
    assert "pip install ." in ci          # packaging smoke
    assert "docker compose up" in ci      # compose stack, not just docker run
    assert "pdf_base64" in ci             # PDF path inside the container
    assert "ReadonlyRootfs" in ci
    assert "93.94" in ci                 # pilot headline must not leak


# -- stale-claim guards -----------------------------------------------------

def test_docs_carry_current_cap_and_fresh_validation():
    for doc in (read("ENGINE_README.md"),
                read("docs", "PRODUCTION.md"),
                read("docs", "PRODUCTION_READINESS.md")):
        assert "198/200" in doc, "call cap must be current (198/200)"
        assert "20" in doc and "remain" in doc
        assert "10/14" in doc, "fresh validation headline missing"
        assert "40%" in doc or "40.0%" in doc  # pairing recall failure
    readme = read("ENGINE_README.md")
    # 120/200 was the rev1-time figure; it must not be presented as the
    # current cumulative total.
    assert "cumulative call cap used\n  120/200" not in readme


def test_docs_do_not_claim_production_ready_analysis():
    readiness = read("docs", "PRODUCTION_READINESS.md")
    assert "Not production-ready as an analysis product" in readiness
    assert "Docker build verified in GitHub Actions, not locally" in readiness
    assert "no Docker binary" in readiness
    production = read("docs", "PRODUCTION.md")
    assert "not\nvalidated" in production or "not validated" in production
    assert "no Docker binary" in production
    for blocker in ("G3", "IR2023", "analyst-labelled",
                    "nemotron-3.5-super-vl-120b-a12b"):
        assert blocker in readiness
