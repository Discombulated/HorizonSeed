import importlib.util,json,os,subprocess
from pathlib import Path
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location("run27_pilot_runner",ROOT/"tools"/"run27_pilot_runner.py")
runner=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(runner)
ANALYSIS_SPEC=importlib.util.spec_from_file_location("analyze_run27_pilot",ROOT/"tools"/"analyze_run27_pilot.py")
analysis=importlib.util.module_from_spec(ANALYSIS_SPEC);ANALYSIS_SPEC.loader.exec_module(analysis)

def prepared():
 inputs={}
 for i in range(5):
  cid=f"chunk-{i}";src="Sentence A. Sentence B.";prompt=f"prompt-{i}"
  inputs[cid]={"chunk_id":cid,"mode":"chunked","source_start":0,"source_end":len(src),
   "source_text":src,"prompt":prompt,"prompt_sha256":runner.sha256(prompt.encode()),"prompt_chars":len(prompt)}
 src="Sentence A. Sentence B.";prompt="whole prompt"
 inputs["whole-document"]={"chunk_id":"whole-document","mode":"whole_document","source_start":0,
  "source_end":len(src),"source_text":src,"prompt":prompt,"prompt_sha256":runner.sha256(prompt.encode()),"prompt_chars":len(prompt)}
 return {"inputs":inputs,"source":{"parser":lambda raw:json.loads(raw)},"whole_document_prompt_sha256":"frozen","chunk_prompt_report":[]}

class Raw:
 status_code=200
 def __init__(self,response):self.response=response
 def parse(self):return self.response
class Client:
 def __init__(self,outputs=None,error=None,model="private/NVIDIA-Exact-Case"):
  self.outputs=list(outputs or ['{"insights": []}']);self.error=error;self.model=model;self.calls=0
  self.chat=self;self.completions=self;self.with_raw_response=self
 def create(self,**kwargs):
  self.calls+=1
  if self.error:raise self.error
  raw=self.outputs[min(self.calls-1,len(self.outputs)-1)]
  resp=SimpleNamespace(id=f"response-{self.calls}",model=self.model,
   choices=[SimpleNamespace(finish_reason="stop",message=SimpleNamespace(content=raw))],
   usage=SimpleNamespace(prompt_tokens=10,completion_tokens=7))
  return Raw(resp)

class DictEnvelopeClient:
 """Deliberately malformed dict-shaped response to exercise envelope failure."""
 def __init__(self):
  self.calls=0;self.chat=self;self.completions=self;self.with_raw_response=self
 def create(self,**kwargs):
  self.calls+=1
  return Raw({"id":f"dict-response-{self.calls}","model":"private/dict-mock",
              "choices":[],"usage":{"prompt_tokens":1,"completion_tokens":1}})

def test_hash_mismatch_fails_closed():
 try:runner.require_hash("bad","expected","fixture")
 except RuntimeError as exc:assert "SHA-256 mismatch" in str(exc)
 else:raise AssertionError("hash mismatch accepted")
def test_schedule_is_deterministic_and_18_unique():
 a=runner.make_schedule(prepared()["inputs"]);b=runner.make_schedule(prepared()["inputs"])
 assert a==b and len(a["requests"])==18 and len({x["request_id"] for x in a["requests"]})==18
def test_cap_18_is_enforced(tmp_path):
 p=prepared();s=runner.make_schedule(p["inputs"]);ledger=tmp_path/"ledger.jsonl"
 for row in s["requests"]:
  runner.append_event(ledger,{"event":"attempt_started","request_id":row["request_id"],"mode":row["mode"],
   "repeat":row["repeat"],"chunk_id":row["chunk_id"],"prompt_sha256":row["prompt_sha256"],
   "prompt_chars":row["prompt_chars"],"start_utc":runner.utc_now()})
 finished,count=runner.read_ledger(ledger,s)
 assert count==18 and len(finished)==18
 client=Client();result=runner.execute_schedule(p,tmp_path,client,"dry-run")
 assert result["attempt_count"]==18 and client.calls==0
 assert len([x for x in ledger.read_text().splitlines() if json.loads(x)["event"]=="attempt_started"])==18
def test_resume_preserves_ledger_count_and_skips_consumed_request(tmp_path):
 p=prepared();s=runner.make_schedule(p["inputs"]);ledger=tmp_path/"ledger.jsonl";first=s["requests"][0]
 runner.append_event(ledger,{"event":"attempt_started","request_id":first["request_id"],"mode":first["mode"],
  "repeat":first["repeat"],"chunk_id":first["chunk_id"],"prompt_sha256":first["prompt_sha256"],
  "prompt_chars":first["prompt_chars"],"start_utc":runner.utc_now()})
 runner.append_event(ledger,{"event":"attempt_finished","request_id":first["request_id"],"mode":first["mode"],
  "repeat":first["repeat"],"chunk_id":first["chunk_id"],"prompt_sha256":first["prompt_sha256"],
  "prompt_chars":first["prompt_chars"],"start_utc":runner.utc_now(),"end_utc":runner.utc_now(),
  "latency_seconds":0.1,"http_status":200,"finish_reason":"stop","usage":{"prompt_tokens":1,"completion_tokens":1},
  "configured_model":runner.MODEL,"response_model":"private/model","response_id":"prior",
  "raw_content":'{"insights": []}',"raw_content_sha256":runner.sha256(b'{"insights": []}'),
  "category":"valid_non_detection","parsed":{"insights":[]},"quote_grounded_alert_spans":[]})
 client=Client();result=runner.execute_schedule(p,tmp_path,client,"dry-run")
 assert result["attempt_count"]==18 and client.calls==17
 starts=[json.loads(x) for x in ledger.read_text().splitlines() if json.loads(x)["event"]=="attempt_started"]
 assert len(starts)==18
def test_four_categories_and_response_model_verbatim(tmp_path):
 p=prepared();outputs=['{"insights": []}',
  '{"insights":[{"source_quote_a":"Sentence A.","source_quote_b":"Sentence B."}]}',"not json"]
 client=Client(outputs=outputs,model="private/NVIDIA-Exact-Case")
 runner.execute_schedule(p,tmp_path,client,"dry-run")
 rows=[json.loads(x) for x in (tmp_path/"ledger.jsonl").read_text().splitlines() if json.loads(x)["event"]=="attempt_finished"]
 cats={x["category"] for x in rows}
 assert {"valid_non_detection","valid_detection","unparseable"}<=cats
 assert all(x["response_model"]=="private/NVIDIA-Exact-Case" for x in rows if x["response_model"])
def test_transport_failure_is_not_retried(tmp_path):
 p=prepared();client=Client(error=ConnectionError("offline"))
 runner.execute_schedule(p,tmp_path,client,"dry-run")
 rows=[json.loads(x) for x in (tmp_path/"ledger.jsonl").read_text().splitlines() if json.loads(x)["event"]=="attempt_finished"]
 assert client.calls==18 and rows[0]["category"]=="transport_failure"
 assert sum(x["category"]=="transport_failure" for x in rows)==18
 assert len([x for x in (tmp_path/"ledger.jsonl").read_text().splitlines() if json.loads(x)["event"]=="attempt_started"])==18
def test_validate_and_dry_run_do_not_require_api_key(monkeypatch,tmp_path):
 monkeypatch.delenv("NVIDIA_API_KEY",raising=False);p=prepared()
 report=runner.validate_only(p,tmp_path/"validate");assert report["api_key_read"] is False
 dry_dir=tmp_path/"dry";client=runner.MockClient()
 result=runner.execute_schedule(p,dry_dir,client,"dry-run")
 rows=[json.loads(x) for x in (dry_dir/"ledger.jsonl").read_text().splitlines()
       if json.loads(x)["event"]=="attempt_finished"]
 from collections import Counter
 counts=Counter(row["category"] for row in rows)
 assert result["attempt_count"]==18 and client.calls==18 and "NVIDIA_API_KEY" not in os.environ
 assert counts=={"valid_non_detection":18}
 assert all(row["raw_content_sha256"]==runner.sha256(b'{"insights": []}') for row in rows)
 assert result["output_label"]=="SYNTHETIC MOCK OUTPUT"
 assert result["data_provenance"]=="synthetic_mock_output"
 assert "synthetic" in (dry_dir/"README.md").read_text(encoding="utf-8").lower()
 assert "not pilot data" in (dry_dir/"README.md").read_text(encoding="utf-8").lower()


def test_dict_shaped_mock_envelope_failure_is_unparseable(tmp_path):
 p=prepared();client=DictEnvelopeClient()
 runner.execute_schedule(p,tmp_path,client,"dry-run")
 rows=[json.loads(x) for x in (tmp_path/"ledger.jsonl").read_text().splitlines()
       if json.loads(x)["event"]=="attempt_finished"]
 assert client.calls==18
 assert all(row["category"]=="unparseable" for row in rows)
 assert all(row["failure_kind"]=="response_envelope_or_red_team_json_contract" for row in rows)
def test_interrupted_attempt_consumes_slot_and_is_not_retried(tmp_path):
 p=prepared();s=runner.make_schedule(p["inputs"]);ledger=tmp_path/"ledger.jsonl";first=s["requests"][0]
 runner.append_event(ledger,{"event":"attempt_started","request_id":first["request_id"],"mode":first["mode"],
  "repeat":first["repeat"],"chunk_id":first["chunk_id"],"prompt_sha256":first["prompt_sha256"],
  "prompt_chars":first["prompt_chars"],"start_utc":runner.utc_now()})
 finished,count=runner.read_ledger(ledger,s)
 assert count==1 and finished[first["request_id"]]["category"]=="transport_failure"
 client=Client();result=runner.execute_schedule(p,tmp_path,client,"dry-run")
 assert result["attempt_count"]==18 and client.calls==17


def test_pinned_prompt_hash_acceptance(tmp_path, capsys):
    source_root = tmp_path / "source"
    context_root = tmp_path / "context"
    try:
        subprocess.run(["git", "-C", str(ROOT), "worktree", "add", "--detach",
                        str(source_root), runner.SOURCE_COMMIT], check=True,
                       capture_output=True, text=True)
        subprocess.run(["git", "-C", str(ROOT), "worktree", "add", "--detach",
                        str(context_root), runner.FROZEN_CONTEXT_COMMIT], check=True,
                       capture_output=True, text=True)
        context_path = context_root / "docs/experiments/pass1-contexts/run27-current-source-one-worker/context.json"
        built = runner.build_inputs(source_root, context_path, context_root)
        assert built["whole_document_prompt_sha256"] == runner.FROZEN_RENDERED_PROMPT_SHA256
        assert [x["prompt_chars"] for x in built["chunk_prompt_report"]] == [24288, 24288, 24288, 24288, 12428]
        assert len({x["prompt_sha256"] for x in built["chunk_prompt_report"]}) == 5
        with capsys.disabled():
            print(json.dumps({
            "prompt_hash_acceptance": "PASS",
            "whole_document_prompt_sha256": built["whole_document_prompt_sha256"],
            "chunk_prompt_report": built["chunk_prompt_report"],
            }, ensure_ascii=False, sort_keys=True))
    finally:
        for path in (source_root, context_root):
            if path.exists():
                subprocess.run(["git", "-C", str(ROOT), "worktree", "remove", "--force", str(path)],
                               check=False, capture_output=True, text=True)


def test_quote_sentence_grounding_does_not_split_common_abbreviations():
    assert runner.sentence_set("The U.S. military is ready. Allies will help.") == {
        "The U.S. military is ready.", "Allies will help."
    }


def test_offline_analyzer_reports_repeat_spans_and_failure_rates(tmp_path):
    (tmp_path / "schedule.json").write_text(json.dumps({
        "requests": [{}, {}, {}, {}], "hard_attempt_cap": 18
    }), encoding="utf-8")
    source = "The U.S. military is ready. Allies will help. Partners will contribute."
    (tmp_path / "inputs.json").write_text(json.dumps({
        "chunk-0": {"source_text": source},
        "whole-document": {"source_text": source},
    }), encoding="utf-8")
    events = []
    outputs = [
        ("chunk-0", 1, '{"insights":[{"source_quote_a":"The U.S. military is ready.","source_quote_b":"Allies will help."}]}', "h1", 200, "private/Model-A"),
        ("chunk-0", 2, '{"insights":[{"source_quote_a":"The U.S. military is ready.","source_quote_b":"Allies will help."}]}', "h2", 200, "private/Model-A"),
        ("chunk-0", 3, '{"insights":[{"source_quote_a":"The U.S. military is ready.","source_quote_b":"Partners will contribute."}]}', "h3", 500, "private/Model-B"),
        ("whole-document", 1, '{"insights":[{"source_quote_a":"The U.S. military is ready.","source_quote_b":"Allies will help.","explanation":"first wording"}]}', "h4", 200, "private/Model-A"),
        ("whole-document", 2, '{"insights":[{"source_quote_a":"The U.S. military is ready.","source_quote_b":"Allies will help.","explanation":"second wording"}]}', "h5", 200, "private/Model-A"),
        ("whole-document", 3, '{"insights":[{"source_quote_a":"The U.S. military is ready.","source_quote_b":"Allies will help.","explanation":"third wording"},{"source_quote_a":"military is prepared","source_quote_b":"allies assist"}]}', "h6", 200, "private/Model-A"),
    ]
    for i, (chunk_id, repeat, raw, digest, status, model) in enumerate(outputs, 1):
        rid = f"request-{i}"
        events.append({"event": "attempt_started", "request_id": rid})
        events.append({
            "event": "attempt_finished", "request_id": rid, "mode": "whole_document" if chunk_id == "whole-document" else "chunked",
            "repeat": repeat, "chunk_id": chunk_id, "latency_seconds": float(i),
            "http_status": status, "finish_reason": "stop",
            "usage": {"prompt_tokens": 100, "completion_tokens": 20 + i},
            "category": "valid_detection", "response_model": model,
            "raw_content_sha256": digest, "parsed": json.loads(raw),
        })
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text("".join(json.dumps(x) + "\n" for x in events), encoding="utf-8")
    report = analysis.analyze(tmp_path)
    row = report["per_input_repeat_comparison"]["chunk-0"]
    assert row["exact_raw_output_identity_across_three_repeats"] is False
    assert row["quote_grounded_span_set_identity_across_three_repeats"] is False
    assert row["ungrounded_alert_count_by_repeat"] == [0, 0, 0]
    assert report["distinct_response_model_strings"] == ["private/Model-A", "private/Model-B"]
    assert report["http_failure_count"] == 1
    assert report["http_429_5xx_count"] == 1
    assert report["per_mode"]["chunked"]["latency_seconds"]["n"] == 3
    whole = report["per_input_repeat_comparison"]["whole-document"]
    assert whole["exact_raw_output_identity_across_three_repeats"] is False
    assert whole["quote_grounded_span_set_identity_across_three_repeats"] is True
    assert whole["ungrounded_alert_count_by_repeat"] == [0, 0, 1]


def test_repeat_identity_null_handling_and_failed_records():
 rows=[{"category":"valid_non_detection","parsed":{"insights":[]}} for _ in range(3)]
 assert analysis.repeat_identity(rows,[None,None,None])=="not_evaluable"
 assert analysis.repeat_identity(rows,["same",None,"same"])=="not_evaluable"
 assert analysis.repeat_identity(rows,["same","same","same"]) is True
 empty_spans=[[],[],[]]
 assert analysis.repeat_identity(rows,empty_spans,span_sets=True) is True
 for category in ("unparseable","transport_failure"):
  failed=[dict(row,category=category) for row in rows]
  assert analysis.repeat_identity(failed,empty_spans,span_sets=True)=="not_evaluable"
  assert analysis.repeat_identity(failed,["same","same","same"]) is True


def test_quote_pair_order_does_not_change_grounded_span_set():
    source = "Sentence A. Sentence B."
    forward = runner.quote_grounded_spans(
        {"insights": [{"source_quote_a": "Sentence A.", "source_quote_b": "Sentence B."}]},
        source,
    )
    reverse = runner.quote_grounded_spans(
        {"insights": [{"source_quote_a": "Sentence B.", "source_quote_b": "Sentence A."}]},
        source,
    )
    assert forward == reverse


def run_single_classification(tmp_path, raw):
    p = prepared()
    client = Client(outputs=[raw])
    runner.execute_schedule(p, tmp_path, client, "dry-run")
    rows = [json.loads(x) for x in (tmp_path / "ledger.jsonl").read_text().splitlines()
            if json.loads(x)["event"] == "attempt_finished"]
    return rows[0]


def test_paraphrased_quotes_are_valid_non_detection_and_preserved(tmp_path):
    raw = json.dumps({"insights": [{
        "source_quote_a": "The military is prepared.",
        "source_quote_b": "Allies will provide assistance.",
        "explanation": "Paraphrased rather than verbatim source wording."
    }]})
    row = run_single_classification(tmp_path, raw)
    assert row["category"] == "valid_non_detection"
    assert row["ungrounded_alert_count"] == 1
    assert row["raw_insight_quotes"] == [{
        "insight_index": 0,
        "quotes": {
            "source_quote_a": "The military is prepared.",
            "source_quote_b": "Allies will provide assistance."
        }
    }]


def test_empty_insights_are_valid_non_detection_with_zero_ungrounded(tmp_path):
    row = run_single_classification(tmp_path, '{"insights": []}')
    assert row["category"] == "valid_non_detection"
    assert row["ungrounded_alert_count"] == 0
    assert row["raw_insight_quotes"] == []


def test_malformed_red_team_contracts_are_unparseable(tmp_path):
    invalid = [
        "not valid JSON",
        "",
        "[]",
        '{"insights": [], "extra": true}',
        '{"insights": {}}',
    ]
    for index, raw in enumerate(invalid):
        row = run_single_classification(tmp_path / str(index), raw)
        assert row["category"] == "unparseable"


def test_quote_grounded_pair_is_valid_detection(tmp_path):
    raw = json.dumps({"insights": [{
        "source_quote_a": "Sentence A.",
        "source_quote_b": "Sentence B."
    }]})
    row = run_single_classification(tmp_path, raw)
    assert row["category"] == "valid_detection"
    assert row["ungrounded_alert_count"] == 0


def invoke_main(capsys, source_root, context_path, context_root):
    code = runner.main([
        "--validate-only", "--source-root", str(source_root), "--context-path", str(context_path),
        "--context-root", str(context_root), "--output-dir", str(context_path.parent / "unused-output")
    ])
    return code, capsys.readouterr()


def test_main_reports_wrong_source_commit_error(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(runner.subprocess, "check_output", lambda *a, **k: "wrong-source-sha")
    code, captured = invoke_main(capsys, tmp_path, tmp_path / "context.json", tmp_path)
    assert code == 1
    assert "Pinned source commit mismatch: wrong-source-sha" in captured.err


def test_main_reports_chunk_prompt_character_count_mismatch(monkeypatch, capsys, tmp_path):
    values = {
        "text": "A" * 63020, "actors": "[]", "instruments": "[]", "elements": "[]",
        "domain_snippet": runner.DOMAIN_SNIPPETS["general"], "dependencies": "[]",
        "constraints": "[]", "preconditions": "[]", "mandates": "[]"
    }
    template = "{text}"
    context = {
        "rendered_prompt_sha256": runner.FROZEN_RENDERED_PROMPT_SHA256,
        "template_sha256": runner.sha256(template.encode()),
        "template_inputs": values, "domain_detection": None, "domain_key": "general",
        "domain_snippet": runner.DOMAIN_SNIPPETS["general"], "rendered_prompt": values["text"]
    }
    context_path = tmp_path / "context.json"
    context_path.write_text(json.dumps(context), encoding="utf-8")
    monkeypatch.setattr(runner, "load_source", lambda root: {
        "template": template, "template_sha256": runner.sha256(template.encode()),
        "domain_detector": lambda elements: None, "parser": lambda raw: json.loads(raw),
        "get_content": runner.response_content
    })
    monkeypatch.setattr(runner.subprocess, "check_output", lambda *a, **k: runner.FROZEN_CONTEXT_COMMIT)
    monkeypatch.setattr(runner, "require_hash", lambda *a, **k: None)
    code, captured = invoke_main(capsys, tmp_path, context_path, tmp_path)
    assert code == 1
    assert "Chunk prompt character-count mismatch" in captured.err
    assert "expected worksheet [24288, 24288, 24288, 24288, 12428]" in captured.err
    assert "observed [16000, 16000, 16000, 16000, 4140]" in captured.err


def test_main_reports_frozen_context_hash_mismatch(monkeypatch, capsys, tmp_path):
    context_path = tmp_path / "context.json"
    context_path.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(runner, "load_source", lambda root: {"template_sha256": runner.sha256(b"{text}")})
    monkeypatch.setattr(runner.subprocess, "check_output", lambda *a, **k: runner.FROZEN_CONTEXT_COMMIT)
    code, captured = invoke_main(capsys, tmp_path, context_path, tmp_path)
    assert code == 1
    assert "Frozen context file SHA-256 mismatch" in captured.err
