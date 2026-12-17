"""Runner unit tests for run_pilot.py. No network, no model calls.

Note: the pinned EXPECTED["tests"] hash refers to test_hs3_stage1_validator.py
only; this file is deliberately not hash-pinned.
Run: python3 -I -m unittest discover -s tools/hs3_stage1_pilot/tests -p "test_*.py"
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
sys.path.insert(0, str(HERE.parent / "validator"))
import run_pilot as rp  # noqa: E402
import hs3_stage1_validator as validator  # noqa: E402


def fake_raw(quotes, model="fake-response-model"):
    return json.dumps({
        "model": model,
        "choices": [{"finish_reason": "stop",
                     "message": {"content": json.dumps({"quotes": quotes})}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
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
    return urllib.error.HTTPError(rp.ENDPOINT, code, "err", {}, io.BytesIO(b"{}"))


class PromptTests(unittest.TestCase):
    def test_approved_prompt_extraction(self):
        raw = (ROOT / rp.PATHS["prompt"]).read_text(encoding="utf-8")
        prompt = rp.extract_system_prompt(raw)
        self.assertTrue(prompt.startswith("You extract claims from"))
        self.assertNotIn("claimsfrom", prompt)
        self.assertIn("no longer than 500", prompt)
        self.assertIn("List every distinct claim", prompt)
        self.assertIn("\n", prompt)  # internal newlines preserved

    def test_wrapped_lines_keep_space(self):
        raw = ("## 2. System message (draft)\n\nYou extract claims\nfrom a passage.\n\n"
               "4. Each quotation must be no longer than 500 characters.\n"
               "5. List every distinct claim in the passage once.\n\n## 3. User\n")
        prompt = rp.extract_system_prompt(raw)
        self.assertIn("claims\nfrom", prompt)
        self.assertNotIn("claimsfrom", prompt)


class PrepareTests(unittest.TestCase):
    def test_prepare_plan_60_and_hashes(self):
        with tempfile.TemporaryDirectory() as td:
            plan = rp.prepare(root=str(ROOT), plan_path=str(Path(td) / "plan.json"))
        self.assertEqual(plan["call_count"], 60)
        self.assertEqual(len(plan["calls"]), 60)
        self.assertEqual(plan["hashes"]["prompt_sha256"], rp.EXPECTED["prompt"])
        self.assertEqual(plan["hashes"]["chunk_list_sha256"], rp.EXPECTED["chunk"])
        self.assertEqual(plan["hashes"]["validator_sha256"], rp.EXPECTED["validator"])
        self.assertEqual(plan["model"], rp.MODEL)
        self.assertEqual(plan["call_settings"]["reasoning_mode"],
                         "off: chat_template_kwargs.enable_thinking=false")
        self.assertEqual(plan["call_settings"]["chat_template_kwargs"],
                         {"enable_thinking": False})
        self.assertEqual(plan["call_settings"]["max_tokens"], 8192)
        self.assertEqual(plan["revision"], 1)
        self.assertEqual(plan["prior_attempts"], 60)
        self.assertEqual(plan["cap_remaining"], 140)
        self.assertTrue(all(c["reasoning_mode"] ==
                            "off: chat_template_kwargs.enable_thinking=false"
                            for c in plan["calls"]))

    def test_chunk_regen_equals_approved(self):
        text, approved = rp.load_approved(str(ROOT))
        self.assertEqual(rp.regen_chunks(text), approved["chunks"])
        self.assertEqual(len(approved["chunks"]), 20)


class ExecuteTests(unittest.TestCase):
    def _plan_file(self, td, n=1):
        plan = {"calls": [{"chunk_id": 0, "chunk_sha256": "x", "repeat": i + 1,
                           "prompt_sha256": rp.EXPECTED["prompt"],
                           "reasoning_mode": rp.CALL_SETTINGS["reasoning_mode"]}
                          for i in range(n)]}
        path = Path(td) / "plan.json"
        path.write_text(json.dumps(plan))
        return str(path)

    def test_missing_key_fails_before_any_record(self):
        with tempfile.TemporaryDirectory() as td:
            records = Path(td) / "records.jsonl"
            with self.assertRaises(SystemExit):
                rp.execute(root=str(ROOT), plan_path=self._plan_file(td),
                           records_path=str(records), environ={},
                           opener=lambda *a, **k: self.fail("must not call"))
            self.assertFalse(records.exists())

    def test_retryable_error_recorded_then_success(self):
        attempts = []

        def opener(req, timeout=None):
            attempts.append(req)
            if len(attempts) == 1:
                raise http_error(429)
            return FakeResponse(fake_raw(["some quote"]))

        with tempfile.TemporaryDirectory() as td:
            records = Path(td) / "records.jsonl"
            count = rp.execute(root=str(ROOT), plan_path=self._plan_file(td),
                               records_path=str(records),
                               environ={"NVIDIA_API_KEY": "test-only"},
                               opener=opener, sleep=lambda s: None)
            lines = [json.loads(l) for l in records.read_text().splitlines()]
        self.assertEqual(count, 2)
        self.assertEqual(len(lines), 2)  # error attempt is in the jsonl too
        self.assertEqual(lines[0]["error"]["http_status"], 429)
        self.assertTrue(lines[0]["error"]["retryable"])
        self.assertEqual(lines[0]["attempt"], 0)
        self.assertEqual(lines[1]["attempt"], 1)
        self.assertEqual(lines[1]["http_status"], 200)
        self.assertEqual(lines[1]["response_model"], "fake-response-model")
        self.assertEqual(lines[1]["finish_reason"], "stop")
        self.assertEqual(lines[1]["usage"]["total_tokens"], 15)
        self.assertIn("started_utc", lines[1])
        self.assertEqual(lines[1]["reasoning_mode"],
                         "off: chat_template_kwargs.enable_thinking=false")
        self.assertEqual(lines[1]["revision"], 1)
        self.assertEqual(lines[1]["prior_attempts"], 60)
        body = json.loads(attempts[0].data)
        self.assertTrue(body["messages"][0]["content"].startswith(
            "You extract claims from"))
        # Revision 1: reasoning explicitly off, proven parameter only.
        self.assertEqual(body["chat_template_kwargs"], {"enable_thinking": False})
        self.assertNotIn("reasoning_effort", body)
        self.assertEqual(body["max_tokens"], 8192)

    def test_non_retryable_400_not_retried(self):
        calls = []

        def opener(req, timeout=None):
            calls.append(req)
            raise http_error(400)

        with tempfile.TemporaryDirectory() as td:
            records = Path(td) / "records.jsonl"
            rp.execute(root=str(ROOT), plan_path=self._plan_file(td),
                       records_path=str(records),
                       environ={"NVIDIA_API_KEY": "test-only"},
                       opener=opener, sleep=lambda s: None)
            lines = records.read_text().splitlines()
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(lines), 1)

    def test_hard_cap_counts_attempts(self):
        old_cap, old_prior = rp.CAP, rp.PRIOR_ATTEMPTS
        rp.CAP, rp.PRIOR_ATTEMPTS = 62, 60  # cumulative: only 2 remain
        try:
            with tempfile.TemporaryDirectory() as td:
                records = Path(td) / "records.jsonl"
                with self.assertRaises(SystemExit):
                    rp.execute(root=str(ROOT), plan_path=self._plan_file(td, n=3),
                               records_path=str(records),
                               environ={"NVIDIA_API_KEY": "test-only"},
                               opener=lambda req, timeout=None:
                               FakeResponse(fake_raw([])),
                               sleep=lambda s: None)
                self.assertEqual(len(records.read_text().splitlines()), 2)
        finally:
            rp.CAP, rp.PRIOR_ATTEMPTS = old_cap, old_prior

    def test_is_retryable(self):
        self.assertTrue(rp.is_retryable(http_error(429)))
        self.assertTrue(rp.is_retryable(http_error(503)))
        self.assertFalse(rp.is_retryable(http_error(400)))
        self.assertTrue(rp.is_retryable(TimeoutError()))
        self.assertFalse(rp.is_retryable(ValueError()))


class ReasoningRevisionTests(unittest.TestCase):
    def test_response_meta_records_reasoning_exhaustion(self):
        # Shape of run 50028861944: finish length, content null, 4096 reasoning.
        raw = json.dumps({
            "model": "m", "choices": [{"finish_reason": "length",
                "message": {"content": None, "reasoning_content": "think"}}],
            "usage": {"completion_tokens": 4096,
                      "completion_tokens_details": {"reasoning_tokens": 4096}}})
        meta = rp._response_meta(raw)
        self.assertEqual(meta["finish_reason"], "length")
        self.assertEqual(meta["reasoning_tokens"], 4096)
        self.assertEqual(meta["reasoning_content_chars"], 5)
        self.assertTrue(meta["content_is_null"])
        with self.assertRaises(ValueError):
            rp.parse_record_quotes({"raw": raw, "error": None})

    def test_score_reports_reasoning_and_cumulative_cap(self):
        raw = json.dumps({
            "model": "m", "choices": [{"finish_reason": "length",
                "message": {"content": None}}],
            "usage": {"completion_tokens_details": {"reasoning_tokens": 4096}}})
        rec = {"chunk_id": 0, "repeat": 1, "attempt": 0, "raw": raw,
               "error": None, "finish_reason": "length",
               "reasoning_tokens": 4096, "content_is_null": True}
        with tempfile.TemporaryDirectory() as td:
            rp_path, m_path = Path(td) / "r.jsonl", Path(td) / "m.json"
            rp_path.write_text(json.dumps(rec) + "\n")
            m = rp.score(root=str(ROOT), records_path=str(rp_path),
                         metrics_path=str(m_path))
        self.assertEqual(m["valid_calls"], 0)
        self.assertEqual(m["reasoning"]["reasoning_tokens_total"], 4096)
        self.assertEqual(m["reasoning"]["content_null_records"], 1)
        self.assertEqual(m["reasoning"]["finish_length_records"], 1)
        self.assertEqual(m["cumulative_attempts"], 61)
        self.assertEqual(m["cap_remaining_after"], 139)


class NonContiguousTests(unittest.TestCase):
    CHUNK = ("Alpha beta gamma delta epsilon. Zeta eta theta iota kappa. "
             "Lambda mu nu xi omicron. Pi rho sigma tau upsilon.")

    def flag(self, quote, supported=False):
        return rp.non_contiguous_flag(quote, self.CHUNK, validator, supported)

    def test_explicit_marker(self):
        self.assertTrue(self.flag("Alpha beta gamma ... tau upsilon."))
        self.assertTrue(self.flag("Alpha beta gamma [...] tau upsilon."))
        self.assertTrue(self.flag("Alpha beta gamma [omitted] tau upsilon."))

    def test_three_disjoint_fragments(self):
        self.assertTrue(self.flag(
            "Alpha beta gamma delta Zeta eta theta iota Lambda mu nu xi"))

    def test_two_fragments_not_enough(self):
        self.assertFalse(self.flag("Alpha beta gamma delta Zeta eta theta iota"))

    def test_unrelated_unsupported_not_flagged(self):
        self.assertFalse(self.flag(
            "Quantum bananas orbit silently beyond the purple horizon tonight"))

    def test_supported_never_flagged(self):
        self.assertFalse(self.flag("Alpha beta gamma delta epsilon.", supported=True))


class ScoreTests(unittest.TestCase):
    def _synthetic_records(self):
        text, approved = rp.load_approved(str(ROOT))
        c0 = approved["chunks"][0]
        chunk = text[c0["start"]:c0["end"]]
        words = chunk.split()
        norm_chunk = validator.normalise(chunk)

        def window(start, n=4):
            for i in range(start, len(words) - n):
                frag = " ".join(words[i:i + n])
                if validator.normalise(frag) in norm_chunk:
                    return frag
            raise AssertionError("no window found")

        valid_quote = window(20, 10)
        frag_splice = " ".join([window(10), window(120), window(240)])
        marker_splice = window(30) + " ... " + window(200)
        unsupported = ("Zqxjkvb wobblefratz quuxington never appears anywhere "
                       "in this particular document at all today")
        over_length = " ".join(words[300:420])
        assert validator.normalised_length(over_length) > rp.L_MAX
        quotes = [valid_quote, unsupported, marker_splice, frag_splice,
                  over_length, "the"]
        records = [
            {"chunk_id": 0, "repeat": 1, "attempt": 0, "raw": fake_raw(quotes),
             "error": None},
            {"chunk_id": 0, "repeat": 2, "attempt": 0, "raw": fake_raw([]),
             "error": None},
            {"chunk_id": 0, "repeat": 3, "attempt": 0, "raw": None,
             "error": {"type": "HTTPError", "http_status": 503}},
            {"chunk_id": 1, "repeat": 1, "attempt": 0, "raw": "not json",
             "error": None},
        ]
        return records

    def test_synthetic_score_metrics(self):
        with tempfile.TemporaryDirectory() as td:
            records_path = Path(td) / "records.jsonl"
            metrics_path = Path(td) / "metrics.json"
            records_path.write_text(
                "\n".join(json.dumps(r) for r in self._synthetic_records()) + "\n")
            m = rp.score(root=str(ROOT), records_path=str(records_path),
                         metrics_path=str(metrics_path))
            on_disk = json.loads(metrics_path.read_text())
        self.assertEqual(m, on_disk)
        self.assertEqual(m["calls_attempted"], 4)
        self.assertEqual(m["valid_calls"], 2)
        self.assertEqual(m["G5_call_validity"],
                         {"numerator": 2, "denominator": 4, "rate": 0.5})
        self.assertEqual(m["empty_calls"], 1)
        self.assertEqual(m["empty_call_rate"]["rate"], 0.5)
        self.assertEqual(m["raw_occurrences"], 6)
        # valid=1; unsupported: plain + marker + fragment splice = 3 (G3);
        # G4 union: marker + fragment + over_length + ambiguous("the") = 4.
        self.assertEqual(m["M0"]["numerator"], 1)
        self.assertEqual(m["G3_unsupported"]["numerator"], 3)
        self.assertEqual(m["G4_union"]["numerator"], 4)
        self.assertEqual(m["G4_union"]["denominator"], 6)
        self.assertAlmostEqual(m["G4_union"]["rate"], 4 / 6)
        self.assertEqual(m["G4_components"]["non_contiguous"]["numerator"], 2)
        self.assertEqual(m["G4_components"]["over_length"]["numerator"], 1)
        self.assertEqual(m["G4_components"]["ambiguous"]["numerator"], 1)
        self.assertEqual(m["non_contiguous_rate"]["numerator"], 2)
        self.assertGreaterEqual(m["probable_splice_rate"]["numerator"], 1)
        self.assertEqual(m["quotes_per_chunk"]["0"], 6)
        self.assertEqual(len(m["per_chunk"]), 20)
        self.assertIn("G6_coverage", m["per_chunk"]["0"])
        self.assertEqual(m["decision"], "stop (M0 < 80%)")
        self.assertFalse(m["pass"]["G4"])

    def test_union_length_half_open_overlaps_once(self):
        self.assertEqual(rp._union_length([(0, 10), (5, 15), (20, 25)]), 20)
        self.assertEqual(rp._union_length([(0, 10), (10, 20)]), 20)
        self.assertEqual(rp._union_length([]), 0)

    def test_decision_bands(self):
        self.assertTrue(rp.decision_band(0.79, 1.0).startswith("stop"))
        self.assertTrue(rp.decision_band(0.80, 1.0).startswith("permit"))
        self.assertTrue(rp.decision_band(0.899, 1.0).startswith("permit"))
        self.assertTrue(rp.decision_band(0.90, 0.95).startswith("proceed"))
        self.assertTrue(rp.decision_band(0.95, 0.94).startswith("hold"))
        self.assertTrue(rp.decision_band(None, None).startswith("stop"))


if __name__ == "__main__":
    unittest.main()
