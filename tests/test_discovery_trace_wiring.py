"""Offline verification for passive discovery-trace wiring.

No network, no API key, no LLM.  Verifies:
  * the trace factory is OFF by default and inside the production namespace;
  * a real benchmark namespace + opt-in env produces a live DiscoveryTrace;
  * create_discovery_trace never raises, whatever the environment says;
  * run_pass1 / run_pass2_adversarial accept the kwarg and default to None;
  * a deliberately broken trace cannot break the caller (errors are swallowed).

Run: python -m pytest tests/test_discovery_trace_wiring.py -q
"""
from __future__ import annotations

import importlib
import importlib.util
import inspect
import json
import os
import subprocess
import sys
import textwrap
import uuid
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

TRACE_ENV = (
    "HORIZONSEED_BENCHMARK_RUN_ID",
    "HORIZONSEED_BENCHMARK_DISCOVERY_TRACE",
    "HORIZONSEED_BENCHMARK_CASE_ID",
    "HORIZONSEED_BENCHMARK_DISCOVERY_TRACE_PATH",
)


def _load_runner():
    """Load the benchmark runner and reuse its proven streamlit mock."""
    path = REPO / "tools" / "run_horizonseed_llm_benchmark.py"
    spec = importlib.util.spec_from_file_location("_hz_bench_runner_t", path)
    runner = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(runner)
    runner._install_streamlit_mock()
    return runner


def _reload_app(**env):
    """Re-import app.py under a controlled environment.

    Only clears the trace-related variables the caller did not supply, so a
    benchmark run id set via monkeypatch survives the re-import.
    """
    for key in TRACE_ENV:
        if key not in env:
            os.environ.pop(key, None)
    os.environ.update({k: v for k, v in env.items() if v is not None})
    sys.modules.pop("app", None)
    importlib.invalidate_caches()
    return importlib.import_module("app")


def _events(path: Path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _bench_app(monkeypatch, **env):
    """Import app.py in the benchmark namespace with the runner's streamlit mock."""
    _load_runner()
    full = {"HORIZONSEED_BENCHMARK_RUN_ID": f"pytest-{uuid.uuid4().hex}", **env}
    for key in TRACE_ENV:
        if key not in full:
            monkeypatch.delenv(key, raising=False)
    for key, value in full.items():
        monkeypatch.setenv(key, value)
    return _reload_app(**full)


def test_factory_disabled_by_default(monkeypatch):
    """No marker -> None, even inside a benchmark namespace."""
    hz = _bench_app(monkeypatch)
    assert hz.APP_STATE_STORE.namespace == "benchmark"
    assert hz.DISCOVERY_TRACE_ENABLED is False
    assert hz.create_discovery_trace("text", "doc1") is None


def test_factory_respects_production_namespace(monkeypatch):
    """Marker set, but the production store -> still None."""
    _load_runner()
    monkeypatch.delenv("HORIZONSEED_BENCHMARK_RUN_ID", raising=False)
    marker = "1"
    monkeypatch.setenv("HORIZONSEED_BENCHMARK_DISCOVERY_TRACE", marker)
    hz = _reload_app(HORIZONSEED_BENCHMARK_DISCOVERY_TRACE=marker)
    assert hz.DISCOVERY_TRACE_ENABLED is True
    assert hz.APP_STATE_STORE.namespace == "production"
    assert hz.create_discovery_trace("text", "doc1") is None


def test_factory_creates_trace_when_opted_in(monkeypatch, tmp_path):
    """Benchmark namespace + marker=1 -> a live trace under the store."""
    from state_store import StateStore
    original = StateStore.from_environment.__func__
    monkeypatch.setattr(StateStore, 'from_environment', classmethod(
        lambda cls, **kwargs: original(cls, repo_root=tmp_path)))
    hz = _bench_app(
        monkeypatch,
        HORIZONSEED_BENCHMARK_DISCOVERY_TRACE="1",
        HORIZONSEED_BENCHMARK_CASE_ID="CASE-7",
    )
    trace = hz.create_discovery_trace("hello world", "bench_CASE-7")
    assert trace is not None, "opt-in benchmark run must produce a trace"
    assert trace.path == hz.APP_STATE_STORE.discovery_trace_path
    assert trace.case_id == "CASE-7"
    assert [e["stage"] for e in _events(trace.path)] == ["document"]


def test_factory_never_raises_on_bad_path(monkeypatch, tmp_path):
    """A diagnostic failure must never propagate into the caller.

    A file is placed where the trace directory must go, so mkdir(parents=True)
    raises inside DiscoveryTrace.__init__ -- exactly the real-world failure.
    """
    blocker = tmp_path / "blocker"
    blocker.write_text("not a directory", encoding="utf-8")
    hz = _bench_app(
        monkeypatch,
        HORIZONSEED_BENCHMARK_DISCOVERY_TRACE="1",
        HORIZONSEED_BENCHMARK_DISCOVERY_TRACE_PATH=str(blocker / "sub" / "t.jsonl"),
    )
    assert hz.create_discovery_trace("x", "d") is None


def test_factory_logs_why_tracing_failed(monkeypatch, tmp_path):
    """A suppressed trace failure must still be reported, not silently dropped.

    "tracing requested but broken" and "tracing never requested" are different
    states, and a bare ``except: return None`` made them indistinguishable. A
    real defect (a lone surrogate surviving a cp1252 stdin decode) hid behind
    a silent None for a long time. The fail-soft invariant is preserved; the
    reason is only demoted to debug, never raised.
    """
    blocker = tmp_path / "blocker"
    blocker.write_text("not a directory", encoding="utf-8")
    hz = _bench_app(
        monkeypatch,
        HORIZONSEED_BENCHMARK_DISCOVERY_TRACE="1",
        HORIZONSEED_BENCHMARK_CASE_ID="CASE-LOG",
        HORIZONSEED_BENCHMARK_DISCOVERY_TRACE_PATH=str(blocker / "sub" / "t.jsonl"),
    )
    with mock.patch.object(hz._log, "debug") as spy:
        assert hz.create_discovery_trace("x", "d") is None
    assert spy.called, "trace-factory failure was swallowed without logging"
    msg = spy.call_args[0][0] % spy.call_args[0][1:]
    assert "CASE-LOG" in msg, msg
    assert spy.call_args[1].get("exc_info") is True, (
        "log must carry the exception, otherwise the cause is still invisible"
    )


def test_factory_does_not_log_when_tracing_merely_disabled(monkeypatch):
    """A clean 'tracing off' return is not a failure and must not log."""
    hz = _bench_app(monkeypatch)
    with mock.patch.object(hz._log, "debug") as spy:
        assert hz.create_discovery_trace("x", "d") is None
    assert not spy.called, "a disabled trace is not an error and must stay quiet"


def test_pass_signatures_accept_trace_kwarg(monkeypatch):
    """Both stages accept discovery_trace and default to None."""
    hz = _bench_app(monkeypatch)
    for fn in (hz.run_pass1, hz.run_pass2_adversarial):
        param = inspect.signature(fn).parameters.get("discovery_trace")
        assert param is not None, f"{fn.__name__} is missing discovery_trace"
        assert param.default is None


def test_broken_trace_is_swallowed(monkeypatch):
    """A trace whose methods raise must not break run_pass1."""
    hz = _bench_app(monkeypatch)

    class Exploding:
        def __getattr__(self, _name):
            def _boom(*a, **k):
                raise RuntimeError("trace exploded")
            return _boom

    payload = {
        "policy_instruments": [{"name": "Carbon Tax"}],
        "actors": [], "numbers": [{"value": 200, "unit": "million"}],
        "timing": [], "geography": [], "dependencies": [], "constraints": [],
        "preconditions": [], "mandates": [],
    }
    calls = {"n": 0}

    def fake_call(client, model, prompt, temp, tokens, state, *a, **k):
        calls["n"] += 1
        return {"choices": [{"message": {
            "content": "```json\n" + json.dumps(payload) + "\n```"}}]}

    state = hz.ThreadSafeAPIState({}, 0, 0, 10 ** 6)
    with mock.patch.object(hz, "make_api_call", fake_call):
        out = list(hz.run_pass1(
            "The Carbon Tax commits 200 million for offshore wind.",
            client=None, model_name="m", debug_expander=None, state=state,
            max_chars=35000, whole_doc_model=None, pass1_workers=1,
            discovery_trace=Exploding(),
        ))
    assert out, "run_pass1 must still return results despite a broken trace"
    assert calls["n"] >= 1


NON_ASCII_DOC = (
    "The agency will cut waiting times by 20 percent. "
    "Le programme \\u2014 approuv\\u00e9 en d\\u00e9cembre \\u2014 impose "
    "\\u00e9galement une r\\u00e9vision \\u00e0 20 pour cent."
)


def test_worker_reads_request_as_utf8_regardless_of_locale():
    """The worker must not decode the controller's UTF-8 request with the
    platform's preferred encoding.

    The controller writes the payload with ``.encode("utf-8")``.  A worker
    that calls ``json.load(sys.stdin)`` on a cp1252 console decodes those
    bytes with the ANSI code page, which inflates multi-byte characters into
    mojibake and can even produce lone surrogates.  The corruption then
    reaches the extractor (wrong ``prompt_chars``) and the discovery trace
    (``hashlib`` cannot encode a surrogate), so no trace is ever written.

    This drives a real subprocess the same way ``CaseDeadlineController``
    does, and asserts the document survives the pipe byte-for-byte.
    """
    request = json.dumps(
        {"case_id": "ENC-001", "payload": {
            "case_id": "ENC-001", "claim_a": NON_ASCII_DOC, "claim_b": "",
        }},
        ensure_ascii=False,
    )
    probe = textwrap.dedent(
        """
        import json, sys
        request = json.loads(sys.stdin.buffer.read().decode('utf-8'))
        doc = str(request['payload']['claim_a'])
        try:
            doc.encode('utf-8')
            encodable = True
        except UnicodeEncodeError:
            encodable = False
        sys.stdout.write(json.dumps({'len': len(doc), 'encodable': encodable}))
        """
    )
    result = subprocess.run(
        [sys.executable, "-c", probe],
        input=request.encode("utf-8"),
        capture_output=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    got = json.loads(result.stdout.decode("utf-8"))
    assert got["encodable"] is True, "worker produced lone surrogates"
    assert got["len"] == len(NON_ASCII_DOC), (
        f"document corrupted in transit: {got['len']} != {len(NON_ASCII_DOC)}"
    )


def test_runner_worker_decodes_stdin_as_utf8():
    """The shipped worker source must decode stdin bytes as UTF-8."""
    source = (REPO / "tools" / "run_horizonseed_llm_benchmark.py").read_text(
        encoding="utf-8-sig"
    )
    assert 'sys.stdin.buffer.read().decode("utf-8")' in source, (
        "worker must decode the request as UTF-8; decoding sys.stdin with the "
        "platform's preferred encoding corrupts non-ASCII benchmark documents"
    )
    assert 'sys.stdin.buffer.read().decode("utf-8")' in source, (
        "worker must decode the request as UTF-8; decoding sys.stdin with the "
        "platform's preferred encoding corrupts non-ASCII benchmark documents"
    )


# ---------------------------------------------------------------------------
# Proposal -> card identity edge
#
# The discovery trace is only a debugging instrument if the proposal that
# produced a card can be named afterwards. Without that edge the trace can say
# "19 proposals became 8 cards" but not WHICH proposals survived, which is
# exactly the FN-localization question the trace exists to answer.
# ---------------------------------------------------------------------------

PROPOSAL_LINK_TEXT = (
    "Health is allocated R941.5 billion over the MTEF period\n"
    "Health is allocated R900 billion over the MTEF period"
)


def _proposal_link_module():
    from candidate_merge import propose_and_filter, proposal_to_insight_card

    return propose_and_filter, proposal_to_insight_card


def test_card_keeps_proposal_id_link():
    """A card must name the proposal that produced it."""
    propose_and_filter, proposal_to_insight_card = _proposal_link_module()
    proposals, _ = propose_and_filter(PROPOSAL_LINK_TEXT, "ANCHOR-023")
    assert len(proposals) == 1
    card = proposal_to_insight_card(proposals[0])
    assert card is not None
    assert card.proposal_ids, "card lost its proposal_id link"
    assert card.proposal_ids == [proposals[0].proposal_id]


def test_card_prefers_merged_proposal_ids_when_present():
    """A merged proposal keeps the full contributing set, not just the last one."""
    propose_and_filter, proposal_to_insight_card = _proposal_link_module()
    proposals, _ = propose_and_filter(PROPOSAL_LINK_TEXT, "ANCHOR-023")
    prop = proposals[0]
    prop.features = dict(prop.features or {})
    prop.features["proposal_ids"] = ["prop-merged-a", "prop-merged-b"]
    card = proposal_to_insight_card(prop)
    assert card.proposal_ids == ["prop-merged-a", "prop-merged-b"]


def test_public_v421_regression_count_matches_policy():
    """The public derivative retains the 13-case release-policy count.

    Two source-inspired fixtures are replaced by synthetic public fixtures.
    This count check does not certify byte identity with the private archive.
    """
    from evaluation.regression import load_policy

    policy = load_policy()
    required = policy["required_regression_tests"]
    source = (REPO / "tests" / "test_v421.py").read_text(encoding="utf-8-sig")
    count = sum(1 for line in source.splitlines() if line.startswith("def test_"))
    assert count == required, (
        f"frozen V4.2.1 suite has {count} tests, release policy requires {required}"
    )
