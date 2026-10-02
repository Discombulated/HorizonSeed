from pathlib import Path
import sys, json
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stage_trace import StageTrace, append_trace_jsonl

def test_stage_trace_roundtrip(tmp_path):
    p = tmp_path / "trace.jsonl"
    t = StageTrace("CASE-1")
    t.record("numeric_proposer", count=3, kept=2, rejected=1, proposer_ids=["a","b"])
    t.record("relation_gate", count=2, kept=1, rejected=1, rejected_relations=["funds"])
    t.terminate("relation_gate", "non-contradictory relation")
    append_trace_jsonl(p, t)
    row = json.loads(p.read_text(encoding="utf-8"))
    assert row["case_id"] == "CASE-1"
    assert row["stages"]["relation_gate"]["kept"] == 1
    assert row["terminal_stage"] == "relation_gate"