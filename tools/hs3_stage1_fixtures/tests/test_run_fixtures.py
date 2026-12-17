"""Offline synthetic tests for run_fixtures.py. No network, no model calls:
execute is driven by a fake opener, score by hand-counted synthetic records.
Run: python3 -I -m unittest discover -s tools/hs3_stage1_fixtures/tests -p "test_*.py"
"""
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
import generate_fixtures as gf  # noqa: E402
import run_fixtures as rf  # noqa: E402

FIXTURES = json.loads((ROOT / gf.PATHS["fixtures"]).read_text(encoding="utf-8"))
PLANT = {p["plant_id"]: p for p in FIXTURES["plants"]}


def fake_raw(quotes):
    return json.dumps({
        "model": "fake-response-model",
        "choices": [{"finish_reason": "stop",
                     "message": {"content": json.dumps({"quotes": quotes})}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5,
                  "total_tokens": 15},
    })


class FakeResponse:
    status = 200

    def __init__(self, body):
        self._body = body.encode()

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def http_error(code):
    return urllib.error.HTTPError(rf.ENDPOINT, code, "err", {}, io.BytesIO(b"{}"))


class PrepareTests(unittest.TestCase):
    def test_prepare_plan_60_cap_and_hashes(self):
        with tempfile.TemporaryDirectory() as td:
            plan = rf.prepare(root=str(ROOT),
                              plan_path=str(Path(td) / "plan.json"))
        self.assertEqual(plan["call_count"], 60)
        self.assertEqual(plan["prior_attempts"], 120)
        self.assertEqual(plan["retry_budget"], 20)
        self.assertEqual(120 + 60 + plan["retry_budget"], plan["call_cap"])
        self.assertEqual(plan["hashes"]["fixtures_sha256"], rf.EXPECTED["fixtures"])
        self.assertEqual(plan["hashes"]["prompt_sha256"], rf.EXPECTED["prompt"])
        chunks = {c["chunk_id"] for c in plan["calls"]}
        self.assertEqual(chunks, set(range(20)))
        self.assertEqual({c["chunk_id"] for c in plan["calls"] if c["control"]},
                         {0, 2})
        self.assertEqual(len({c["chunk_id"] for c in plan["calls"]
                              if c["plant_id"]}), 18)

    def test_threshold_boundaries(self):
        self.assertTrue(rf._passes(rf._rate(15, 18), "G1"))
        self.assertFalse(rf._passes(rf._rate(14, 18), "G1"))
        self.assertTrue(rf._passes(rf._rate(7, 9), "G2"))
        self.assertFalse(rf._passes(rf._rate(6, 9), "G2"))
        self.assertTrue(rf._passes(rf._rate(57, 60), "G5"))
        self.assertFalse(rf._passes(rf._rate(56, 60), "G5"))
        self.assertTrue(rf._passes(rf._rate(5, 100), "G3"))
        self.assertFalse(rf._passes(rf._rate(6, 100), "G3"))


class ExecuteTests(unittest.TestCase):
    def _plan(self, td):
        plan_path = str(Path(td) / "plan.json")
        rf.prepare(root=str(ROOT), plan_path=plan_path)
        return plan_path

    def test_execute_fake_opener_body_and_records(self):
        bodies = []

        def opener(req, timeout=None):
            bodies.append(json.loads(req.data.decode()))
            return FakeResponse(fake_raw([]))

        with tempfile.TemporaryDirectory() as td:
            records = str(Path(td) / "records.jsonl")
            count = rf.execute(root=str(ROOT), plan_path=self._plan(td),
                               records_path=records,
                               environ={"NVIDIA_API_KEY": "test-only"},
                               opener=opener, sleep=lambda s: None)
            lines = Path(records).read_text().splitlines()
        self.assertEqual(count, 60)
        self.assertEqual(len(lines), 60)
        self.assertEqual(bodies[0]["temperature"], 0)
        self.assertEqual(bodies[0]["max_tokens"], 8192)
        self.assertEqual(bodies[0]["chat_template_kwargs"],
                         {"enable_thinking": False})
        # chunk 1 is the 4th planned call (chunk 0 x3 first); its passage
        # must contain the F1-P1-A plant, control chunk 0 must not.
        self.assertIn(PLANT["F1-P1-A"]["text"],
                      bodies[3]["messages"][1]["content"])
        self.assertNotIn(PLANT["F1-P1-A"]["text"],
                         bodies[0]["messages"][1]["content"])

    def test_missing_key_refuses_and_creates_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            records = Path(td) / "records.jsonl"
            with self.assertRaises(SystemExit):
                rf.execute(root=str(ROOT), plan_path=self._plan(td),
                           records_path=str(records), environ={},
                           opener=lambda *a, **k: self.fail("must not call"),
                           sleep=lambda s: None)
            self.assertFalse(records.exists())

    def test_retry_429_once_then_success_counts_both_attempts(self):
        state = {"n": 0}

        def opener(req, timeout=None):
            state["n"] += 1
            if state["n"] == 1:
                raise http_error(429)
            return FakeResponse(fake_raw([]))

        with tempfile.TemporaryDirectory() as td:
            records = str(Path(td) / "records.jsonl")
            count = rf.execute(root=str(ROOT), plan_path=self._plan(td),
                               records_path=records,
                               environ={"NVIDIA_API_KEY": "test-only"},
                               opener=opener, sleep=lambda s: None)
            recs = [json.loads(l) for l in Path(records).read_text().splitlines()]
        self.assertEqual(count, 61)
        self.assertEqual(len(recs), 61)
        self.assertEqual(recs[0]["error"]["http_status"], 429)
        self.assertTrue(recs[0]["error"]["retryable"])
        self.assertIsNone(recs[1]["error"])

    def test_http_400_not_retried(self):
        state = {"n": 0}

        def opener(req, timeout=None):
            state["n"] += 1
            if state["n"] == 1:
                raise http_error(400)
            return FakeResponse(fake_raw([]))

        with tempfile.TemporaryDirectory() as td:
            records = str(Path(td) / "records.jsonl")
            count = rf.execute(root=str(ROOT), plan_path=self._plan(td),
                               records_path=records,
                               environ={"NVIDIA_API_KEY": "test-only"},
                               opener=opener, sleep=lambda s: None)
        self.assertEqual(count, 60)

    def test_cap_stops_before_exceeding(self):
        with tempfile.TemporaryDirectory() as td:
            records = str(Path(td) / "records.jsonl")
            with self.assertRaises(SystemExit):
                rf.execute(root=str(ROOT), plan_path=self._plan(td),
                           records_path=records,
                           environ={"NVIDIA_API_KEY": "test-only"},
                           opener=lambda req, timeout=None:
                               FakeResponse(fake_raw([])),
                           sleep=lambda s: None,
                           prior_attempts=199, cap=200)
            lines = Path(records).read_text().splitlines()
        self.assertEqual(len(lines), 1)  # exactly one attempt fits the cap

    def test_stale_plan_refused_before_any_call(self):
        with tempfile.TemporaryDirectory() as td:
            plan_path = self._plan(td)
            plan = json.loads(Path(plan_path).read_text())
            plan["calls"][0]["fixture_sha256"] = "0" * 64
            Path(plan_path).write_text(json.dumps(plan))
            with self.assertRaises(SystemExit):
                rf.execute(root=str(ROOT), plan_path=plan_path,
                           records_path=str(Path(td) / "records.jsonl"),
                           environ={"NVIDIA_API_KEY": "test-only"},
                           opener=lambda *a, **k: self.fail("must not call"),
                           sleep=lambda s: None)


def record(chunk_id, repeat, quotes=None, error=None):
    rec = {"chunk_id": chunk_id, "repeat": repeat, "attempt": 0,
           "fixtures_sha256": rf.EXPECTED["fixtures"],
           "raw": fake_raw(quotes) if quotes is not None else None,
           "error": error}
    return rec


class ScoreTests(unittest.TestCase):
    def _score(self, records):
        with tempfile.TemporaryDirectory() as td:
            records_path = Path(td) / "records.jsonl"
            records_path.write_text(
                "".join(json.dumps(r) + "\n" for r in records))
            return rf.score(root=str(ROOT), records_path=str(records_path),
                            metrics_path=str(Path(td) / "metrics.json"))

    def test_synthetic_hand_counted(self):
        records = [
            record(1, 1, [PLANT["F1-P1-A"]["text"]]),               # recovered
            record(15, 1, [PLANT["F1-P1-B"]["text"]]),              # pair complete
            record(3, 1, [PLANT["F2-P1-A"]["text"],
                          "Invented unsupported sentence about nothing "
                          "in the passage."]),                      # valid + unsupported
            record(0, 1, ["UNCLASSIFIED"]),                         # ambiguous (control)
            record(2, 1, []),                                       # empty valid call
            record(4, 1, error={"type": "HTTPError", "http_status": 500,
                                "retryable": True}),                # invalid call
            record(5, 1, ["x" * 501]),                              # unsupported + over-length
            record(6, 2, [PLANT["F2-P2-A"]["text"]]),               # recovered, repeat 2
        ]
        m = self._score(records)
        self.assertEqual(m["calls_attempted"], 8)
        self.assertEqual(m["valid_calls"], 7)
        self.assertEqual(m["empty_calls"], 1)
        self.assertEqual(m["raw_occurrences"], 7)
        self.assertEqual(m["valid_occurrences"], 4)
        self.assertEqual(m["G1_plant_recall"],
                         {"numerator": 4, "denominator": 18, "rate": 4 / 18})
        self.assertEqual(m["G2_pair_complete_recall"]["numerator"], 1)
        self.assertEqual(m["G2_pair_complete_recall"]["denominator"], 9)
        self.assertEqual(m["per_family"]["numeric_resource"]["G1"]["numerator"], 2)
        self.assertEqual(m["per_family"]["numeric_resource"]["G2"]["numerator"], 1)
        self.assertEqual(m["per_family"]["timeline"]["G1"]["numerator"], 2)
        self.assertEqual(m["per_family"]["timeline"]["G2"]["numerator"], 0)
        self.assertEqual(m["per_family"]["scope_exclusivity"]["G1"]["numerator"], 0)
        self.assertEqual(m["per_repeat"]["1"]["G1"]["numerator"], 3)
        self.assertEqual(m["per_repeat"]["2"]["G1"]["numerator"], 1)
        self.assertEqual(m["per_repeat"]["3"]["G1"]["numerator"], 0)
        self.assertEqual(m["M0"]["rate"], 4 / 7)
        self.assertEqual(m["G3_unsupported"]["rate"], 2 / 7)
        self.assertEqual(m["G4_union"]["rate"], 2 / 7)  # ambiguous + over-length
        self.assertEqual(m["G4_components"]["ambiguous"]["numerator"], 1)
        self.assertEqual(m["G4_components"]["over_length"]["numerator"], 1)
        self.assertEqual(m["G4_consolidated_1_minus_M0"]["rate"], 3 / 7)
        self.assertEqual(m["G5_call_validity"]["rate"], 7 / 8)
        self.assertEqual(m["G1_exact_plant_recovery_descriptive"]["numerator"], 4)
        self.assertEqual(m["covering_excess_chars_descriptive"]["max"], 0)
        ub = m["unsupported_breakdown"]
        self.assertEqual(ub["total"], 2)
        self.assertEqual(ub["by_chunk_type"],
                         {"plant_chunks": 2, "control_chunks": 0})
        self.assertEqual(ub["also_over_length"], 1)
        self.assertEqual(ub["plant_related"], 0)
        self.assertEqual(len(ub["quotes"]), 2)
        self.assertFalse(m["overall_pass"])
        self.assertEqual(m["cumulative_attempts"], 128)
        self.assertEqual(m["cap_remaining_after"], 72)

    def test_covering_quote_with_excess_recovers_but_not_exact(self):
        _fixtures, texts = gf.build(str(ROOT))
        plant = PLANT["F3-P3-A"]
        s, e = plant["plant_span_fixture_chunk_offsets"]
        quote = texts[plant["chunk_id"]][s:e + 30]  # plant + neighbouring text
        m = self._score([record(plant["chunk_id"], 1, [quote])])
        self.assertEqual(m["G1_plant_recall"]["numerator"], 1)
        self.assertEqual(m["G1_exact_plant_recovery_descriptive"]["numerator"], 0)
        self.assertEqual(m["covering_excess_chars_descriptive"]["min"], 30)

    def test_wrong_chunk_quote_never_recovers(self):
        # F1-P1-A text returned for control chunk 0: unsupported there,
        # and the plant stays unrecovered.
        m = self._score([record(0, 1, [PLANT["F1-P1-A"]["text"]])])
        self.assertEqual(m["G1_plant_recall"]["numerator"], 0)
        self.assertEqual(m["unsupported_breakdown"]["by_chunk_type"]
                         ["control_chunks"], 1)
        self.assertEqual(m["unsupported_breakdown"]["plant_related"], 0)


if __name__ == "__main__":
    unittest.main()
