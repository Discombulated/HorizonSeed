import ast
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "run27_pass1_context_capture", ROOT / "tools" / "run27_pass1_context_capture.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
blob_sha, build_context, build_full_template_context, context_hash, normalize, replay = (
    MODULE.blob_sha, MODULE.build_context, MODULE.build_full_template_context,
    MODULE.context_hash, MODULE.normalize, MODULE.replay
)

def parse_fenced_json(raw):
    raw = raw.strip()
    fence = chr(96) * 3
    if raw.startswith(fence + "json"):
        raw = raw[len(fence + "json"):].strip()
        if raw.endswith(fence):
            raw = raw[:-len(fence)].strip()
    return json.loads(raw)

def parsed_chunk(actor, instrument, number):
    return {
        "actors": [actor],
        "policy_instruments": [{"name": instrument, "description": f"Mechanism for {instrument}"}],
        "numbers": [number], "timing": [], "geography": [], "dependencies": [],
        "constraints": [], "preconditions": [], "mandates": [],
    }

def test_normalize_adds_missing_fields_without_mutating_input():
    original = {"actors": ["DoW"]}
    normalized = normalize(original)
    assert normalized is not None
    assert normalized["actors"] == ["DoW"]
    assert normalized["policy_instruments"] == []
    assert "policy_instruments" not in original

def test_context_merge_preserves_chunk_order_and_deduplicates():
    first = parsed_chunk("DoW", "Instrument A", "10%")
    second = parsed_chunk("NATO", "Instrument B", "20%")
    second["actors"].append("DoW")
    context = build_context([first, second])
    assert context["actors"] == ["DoW", "NATO"]
    assert [x["name"] for x in context["instruments"]] == ["Instrument A", "Instrument B"]
    assert context["elements"]["numbers"] == ["10%", "20%"]
    assert context["domain_detection_elements"]["policy_instruments"] == [
        {"name": "Instrument A", "description": "Mechanism for Instrument A"},
        {"name": "Instrument B", "description": "Mechanism for Instrument B"},
    ]



def test_full_template_context_uses_production_domain_result_and_hashes_payload():
    pass1 = build_context([parsed_chunk("DoW", "Defense procurement", "10%")])
    seen = {}
    def detector(elements):
        seen.update(elements)
        return {"top_domain": "defense", "confidence": 1.0, "all_signals": {"defense": 4}}
    template = "Domain={domain_snippet}\\nActors={actors}\\nDoc={text}"
    payload = build_full_template_context(pass1, "canonical source", detector, template)
    assert seen["policy_instruments"] == pass1["domain_detection_elements"]["policy_instruments"]
    assert payload["domain_key"] == "defense"
    assert "burden‑sharing contradictions" in payload["domain_snippet"]
    assert payload["template_sha256"] == MODULE.sha256(template.encode("utf-8"))
    assert payload["rendered_prompt_sha256"] == MODULE.sha256(payload["rendered_prompt"].encode("utf-8"))
    unhashed = {k: v for k, v in payload.items() if k != "payload_sha256"}
    assert payload["payload_sha256"] == context_hash(unhashed)
    assert payload["pass1_context_sha256"] == context_hash(pass1)

def test_context_accepts_the_pinned_comparison_unique_helper():
    calls = []
    def comparison_unique(dst, values):
        calls.append(len(values or []))
        for value in values or []:
            if value not in dst:
                dst.append(value)
    first = parsed_chunk("DoW", "Instrument A", "10%")
    build_context([first], comparison_unique)
    assert len(calls) == 9

def test_saved_raw_response_replay_rebuilds_identical_context_hash_in_chunk_order():
    chunk_1 = parsed_chunk("DoW", "Instrument A", "10%")
    chunk_2 = parsed_chunk("NATO", "Instrument B", "20%")
    fence = chr(96) * 3
    raw_records = [
        {"stage": "chunked_fallback", "chunk_index": 2, "status": "response_received",
         "raw_content": fence + "json\n" + json.dumps(chunk_2) + "\n" + fence},
        {"stage": "chunked_fallback", "chunk_index": 1, "status": "response_received",
         "raw_content": fence + "json\n" + json.dumps(chunk_1) + "\n" + fence},
        {"chunk_index": 1, "status": "request_failed", "error": "transient"},
    ]
    ordered, rebuilt = replay(raw_records, parse_fenced_json)
    expected = build_context([chunk_1, chunk_2])
    assert ordered == [chunk_1, chunk_2]
    assert context_hash(rebuilt) == context_hash(expected)

def test_replay_fails_closed_when_chunk_index_is_missing():
    raw_records = [{
        "stage": "chunked_fallback", "chunk_index": 2, "status": "response_received",
        "raw_content": json.dumps(parsed_chunk("NATO", "Instrument B", "20%")),
    }]
    try:
        replay(raw_records, parse_fenced_json)
    except RuntimeError as exc:
        assert "expected indices" in str(exc)
    else:
        raise AssertionError("missing chunk must fail closed")



def test_replay_fails_closed_when_the_final_fallback_chunk_is_missing():
    raw_records = [{
        "stage": "chunked_fallback", "chunk_index": 1, "status": "response_received",
        "raw_content": json.dumps(parsed_chunk("DoW", "Instrument A", "10%")),
    }]
    try:
        replay(raw_records, parse_fenced_json, expected_chunk_count=2)
    except RuntimeError as exc:
        assert "expected indices" in str(exc)
    else:
        raise AssertionError("missing final chunk must fail closed")

def test_whole_document_replay_uses_saved_raw_response_and_strip_prose():
    whole = parsed_chunk("DoW", "Whole-document instrument", "63,020 chars")
    raw_records = [{
        "stage": "whole_document", "chunk_index": 0, "status": "response_received",
        "accepted_for_context": True, "raw_content": "prefix " + json.dumps(whole) + " suffix",
    }]
    def strip_prose(raw):
        return raw[raw.find("{"):raw.rfind("}") + 1]
    ordered, rebuilt = replay(
        raw_records, parse_fenced_json, None, "whole_document", strip_prose, 3
    )
    assert ordered == [whole]
    assert context_hash(rebuilt) == context_hash(build_context([whole]))

def test_git_blob_sha_uses_git_blob_header():
    assert blob_sha(b"test\n") == "9daeafb9864cf43055ae93beb0afd6c7d144bfa4"


def test_defaults_resolve_module_level_literal_names_and_fail_closed():
    module_tree = ast.parse("MAX_CALLS = 350\\ndef example(retries=1, max_total_calls=MAX_CALLS):\\n    pass\\n")
    fn = next(node for node in module_tree.body
              if isinstance(node, ast.FunctionDef) and node.name == "example")
    resolved = MODULE.defaults(fn, module_tree)
    assert resolved == {"retries": 1, "max_total_calls": 350}

    unresolved_tree = ast.parse("def example(limit=UNDECLARED_LIMIT):\\n    pass\\n")
    unresolved_fn = unresolved_tree.body[0]
    try:
        MODULE.defaults(unresolved_fn, unresolved_tree)
    except RuntimeError as exc:
        assert "UNDECLARED_LIMIT" in str(exc)
    else:
        raise AssertionError("unresolved Name default must fail closed")
