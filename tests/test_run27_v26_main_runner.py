import hashlib
import importlib.util
import json
import py_compile
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
RUNNER_PATH = ROOT / "tools" / "run27_v26_main_runner.py"
PILOT_PATH = ROOT / "tools" / "run27_pilot_runner.py"


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


runner = load_module(RUNNER_PATH, "run27_v26_main_runner_under_test")


class FakePilot:
    """Only the unchanged pilot-runner helper interface used by run()."""

    @staticmethod
    def append_event(path, event):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, sort_keys=True) + "\n")
            stream.flush()

    @staticmethod
    def field(value, name, default=None):
        return value.get(name, default) if isinstance(value, dict) else getattr(value, name, default)

    @staticmethod
    def usage_of(response):
        usage = getattr(response, "usage", None)
        if usage is None:
            return None
        return {
            "prompt_tokens": getattr(usage, "prompt_tokens", None),
            "completion_tokens": getattr(usage, "completion_tokens", None),
        }

    @staticmethod
    def classify_response(content, parser, source_text):
        return "valid_detection", {"insights": []}, [["source A", "source B"]], 0, []

    @staticmethod
    def redact_error(exc, secret):
        message = f"{type(exc).__name__}: {exc}"
        return message.replace(secret, "[REDACTED]") if secret else message

    @staticmethod
    def load_source(source_root):
        return {"parser": object()}

    @staticmethod
    def write_json(path, value):
        path.write_text(json.dumps(value, sort_keys=True) + "\n", encoding="utf-8")


class SDKShapedMockClient:
    """Mimics client.chat.completions.with_raw_response.create without network I/O."""

    def __init__(self, *, error=None, model=runner.EXPECTED_RESPONSE_MODEL, finish_reason="stop"):
        self.calls = []
        self.error = error
        self.model = model
        self.finish_reason = finish_reason
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(
                with_raw_response=SimpleNamespace(create=self.create)
            )
        )

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise RuntimeError(self.error)
        response = SimpleNamespace(
            id=f"mock-response-{len(self.calls)}",
            model=self.model,
            usage=SimpleNamespace(prompt_tokens=17, completion_tokens=9),
            choices=[
                SimpleNamespace(
                    finish_reason=self.finish_reason,
                    message=SimpleNamespace(content='{"insights": []}'),
                )
            ],
        )
        return SimpleNamespace(
            status_code=200,
            http_response=SimpleNamespace(text='{"choices":[{"message":{"content":"synthetic"}}]}'),
            parse=lambda: response,
        )


def finished(identity, order, *, category="valid_detection", status=200,
             finish="stop", response_model=runner.EXPECTED_RESPONSE_MODEL):
    return {
        "event": "attempt_finished",
        "identity": identity,
        "schedule_order": order,
        "category": category,
        "http_status": status,
        "finish_reason": finish,
        "response_model": response_model,
    }


def event_set(count, *, category="valid_detection", status=200, finish="stop",
              response_model=runner.EXPECTED_RESPONSE_MODEL):
    return [
        finished(f"request-{i}", i, category=category, status=status,
                 finish=finish, response_model=response_model)
        for i in range(1, count + 1)
    ]


class HaltBoundaryTests(unittest.TestCase):
    def test_transport_failure_3_of_20_halts(self):
        events = event_set(20)
        for index in range(3):
            events[index]["category"] = "transport_failure"
            events[index]["http_status"] = None
        self.assertEqual(runner.halt_check(events)["rule"], "transport_failure_rate")

    def test_transport_failure_2_of_20_does_not_halt(self):
        events = event_set(20)
        for index in range(2):
            events[index]["category"] = "transport_failure"
            events[index]["http_status"] = None
        self.assertIsNone(runner.halt_check(events))

    def test_transport_rate_uses_rolling_50_after_50(self):
        events = event_set(51)
        events[0]["category"] = "transport_failure"
        events[0]["http_status"] = None
        self.assertIsNone(runner.halt_check(events))
        for event in events[-6:]:
            event["category"] = "transport_failure"
            event["http_status"] = None
        self.assertEqual(runner.halt_check(events)["rule"], "transport_failure_rate")

    def test_length_rate_requires_30_completed_and_exceeds_5_percent(self):
        self.assertIsNone(runner.halt_check(event_set(29, finish="length")))
        events = event_set(30)
        events[0]["finish_reason"] = "length"
        self.assertIsNone(runner.halt_check(events))
        events[1]["finish_reason"] = "length"
        self.assertEqual(runner.halt_check(events)["rule"], "finish_reason_length_rate")

    def test_five_consecutive_failures_halt_including_unparseable(self):
        events = event_set(4, category="transport_failure", status=None)
        events.append(finished(
            "request-5", 5, category="unparseable", status=200
        ))
        self.assertEqual(len(events), 5)
        self.assertEqual(runner.halt_check(events)["rule"], "consecutive_failure_count")

    def test_interrupted_slots_count_as_failed_for_consecutive_rule(self):
        events = event_set(4, category="transport_failure", status=None)
        events.append(finished(
            "interrupted-5", 5, category="transport_failure", status=None
        ))
        events[-1]["failure_kind"] = "interrupted_before_completion"
        self.assertEqual(len(events), 5)
        self.assertEqual(runner.halt_check(events)["rule"], "consecutive_failure_count")

    def test_ten_cumulative_429_or_5xx_halt(self):
        events = event_set(19)
        for index in range(0, 19, 2):
            events[index]["http_status"] = 429 if (index // 2) % 2 == 0 else 503
            events[index]["category"] = "transport_failure"
        self.assertEqual(runner.halt_check(events)["rule"], "http_429_5xx_count")

    def test_response_model_change_halts_on_any_mismatch(self):
        events = event_set(1, response_model="different/model")
        self.assertEqual(runner.halt_check(events)["rule"], "response_model_change")


class RunIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.fixtures = self.root / "fixtures"
        self.docs = self.fixtures / "documents"
        self.docs.mkdir(parents=True)
        self.source = self.root / "source"
        self.source.mkdir()
        self.output = self.root / "output"
        self.document = b"Fixture source text for a synthetic SDK mock."
        (self.docs / "baseline.txt").write_bytes(self.document)
        self.doc_hash = hashlib.sha256(self.document).hexdigest()
        (self.fixtures / "manifest.json").write_text(json.dumps({
            "documents": [{
                "id": "BASELINE",
                "filename": "baseline.txt",
                "sha256": self.doc_hash,
            }]
        }), encoding="utf-8")
        self.schedule = {
            "request_header": {
                "configured_model": "configured-test-model",
                "temperature": 0.0,
                "max_output_tokens": 16384,
                "json_mode": True,
                "max_retries": 0,
                "base_url": runner.API_BASE_URL,
            },
            "requests": [self.row(1)],
        }
        self.prompts = {"a" * 64: "synthetic prompt"}

    def tearDown(self):
        self.temp.cleanup()

    def row(self, order):
        return {
            "identity": f"BASELINE|rep1|whole_document|whole-{order}",
            "schedule_order": order,
            "doc_id": "BASELINE",
            "doc_sha256": self.doc_hash,
            "mode": "whole_document",
            "repeat": 1,
            "chunk_index": "whole",
            "chunk_span": [0, len(self.document)],
            "prompt_sha256": "a" * 64,
        }

    def execute(self, client=None, *, key="test-secret", resume=False, schedule=None, output=None):
        return runner.run(
            schedule or self.schedule,
            self.prompts,
            self.fixtures,
            self.source,
            output or self.output,
            client or SDKShapedMockClient(),
            key,
            FakePilot,
            resume,
        )

    def test_run_uses_sdk_shaped_mock_client_and_records_response(self):
        client = SDKShapedMockClient()
        result = self.execute(client)
        self.assertEqual(result["status"], "EXECUTION_COMPLETE")
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(client.calls[0]["temperature"], 0.0)
        self.assertEqual(client.calls[0]["max_tokens"], 16384)
        ledger = (self.output / "ledger.jsonl").read_text(encoding="utf-8")
        self.assertIn("attempt_started", ledger)
        self.assertIn("attempt_finished", ledger)
        self.assertIn(runner.EXPECTED_RESPONSE_MODEL, ledger)

    def test_hard_cap_rejects_attempt_beyond_972(self):
        runner.reserve_slot(971)
        with self.assertRaisesRegex(RuntimeError, "hard cap 972"):
            runner.reserve_slot(972)
        too_many = self.root / "too-many"
        too_many.mkdir()
        with (too_many / "ledger.jsonl").open("w", encoding="utf-8") as stream:
            for index in range(973):
                stream.write(json.dumps({
                    "event": "attempt_started",
                    "identity": f"prior-{index}",
                    "schedule_order": index + 1,
                    "start_utc": "synthetic",
                }) + "\n")
        with self.assertRaisesRegex(RuntimeError, "hard-cap violation"):
            self.execute(output=too_many)

    def test_resume_requires_explicit_approval_and_skips_completed_identity(self):
        ledger = self.output / "ledger.jsonl"
        ledger.parent.mkdir(parents=True)
        first = self.row(1)
        second = self.row(2)
        schedule = dict(self.schedule, requests=[first, second])
        ledger.write_text(
            json.dumps({
                "event": "attempt_started",
                "identity": first["identity"],
                "schedule_order": 1,
                "start_utc": "synthetic",
            }) + "\n" + json.dumps(finished(first["identity"], 1)) + "\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(RuntimeError, "explicit restore-and-resume approval"):
            self.execute(schedule=schedule)
        client = SDKShapedMockClient()
        result = self.execute(client, resume=True, schedule=schedule)
        self.assertEqual(result["status"], "EXECUTION_COMPLETE")
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(client.calls[0]["messages"][0]["content"], "synthetic prompt")

    def test_halted_run_stays_halted(self):
        self.output.mkdir()
        (self.output / "halt-report.json").write_text('{"status":"HALTED"}', encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "Prior run halted; halted runs stay halted"):
            self.execute()

    def test_sdk_error_secret_is_redacted_from_ledger_and_raw_response(self):
        secret = "nvidia-secret-value"
        client = SDKShapedMockClient(error=f"provider rejected key {secret}")
        self.execute(client, key=secret)
        for path in [self.output / "ledger.jsonl", self.output / "raw-responses" / "0001.json"]:
            data = path.read_text(encoding="utf-8")
            self.assertNotIn(secret, data)
            self.assertIn("[REDACTED]", data)

    def test_py_compile_runner_pilot_and_test_module(self):
        for path in (RUNNER_PATH, PILOT_PATH, Path(__file__)):
            py_compile.compile(str(path), doraise=True)


if __name__ == "__main__":
    unittest.main()
