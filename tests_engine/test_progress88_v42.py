"""Progress 88 / v42: aggregate additivity honesty, dedup, zero cap."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.discovery import run_discovery


def test_equal_value_distinct_subjects_aggregate():
    agg = ("Alpha requires an additional 30 tonnes of steel in "
           "France in 2030. Beta requires an additional 30 "
           "tonnes of steel in France in 2030. Steel is capped "
           "at 50 tonnes in France in 2030.")
    r = run_discovery([("d", agg)])
    assert [a["classification"] for a in
            r["aggregate_findings"]] == \
        ["CONDITIONAL_INCOMPATIBILITY"]


def test_zero_cap_strict_json():
    r = run_discovery([("d",
        "Alpha requires 100 tonnes of steel in France in 2030. "
        "Steel is capped at 0 tonnes in France in 2030.")])
    json.dumps(r["analyst_queue"], allow_nan=False)
