"""V5 audit preservation: rejected candidates + pre-truncation count."""
from pathlib import Path
from horizonseed_engine.pipeline import analyse
from horizonseed_engine.report import render_html

def _demo():
    base = Path(__file__).parent / "fixtures"
    return analyse([base / "explicit_strategy.txt", base / "explicit_review.txt"], max_findings=1)

def test_counts_and_rejected_preserved():
    r = _demo()
    assert r["finding_count"] == len(r["findings"]) == 1
    assert r["candidate_count_pre_truncation"] >= r["finding_count"]
    assert r["rejected_candidate_count"] == len(r["rejected_candidates"]) > 0
    for f in r["rejected_candidates"]:
        assert f["label"] == "unsupported"
        assert f["incompatibility"]["gates"]
        assert f["reasons"]
        assert len(f["evidence"]) == 2

def test_rank_pre_truncation():
    r = _demo()
    assert r["findings"][0]["rank_pre_truncation"] == 1


def test_zero_limit_preserves_pre_truncation_count_and_rejections():
    base = Path(__file__).parent / "fixtures"
    r = analyse([base / "explicit_strategy.txt", base / "explicit_review.txt"], max_findings=0)
    assert r["findings"] == []
    assert r["candidate_count_pre_truncation"] >= 1
    assert r["rejected_candidate_count"] == len(r["rejected_candidates"]) > 0
    html = render_html(r)
    assert "Rejected candidate pairs" in html
    assert r["rejected_candidates"][0]["reasons"][0] in html
