"""HTTP layer tests: real server on an ephemeral port, stdlib client.

Covers health/ready/UI, analyse (text + PDF), auth, rate limiting, size
limits, error envelope, security headers, schema strictness (no server
paths), config parsing, and the no-egress / no-content-in-logs rules.
"""
import base64
import json
import logging
import os
import shutil
import sys
import threading
import time
import urllib.error
import urllib.request

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from horizonseed_engine import ingestion
from horizonseed_engine.pdf import write_pdf
from horizonseed_engine.server import Config, RateLimiter, create_server

DOC_A = ("National Strategy. The government will achieve domestic "
         "semiconductor independence by 2028. The National Semiconductor "
         "Board target is semiconductor production capacity of 100 units "
         "per year by 2028.")
DOC_B = ("Implementation Review. Energy capacity is limited and the grid "
         "cannot support planned production. The National Semiconductor "
         "Board states semiconductor production capacity is limited to "
         "40 units per year through 2028.")


def start(config):
    server = create_server(config)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


@pytest.fixture()
def base():
    server, url = start(Config(port=0))
    yield url
    server.shutdown(); server.server_close()


def call(url, method="GET", body=None, headers=None, raw=None):
    data = raw if raw is not None else (
        json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(url, data=data, method=method,
                                 headers=headers or {})
    if data is not None and "Content-Type" not in (headers or {}):
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, dict(resp.headers), resp.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read().decode()


def analyse_payload():
    return {"documents": [{"name": "strategy.txt", "text": DOC_A},
                          {"name": "reality.txt", "text": DOC_B}]}


def test_health_ready_and_security_headers(base):
    status, headers, body = call(base + "/health")
    assert status == 200 and json.loads(body)["status"] == "ok"
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    assert headers["X-Request-ID"]
    status, _, body = call(base + "/ready")
    ready = json.loads(body)
    assert status == 200 and ready["status"] == "ready"
    assert ready["checks"]["model_client"].startswith("none")
    assert "demo" in ready["demo_label"]


def test_ui_limitations_first_and_upload_controls(base):
    status, headers, body = call(base + "/")
    assert status == 200 and "text/html" in headers["Content-Type"]
    assert "Read this first — Limitations" in body
    assert body.index("Limitations") < body.index("Run analysis")
    assert "DEMO ONLY" in body and "not findings" in body
    assert 'type="file"' in body and "pdf_base64" in body
    assert "localStorage" not in body  # API key kept in page memory only


def test_analyse_text_multi_doc(base):
    status, headers, body = call(base + "/analyse", "POST", analyse_payload())
    result = json.loads(body)
    assert status == 200
    assert result["demo_label"] == "demo, offline extractor, heuristic pairing"
    assert result["limitations"] and "DEMO ONLY" in result["limitations"][0]
    assert len(result["documents"]) == 2
    assert result["documents"][0]["source_path"].startswith("<submitted:")
    assert result["candidate_pairs"], "expected a heuristic candidate pair"
    ev = result["candidate_pairs"][0]["evidence"][0]
    assert ev["quote"] and isinstance(ev["start"], int) and ev["end"] > ev["start"]
    assert result["meta"]["request_id"] == headers["X-Request-ID"]
    # No pilot headline metrics are ever reported.
    assert "valid_rate" not in body and "g4_union" not in body


def test_request_id_echoed_when_valid(base):
    _, headers, _ = call(base + "/health", headers={"X-Request-ID": "test-123"})
    assert headers["X-Request-ID"] == "test-123"
    _, headers, _ = call(base + "/health",
                         headers={"X-Request-ID": "bad id with spaces!"})
    assert headers["X-Request-ID"] != "bad id with spaces!"


def test_auth_required_when_key_configured():
    server, url = start(Config(port=0, api_key="s3cret-test-key"))
    try:
        status, headers, body = call(url + "/analyse", "POST", analyse_payload())
        assert status == 401
        assert json.loads(body)["error"]["code"] == "unauthorised"
        assert headers["WWW-Authenticate"] == "Bearer"
        status, _, _ = call(url + "/analyse", "POST", analyse_payload(),
                            {"Authorization": "Bearer wrong"})
        assert status == 401
        status, _, _ = call(url + "/analyse", "POST", analyse_payload(),
                            {"Authorization": "Bearer s3cret-test-key"})
        assert status == 200
        status, _, _ = call(url + "/analyse", "POST", analyse_payload(),
                            {"X-API-Key": "s3cret-test-key"})
        assert status == 200
        # Health stays open and minimal.
        assert call(url + "/health")[0] == 200
    finally:
        server.shutdown(); server.server_close()


def test_rate_limit_per_ip():
    server, url = start(Config(port=0, rate_limit_per_minute=2))
    try:
        assert call(url + "/analyse", "POST", analyse_payload())[0] == 200
        assert call(url + "/analyse", "POST", analyse_payload())[0] == 200
        status, headers, body = call(url + "/analyse", "POST", analyse_payload())
        assert status == 429 and int(headers["Retry-After"]) >= 1
        assert json.loads(body)["error"]["code"] == "rate_limited"
        assert call(url + "/health")[0] == 200  # health not rate limited
    finally:
        server.shutdown(); server.server_close()


def test_rate_limiter_window_unit():
    now = [1000.0]
    limiter = RateLimiter(2, clock=lambda: now[0])
    assert limiter.check("1.2.3.4")[0] and limiter.check("1.2.3.4")[0]
    allowed, retry = limiter.check("1.2.3.4")
    assert not allowed and retry >= 1
    assert limiter.check("5.6.7.8")[0]  # other IP unaffected
    now[0] += 61
    assert limiter.check("1.2.3.4")[0]


def test_body_and_document_size_limits():
    server, url = start(Config(port=0, max_body_bytes=2048, max_doc_chars=500,
                               max_documents=2))
    try:
        big = {"documents": [{"name": "a", "text": "word " * 2000}]}
        status, _, body = call(url + "/analyse", "POST", big)
        assert status == 413
        assert json.loads(body)["error"]["code"] in (
            "body_too_large", "document_too_large")
        many = {"documents": [{"name": str(i), "text": DOC_A} for i in range(3)]}
        assert call(url + "/analyse", "POST", many)[0] == 413
    finally:
        server.shutdown(); server.server_close()


@pytest.mark.parametrize("payload,code", [
    ({"documents": []}, "invalid_request"),
    ({"documents": [{"name": "a"}]}, "invalid_request"),
    ({"documents": [{"name": "a", "text": DOC_A, "pdf_base64": "eA=="}]},
     "invalid_request"),
    ({"documents": [{"name": "a", "path": "/etc/passwd"}]}, "invalid_request"),
    ({"documents": [{"name": "a", "pdf_path": "demo/x.pdf"}]}, "invalid_request"),
    ({"documents": [{"name": "a", "url": "https://example.com/x"}]},
     "invalid_request"),
    ({"documents": [{"name": "a", "text": "   "}]}, "invalid_request"),
    ({"documents": [{"name": "a", "text": DOC_A}], "options": {"max_findings": 0}},
     "invalid_request"),
    ({"documents": [{"name": "a", "text": DOC_A}], "options": {"l_max": True}},
     "invalid_request"),
    ({"documents": [{"name": "a", "text": DOC_A}], "surprise": 1},
     "invalid_request"),
])
def test_schema_strictness(base, payload, code):
    status, _, body = call(base + "/analyse", "POST", payload)
    assert status == 400
    err = json.loads(body)["error"]
    assert err["code"] == code and err["request_id"] and err["message"]


def test_invalid_json_and_content_type_and_methods(base):
    status, _, body = call(base + "/analyse", "POST", raw=b"{not json")
    assert status == 400 and json.loads(body)["error"]["code"] == "invalid_json"
    status, _, body = call(base + "/analyse", "POST", raw=b"{}",
                           headers={"Content-Type": "text/plain"})
    assert status == 415
    status, headers, body = call(base + "/analyse", "GET")
    assert status == 405 and headers["Allow"] == "POST"
    status, _, body = call(base + "/nope")
    assert status == 404 and json.loads(body)["error"]["code"] == "not_found"
    status, _, _ = call(base + "/health", "POST", {})
    assert status == 405


@pytest.mark.skipif(not shutil.which("pdftotext"),
                    reason="pdftotext (poppler-utils) not installed")
def test_analyse_pdf_base64_multi_doc(base, tmp_path):
    pdf_path = tmp_path / "strategy.pdf"
    write_pdf(str(pdf_path), "Strategy", [("Target",
              "The target is production capacity of 100 units per year by 2028. "
              "The government will achieve domestic semiconductor independence by 2028.")])
    encoded = base64.b64encode(pdf_path.read_bytes()).decode()
    payload = {"documents": [{"name": "strategy.pdf", "pdf_base64": encoded},
                             {"name": "reality.txt", "text": DOC_B}]}
    status, _, body = call(base + "/analyse", "POST", payload)
    result = json.loads(body)
    assert status == 200, body
    assert result["documents"][0]["chars"] > 50
    assert any("100 units" in c["quote"] for c in result["claims"])


def test_pdf_rejections(base):
    not_pdf = base64.b64encode(b"plain text, not a pdf").decode()
    status, _, body = call(base + "/analyse", "POST",
                           {"documents": [{"name": "x.pdf",
                                           "pdf_base64": not_pdf}]})
    assert status == 422 and json.loads(body)["error"]["code"] == "pdf_unparseable"
    status, _, body = call(base + "/analyse", "POST",
                           {"documents": [{"name": "x.pdf",
                                           "pdf_base64": "!!!not-base64!!!"}]})
    assert status == 400


def test_pdftotext_invocation_is_argv_with_timeout(monkeypatch, tmp_path):
    """Mock-level check that runs even where poppler is absent: argv list
    (no shell), -layout, hard timeout, stderr not propagated."""
    seen = {}

    class Proc:
        returncode = 0

        def wait(self, timeout=None):
            return 0

        def kill(self):
            pass

    def fake_popen(argv, **kw):
        seen["argv"], seen["kw"] = argv, kw
        kw["stdout"].write(b"Page one text here.\fPage two text here.\f")
        kw["stdout"].flush()
        return Proc()

    monkeypatch.setattr(ingestion.shutil, "which", lambda _: "/usr/bin/pdftotext")
    monkeypatch.setattr(ingestion.subprocess, "Popen", fake_popen)
    doc = ingestion.document_from_pdf_bytes("My Doc.pdf", b"%PDF-1.4 fake")
    assert seen["argv"][:4] == ["pdftotext", "-layout", "-enc", "UTF-8"]
    assert "shell" not in seen["kw"]
    assert seen["kw"]["stderr"] is ingestion.subprocess.DEVNULL
    assert doc.page_of(0) == 1 and doc.provenance()["pages"] == 2
    assert doc.source_path == "<submitted:My Doc.pdf>"
    # Temp file was cleaned up.
    assert not os.path.exists(seen["argv"][4])


def test_submitted_name_cannot_escape():
    doc = ingestion.document_from_text("../../etc/passwd", DOC_A)
    assert doc.title == "passwd" and "/" not in doc.doc_id
    taken = set()
    a = ingestion.document_from_text("same.txt", DOC_A, taken=taken)
    b = ingestion.document_from_text("same.txt", DOC_B, taken=taken)
    assert a.doc_id != b.doc_id


def test_config_from_env():
    cfg = Config.from_env({"HS_PORT": "9001", "HS_API_KEY": "k",
                           "HS_RATE_LIMIT_PER_MINUTE": "5"})
    assert cfg.port == 9001 and cfg.api_key == "k"
    assert cfg.rate_limit_per_minute == 5 and cfg.host == "127.0.0.1"
    with pytest.raises(ValueError):
        Config.from_env({"HS_PORT": "not-a-port"})
    with pytest.raises(ValueError):
        Config.from_env({"HS_MAX_DOCUMENTS": "0"})
    with pytest.raises(ValueError):
        Config.from_env({"HS_LOG_LEVEL": "CHATTY"})


def test_no_network_egress_code_in_server():
    src = open(os.path.join(os.path.dirname(__file__), "..",
                            "horizonseed_engine", "server.py")).read()
    for banned in ("urllib.request", "urlopen", "requests.", "http.client",
                   "socket.create_connection", "NVIDIA", "api_key = \"sk-"):
        assert banned not in src, banned


def test_logs_contain_no_document_text_or_key(caplog):
    server, url = start(Config(port=0, api_key="log-test-key"))
    try:
        with caplog.at_level(logging.INFO, logger="horizonseed_engine.server"):
            status, _, _ = call(url + "/analyse", "POST", analyse_payload(),
                                {"Authorization": "Bearer log-test-key"})
            # Request log is emitted by handler thread after response; wait for it.
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and '"event":"request"' not in caplog.text:
                time.sleep(0.01)
        assert status == 200
        assert "semiconductor independence" not in caplog.text
        assert "log-test-key" not in caplog.text
        lines = [json.loads(r.message) for r in caplog.records
                 if r.message.startswith("{")]
        assert any(x["event"] == "analyse" for x in lines)
        assert any(x["event"] == "request" and x["status"] == 200 for x in lines)
    finally:
        server.shutdown(); server.server_close()
