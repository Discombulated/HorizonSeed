"""Synthetic pilot-records tests. No model call, no real rev1 records
(they are not local); every record here is fabricated in-test."""
import hashlib
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from horizonseed_engine.cli import main as cli_main
from horizonseed_engine.records import (
    REPORTED_REV1, UNSUPPORTED_CATEGORIES, analyse_from_records,
    classify_unsupported, load_chunks, parse_record_quotes)
from horizonseed_engine.ingestion import ingest
from horizonseed_engine.report import render_html

SOURCE = (
    "The department will deliver 100 units per year by 2028 to strengthen "
    "domestic production capacity. "
    "Supply chain capacity is limited to 40 units per year because imported "
    "semiconductors remain scarce. "
    "Energy grid capacity cannot support new factories without additional "
    "power generation investment. "
    "The workforce programme will train engineers for semiconductor fabs "
    "across the region."
)

UNSUPPORTED_EXAMPLES = {
    "explicit_marker_splice":
        "The department will deliver 100 units [...] domestic production capacity.",
    "fragment_splice":
        "The department will deliver 100 units per year imported "
        "semiconductors remain scarce.",
    "near_miss_small_edit":
        "The department will provide 100 units per year by 2028 to "
        "strengthen domestic production capacity.",
    "truncation_or_extension":
        "The department will deliver 100 units per year by 2028 to "
        "strengthen domestic production capacity immediately.",
    "paraphrase_no_anchor":
        "Officials intend to boost yearly output substantially over the "
        "coming years ahead.",
    "other":
        "Domestic production capacity by 2028 will strengthen the "
        "department units per year deliver.",
}


def _record(quotes, chunk_id=0, **extra):
    rec = {"chunk_id": chunk_id, "repeat": 1, "attempt": 0,
           "model": "synthetic-test-model", "revision": 1,
           "prompt_sha256": "0" * 64, "http_status": 200,
           "started_utc": "2026-12-17T00:00:00+00:00",
           "error": None,
           "raw": json.dumps({"choices": [{"message": {
               "content": json.dumps({"quotes": quotes})}}]})}
    rec.update(extra)
    return rec


def _write(tmp_path, records, source=SOURCE):
    src = tmp_path / "source.txt"
    src.write_text(source, encoding="utf-8")
    recs = tmp_path / "pilot-records.jsonl"
    recs.write_text("".join(
        (r if isinstance(r, str) else json.dumps(r)) + "\n" for r in records),
        encoding="utf-8")
    return str(recs), str(src)


@pytest.mark.parametrize("category,quote", sorted(UNSUPPORTED_EXAMPLES.items()))
def test_unsupported_categories(category, quote):
    out = classify_unsupported(quote, SOURCE)
    assert out["category"] == category, out
    # Token-overlap evidence vs best source sentence is always present.
    assert out["best_source_sentence"]
    assert 0.0 <= out["containment"] <= 1.0
    assert 0.0 <= out["jaccard"] <= 1.0
    assert out["quote_token_count"] > 0
    assert out["rationale"]


def test_all_categories_covered():
    assert set(UNSUPPORTED_EXAMPLES) == set(UNSUPPORTED_CATEGORIES)


def test_mid_word_truncation():
    out = classify_unsupported(
        "The department will deliver 100 units per year by 2028 to "
        "strengthen domestic production capac", SOURCE)
    assert out["category"] == "truncation_or_extension", out


def test_strict_parse_no_repair():
    assert parse_record_quotes(_record(["a quote"])) == ["a quote"]
    with pytest.raises(ValueError):
        parse_record_quotes({"error": {"type": "HTTPError"}, "raw": None})
    with pytest.raises(ValueError):  # content not JSON: no repair
        parse_record_quotes({"raw": json.dumps({"choices": [{"message": {
            "content": "not json"}}]})})
    with pytest.raises(ValueError):  # quotes not a list of strings
        parse_record_quotes({"raw": json.dumps({"choices": [{"message": {
            "content": json.dumps({"quotes": [1]})}}]})})
    with pytest.raises(ValueError):  # content null (the failed first run)
        parse_record_quotes({"raw": json.dumps({"choices": [{"message": {
            "content": None}}]})})


def test_analyse_from_records_metrics_and_pipeline(tmp_path):
    valid = ["The department will deliver 100 units per year by 2028 to "
             "strengthen domestic production capacity.",
             "Supply chain capacity is limited to 40 units per year because "
             "imported semiconductors remain scarce."]
    records = [
        _record(valid + [UNSUPPORTED_EXAMPLES["near_miss_small_edit"]]),
        _record(valid),                      # repeat: deduped for pairing
        _record([]),                         # empty valid call
        {"chunk_id": 0, "error": {"type": "HTTPError"}, "raw": None},
        "{malformed jsonl line",
    ]
    recs, src = _write(tmp_path, records)
    r = analyse_from_records(recs, src)
    e = r["extraction"]
    assert e["calls_attempted"] == 5
    assert e["valid_calls"] == 3 and e["empty_calls"] == 1
    assert e["G5_call_validity"]["numerator"] == 3
    assert e["G5_call_validity"]["denominator"] == 5
    assert e["raw_occurrences"] == 5 and e["valid_occurrences"] == 4
    assert e["M0"]["rate"] == pytest.approx(0.8)
    assert e["G3_unsupported"]["numerator"] == 1
    assert e["G3_unsupported"]["pass"] is False  # 20% > 5%: fail not hidden
    assert e["unsupported_breakdown"]["near_miss_small_edit"]["count"] == 1
    assert sum(v["count"] for v in e["unsupported_breakdown"].values()) == 1
    assert len(r["unsupported_quotes"]) == 1
    assert r["unsupported_quotes"][0]["best_source_sentence"]
    # Valid claims fed structure/pair/verify: deduped to 2, paired candidate.
    assert len(r["claims"]) == 2
    assert r["candidate_pairs"], r
    assert r["candidate_pairs"][0]["evidence"][0]["quote"]
    # Limitations first, G3 rev1 failure + provenance requirement up front.
    lim = " ".join(r["limitations"])
    assert "6.06%" in lim and "FAIL" in lim and "120/200" in lim
    assert "provenance" in lim.lower()
    assert e["provenance"]["provenance_missing"] == []
    assert e["provenance"]["reported_rev1"] == REPORTED_REV1
    assert REPORTED_REV1["G3_pass"] is False
    assert REPORTED_REV1["records_local"] is False


def test_provenance_missing_flagged(tmp_path):
    rec = _record(["The department will deliver 100 units per year by 2028 "
                   "to strengthen domestic production capacity."])
    for k in ("model", "revision", "prompt_sha256", "started_utc"):
        del rec[k]
    recs, src = _write(tmp_path, [rec])
    r = analyse_from_records(recs, src)
    missing = r["extraction"]["provenance"]["provenance_missing"]
    assert {"models", "revisions", "prompt_sha256", "started_utc"} <= set(missing)


def test_chunks_file_verified_fail_closed(tmp_path):
    recs, src = _write(tmp_path, [_record([
        "The department will deliver 100 units per year by 2028 to "
        "strengthen domestic production capacity."])])
    doc = ingest(src)
    good = tmp_path / "chunks.json"
    good.write_text(json.dumps({
        "source_sha256": doc.sha256,
        "chunks": [{"id": 0, "start": 0, "end": len(SOURCE),
                    "sha256": hashlib.sha256(
                        SOURCE.encode()).hexdigest()}]}), encoding="utf-8")
    r = analyse_from_records(recs, src, chunks_path=str(good))
    assert r["extraction"]["valid_occurrences"] == 1
    assert "approved chunk list" in r["extraction"]["provenance"]["chunks_source"]
    bad = tmp_path / "bad-chunks.json"
    bad.write_text(json.dumps({
        "source_sha256": "f" * 64,
        "chunks": [{"id": 0, "start": 0, "end": len(SOURCE),
                    "sha256": "f" * 64}]}), encoding="utf-8")
    with pytest.raises(ValueError):
        analyse_from_records(recs, src, chunks_path=str(bad))
    with pytest.raises(ValueError):
        load_chunks(str(bad), doc)


def test_unknown_chunk_and_span_mismatch_are_invalid_calls(tmp_path):
    records = [_record(["anything at all here"], chunk_id=99),
               _record(["anything at all here"], chunk_start=5, chunk_end=9)]
    recs, src = _write(tmp_path, records)
    r = analyse_from_records(recs, src)
    assert r["extraction"]["valid_calls"] == 0
    assert r["extraction"]["raw_occurrences"] == 0
    assert r["extraction"]["M0"]["rate"] is None


def test_records_html_limitations_first_and_g3_fail_visible(tmp_path):
    recs, src = _write(tmp_path, [_record(
        list(UNSUPPORTED_EXAMPLES.values()))])
    r = analyse_from_records(recs, src)
    h = render_html(r)
    assert h.index("Limitations") < h.index("Candidate pairs")
    assert "6.06%" in h and "FAIL" in h
    assert "Unsupported breakdown" in h
    for cat in UNSUPPORTED_CATEGORIES:
        assert cat in h
    assert "pilot-records extraction" in h


def test_cli_analyse_records(tmp_path, capsys):
    recs, src = _write(tmp_path, [_record([
        "The department will deliver 100 units per year by 2028 to "
        "strengthen domestic production capacity.",
        UNSUPPORTED_EXAMPLES["explicit_marker_splice"]])])
    html_out, json_out = tmp_path / "r.html", tmp_path / "r.json"
    rc = cli_main(["analyse-records", "--records", recs, "--source", src,
                   "--html", str(html_out), "--json", str(json_out)])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["G3_unsupported"]["pass"] is False
    assert out["unsupported_breakdown"]["explicit_marker_splice"]["count"] == 1
    assert html_out.exists() and json_out.exists()
    saved = json.loads(json_out.read_text(encoding="utf-8"))
    assert saved["extraction"]["M0"]["numerator"] == 1
    # Missing records file fails cleanly, no traceback-as-success.
    rc = cli_main(["analyse-records", "--records", str(tmp_path / "nope.jsonl"),
                   "--source", src, "--html", str(html_out),
                   "--json", str(json_out)])
    assert rc == 2


def test_no_live_client_in_records_module():
    src = open(os.path.join(os.path.dirname(__file__), "..",
               "horizonseed_engine", "records.py")).read()
    for banned in ("urllib", "NVIDIA_API_KEY", "integrate.api", "os.environ",
                   "requests", "socket"):
        assert banned not in src
