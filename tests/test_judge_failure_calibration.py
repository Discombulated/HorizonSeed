"""A provider failure must never be learned as a zero judge score."""
import importlib
import json
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load_app():
    runner_path = ROOT / "tools" / "run_horizonseed_llm_benchmark.py"
    spec = importlib.util.spec_from_file_location("_judge_test_runner", runner_path)
    runner = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(runner)
    runner._install_streamlit_mock()
    sys.modules.pop("app", None)
    return importlib.import_module("app")


def test_failed_judge_does_not_create_calibration_pair(monkeypatch):
    app = _load_app()
    state = app.ThreadSafeAPIState({}, 0, 0, 1000)
    card = app.InsightCard(
        "Test finding", "Description", "Historical anchor",
        "Why dangerous", "contradiction",
    )
    card._evidence_excerpt = "Exact source quote A. Exact source quote B."
    monkeypatch.setattr(app, "JUDGE_MODEL_ALT", "")
    monkeypatch.setattr(
        app, "make_api_call",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("judge unavailable")),
    )
    monkeypatch.setattr(app, "_apply_judge_evidence_gates", lambda insight, score: score)
    monkeypatch.setattr(
        app, "_record_judge_calibration",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("failed judge was calibrated")),
    )

    score = app.judge_card_quality(object(), card, state)

    assert score == 0.0
    assert card._judge_error and "judge unavailable" in card._judge_error
    assert card._calibrated_grade is None
    assert card._calibrated_pct is None
    assert card._llm_grade is None
    assert len(state.judge_failures) == 1



def test_successful_single_judge_clears_stale_batch_error(monkeypatch):
    from types import SimpleNamespace

    app = _load_app()
    state = app.ThreadSafeAPIState({}, 0, 0, 1000)
    card = app.InsightCard(
        "Test finding", "Description", "Historical anchor",
        "Why dangerous", "contradiction",
    )
    card._evidence_excerpt = "Exact source quote A. Exact source quote B."
    card._judge_batch_error = "batch endpoint returned malformed JSON"
    response = SimpleNamespace(choices=[SimpleNamespace(
        message=SimpleNamespace(content=json.dumps({
            "internal_grounding": 0,
            "logical_conflict": 0,
            "materiality": 0,
            "specificity": 0,
            "defensibility": 0,
        }))
    )])
    monkeypatch.setattr(app, "JUDGE_MODEL_ALT", "")
    monkeypatch.setattr(app, "make_api_call", lambda *a, **k: response)
    monkeypatch.setattr(app, "_apply_judge_evidence_gates", lambda insight, score: score)
    monkeypatch.setattr(app, "_record_judge_calibration", lambda *a, **k: None)

    score = app.judge_card_quality(object(), card, state)

    assert score == 0.0
    assert card._judge_error is None
    assert card._judge_batch_error is None
    assert state.judge_failures == []



def test_qualitative_verifier_disables_thinking_and_classifies_truncation(monkeypatch):
    from types import SimpleNamespace

    app = _load_app()
    state = app.ThreadSafeAPIState({}, 0, 0, 1000)
    quote_a = "The government will not provide backfill for allied security shortfalls."
    quote_b = "The government will provide backfill for allied security shortfalls."

    class Card:
        title = "Backfill commitment conflict"
        description = "The same actor appears to both provide and refuse backfill."
        why_dangerous = "The commitments may be incompatible."
        source_quote_a = quote_a
        source_quote_b = quote_b

    response = SimpleNamespace(
        id="chatcmpl-test-truncated",
        model=app.JUDGE_MODEL,
        created=1796472000,
        system_fingerprint="test-fingerprint",
        usage=SimpleNamespace(prompt_tokens=1200, completion_tokens=1100, total_tokens=2300),
        choices=[SimpleNamespace(
            index=0,
            finish_reason="length",
            message=SimpleNamespace(role="assistant", content=""),
        )],
    )
    captured = {}

    def fake_call(*args, **kwargs):
        captured.update(kwargs)
        return response

    monkeypatch.setattr(app, "make_api_call", fake_call)
    accepted, diagnostics = app._verify_qualitative_relation(
        Card(), quote_a + " " + quote_b, object(), state
    )

    assert accepted is False
    assert captured["extra_kwargs"] == app.CONTRADICTION_EXTRA
    assert diagnostics["reason"] == "model_response_incomplete"
    assert diagnostics["execution_status"] == "incomplete"
    assert diagnostics["failure_class"] == "truncated_model_response"
    envelope = diagnostics["response_diagnostics"]["response_envelope"]
    assert envelope["id"] == "chatcmpl-test-truncated"
    assert envelope["model"] == app.JUDGE_MODEL
    assert envelope["choices"][0]["finish_reason"] == "length"
    assert envelope["usage"]["completion_tokens"] == 1100


def test_kimi_red_team_uses_nvidia_kimi_instant_template(monkeypatch):
    app = _load_app()

    assert app.KIMI_MODEL == "moonshotai/kimi-k2.5"
    assert app._model_extra_kwargs(app.KIMI_MODEL) == {
        "chat_template_kwargs": {"thinking": False}
    }
    assert app._model_extra_kwargs(app.JUDGE_MODEL) == app.CONTRADICTION_EXTRA
