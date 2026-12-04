"""Pass 1 transport and malformed-output failures must be explicit."""
import importlib
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load_app():
    runner_path = ROOT / "tools" / "run_horizonseed_llm_benchmark.py"
    spec = importlib.util.spec_from_file_location("_pass1_test_runner", runner_path)
    runner = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(runner)
    runner._install_streamlit_mock()
    sys.modules.pop("app", None)
    return importlib.import_module("app")


def test_pass1_provider_failure_is_returned_as_chunk_error(monkeypatch):
    app = _load_app()
    state = app.ThreadSafeAPIState({}, 0, 0, 1000)
    monkeypatch.setattr(app, "make_api_call", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("provider unavailable")))
    monkeypatch.setattr(app.time, "sleep", lambda *_: None)

    results = list(app.run_pass1(
        "A short policy document.", object(), app.DEFAULT_EXTRACTION_MODEL,
        None, state, retries=1, pass1_workers=1,
    ))

    assert len(results) == 1
    _, _, _, error, parsed = results[0]
    assert parsed is None
    assert error and "provider unavailable" in error


def test_pass1_malformed_json_is_not_a_successful_empty_extraction(monkeypatch):
    app = _load_app()
    state = app.ThreadSafeAPIState({}, 0, 0, 1000)
    response = SimpleNamespace(choices=[SimpleNamespace(
        message=SimpleNamespace(content="This is not JSON.")
    )])
    monkeypatch.setattr(app, "make_api_call", lambda *a, **k: response)
    monkeypatch.setattr(app.time, "sleep", lambda *_: None)

    results = list(app.run_pass1(
        "A short policy document.", object(), app.DEFAULT_EXTRACTION_MODEL,
        None, state, retries=1, pass1_workers=1,
    ))

    assert len(results) == 1
    _, _, _, error, parsed = results[0]
    assert parsed is None
    assert error and "Invalid or empty JSON" in error
