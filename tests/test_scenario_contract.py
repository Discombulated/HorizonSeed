"""Scenario output must satisfy the declared output contract."""
import importlib
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load_app():
    runner_path = ROOT / "tools" / "run_horizonseed_llm_benchmark.py"
    spec = importlib.util.spec_from_file_location("_scenario_test_runner", runner_path)
    runner = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(runner)
    runner._install_streamlit_mock()
    sys.modules.pop("app", None)
    return importlib.import_module("app")


def test_invalid_scenario_json_is_not_reported_as_success(monkeypatch):
    app = _load_app()
    state = app.ThreadSafeAPIState({}, 0, 0, 1000)
    card = app.InsightCard("Test scenario", "Description", "", "Why dangerous", "contradiction")
    response = SimpleNamespace(choices=[SimpleNamespace(
        message=SimpleNamespace(content='{"failure_actors": []}')
    )])
    monkeypatch.setattr(app, "make_api_call", lambda *a, **k: response)

    assert app.run_pass3_scenario(object(), card, state) is False
    assert card._scenario_status == "failed"
    assert "failure_actors" in card._scenario_error
    assert len(state.scenario_failures) == 1


def test_scenario_contract_accepts_complete_output():
    app = _load_app()
    payload = {
        "failure_actors": ["Agency A", "Agency B"],
        "timing_window": "Q3 2027",
        "causal_chain": ["Step one", "Step two", "Step three"],
        "third_order_effect": "A wider system consequence",
    }
    assert app._scenario_payload_error(payload) is None
    assert app._scenario_payload_error({"failure_actors": []}) is not None



def test_failed_scenario_is_visible_in_card_rendering():
    app = _load_app()
    card = SimpleNamespace(
        failure_actors=[], timing_window="", causal_chain=[],
        third_order_effect="", _scenario_status="failed",
    )
    rendered = app.render_scenario_html(card)
    assert "Scenario unavailable" in rendered
    assert "No scenario claims are available" in rendered
