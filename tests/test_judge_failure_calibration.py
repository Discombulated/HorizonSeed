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



def test_publication_floor_is_uniform_and_retains_below_floor(monkeypatch):
    app = _load_app()
    # No finding class, verification state, or evidence-strength exception is
    # passed to this classifier: the same floor applies to every candidate.
    assert app.classify_publication_status(0.4725, floor=0.40) == "shipped"
    assert app.classify_publication_status(0.20, floor=0.40) == "below_floor_retained"
    assert app.classify_publication_status(0.3999, floor=0.40) == "below_floor_retained"
    assert app.classify_publication_status(0.40, floor=0.40) == "shipped"


def test_missing_or_failed_judge_is_unscored_not_zero_or_shipped():
    app = _load_app()
    assert app.classify_publication_status(None, floor=0.40) == "unscored"
    assert app.classify_publication_status(0.0, judge_error="timeout", floor=0.40) == "unscored"
