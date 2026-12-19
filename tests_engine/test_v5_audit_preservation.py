"""V5 audit preservation: rejected candidates + pre-truncation count."""
import glob
from horizonseed_engine.pipeline import analyse

def _demo():
    return analyse(sorted(glob.glob("demo/*.txt"))[:2], max_findings=1)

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
