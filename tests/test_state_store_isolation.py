"""Regression tests for benchmark/production persistence isolation."""
from __future__ import annotations

import hashlib
import importlib.util
import os
from pathlib import Path
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest import mock


REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from state_store import StateStore  # noqa: E402


def _load_benchmark_app(monkeypatch):
    """Import app under the same headless mock used by the LLM benchmark."""
    run_id = f"pytest-{uuid.uuid4().hex}"
    monkeypatch.setenv("HORIZONSEED_BENCHMARK_RUN_ID", run_id)
    store = StateStore.benchmark(REPO, run_id=run_id)

    runner_path = REPO / "tools" / "run_horizonseed_llm_benchmark.py"
    spec = importlib.util.spec_from_file_location("_hz_benchmark_runner_test", runner_path)
    runner = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(runner)
    runner._install_streamlit_mock()

    sys.modules.pop("app", None)
    import app  # noqa: PLC0415

    assert app.APP_STATE_STORE.root == store.root
    return app, store


def _fingerprint(path: Path) -> str:
    if not path.exists():
        return "<absent>"
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_state_store_rejects_unsafe_or_shared_benchmark_ids(tmp_path):
    assert StateStore.benchmark(tmp_path, "case-A").root == (
        tmp_path / "benchmark" / "runs" / "case-A"
    ).resolve()
    assert StateStore.benchmark(tmp_path, "other").root != (
        StateStore.benchmark(tmp_path, "first").root
    )
    for bad in ("../escape", "bad/id", "", " "):
        try:
            StateStore.benchmark(tmp_path, bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"unsafe benchmark run id accepted: {bad!r}")


def test_benchmark_calibration_is_concurrent_and_production_is_unchanged(monkeypatch):
    production = StateStore.production(REPO)
    production_paths = list(production.paths().values())
    before = {path: _fingerprint(path) for path in production_paths}
    app, store = _load_benchmark_app(monkeypatch)

    # Force the sampled independent-grade write in the calibration wrapper.
    with mock.patch.object(app.random, "random", return_value=0.0), \
         mock.patch.object(app, "grade_card_llm", return_value=8.0):
        card = app.InsightCard("t", "d", "", "w", "value_tension")
        app._record_judge_calibration(
            object(), card, object(), 0.5,
            state_store=store,
        )

    # Direct persistence is lock-protected and must also remain inside the store.
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(
            lambda i: app._record_calibration_pair(
                i / 20.0, 5.0 + (i % 5), state_store=store
            ),
            range(20),
        ))

    lines = store.calibration_pairs_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 21
    assert store.calibration_model_path.exists()
    assert after_fingerprints(before) == before
    store.cleanup()


def after_fingerprints(before):
    return {path: _fingerprint(path) for path in before}


def test_batch_and_fallback_judge_forward_state_store(monkeypatch):
    app, store = _load_benchmark_app(monkeypatch)

    def card(title):
        value = app.InsightCard(title, "d", "", "w", "value_tension")
        value._evidence_excerpt = "The plan commits to 100 units by 2030."
        return value

    response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=(
            '{"1":{"internal_grounding":80,"logical_conflict":80,'
            '"materiality":80,"specificity":80,"defensibility":80}}'
        )))]
    )
    forwarded = []
    with mock.patch.object(app, "make_api_call", return_value=response), \
         mock.patch.object(
             app, "_record_judge_calibration",
             side_effect=lambda *a, **kw: forwarded.append(kw["state_store"]),
         ):
        app.judge_cards_batch(object(), [card("batch")], object(), state_store=store)
    assert forwarded == [store]

    forwarded.clear()
    with mock.patch.object(
        app, "make_api_call",
        return_value=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
            content="not json"
        ))]),
    ), mock.patch.object(
        app, "judge_card_quality",
        side_effect=lambda *a, **kw: forwarded.append(kw["state_store"]) or 0.0,
    ):
        app.judge_cards_batch(object(), [card("fallback")], object(), state_store=store)
    assert forwarded == [store]
    store.cleanup()


def test_legacy_judge_weighting_contract(monkeypatch):
    app, store = _load_benchmark_app(monkeypatch)
    try:
        blended_low = app.InsightCard("blended", "d", "", "w", "value_tension")
        blended_low._confidence_score = 100.0
        blended_low._judge_score = 0.0
        app.apply_judge_weighting([blended_low], judge_weight=0.40)
        assert abs(blended_low._confidence_score - 60.0) < 1e-6
        assert blended_low.confidence == "medium"

        blended_high = app.InsightCard("high", "d", "", "w", "value_tension")
        blended_high._confidence_score = 100.0
        blended_high._judge_score = 1.0
        app.apply_judge_weighting([blended_high])
        assert abs(blended_high._confidence_score - 100.0) < 1e-6
        assert blended_high.confidence == "high"

        unchanged = app.InsightCard("unchanged", "d", "", "w", "value_tension")
        unchanged._confidence_score = 100.0
        unchanged.confidence = "high"
        app.apply_judge_weighting([unchanged])
        assert unchanged._confidence_score == 100.0
        assert unchanged.confidence == "high"
    finally:
        store.cleanup()
