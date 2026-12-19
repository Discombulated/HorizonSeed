"""Tests for validation/ (offline labelled validation) and regression tests
for the engine bugs it found. See validation/PROTOCOL.md / RESULTS.md.
No model calls; IR2023 is not used."""
import hashlib
import importlib.util
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from horizonseed_engine.claims import Claim, classify, structure
from horizonseed_engine.extraction import split_sentences
from horizonseed_engine.ingestion import Document, chunk_document
from horizonseed_engine.registries import normalise, normalised_length
from horizonseed_engine.validator import validate_occurrence
from horizonseed_engine.verification import verify_pair

ROOT = os.path.join(os.path.dirname(__file__), "..")
VAL = os.path.join(ROOT, "validation")


def load_json(name):
    return json.load(open(os.path.join(VAL, name), encoding="utf-8"))


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(
        name, os.path.join(VAL, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --- fixture integrity -------------------------------------------------------
def test_fixture_counts_and_types():
    fx = load_json("fixtures.json")
    assert fx["seed"] == 20261217
    planted = [d for d in fx["documents"] if d["kind"] == "planted"]
    controls = [d for d in fx["documents"] if d["kind"] == "control"]
    assert len(planted) == 30 and len(controls) == 10
    for group in (planted, controls):
        types = {d["pair_type"] for d in group}
        assert len(types) == 5
        assert {d["stratum"] for d in group} == {"synthetic", "real_nds"}


def test_fixture_eligibility_length_containment():
    fx = load_json("fixtures.json")
    for d in fx["documents"]:
        assert 6000 <= len(d["text"]) <= 12000
        assert hashlib.sha256(d["text"].encode()).hexdigest() == d["sha256"]
        doc = Document(d["doc_id"], d["doc_id"], "fixtures.json", "1",
                       d["text"], d["sha256"], len(d["text"]), [])
        chunks = chunk_document(doc, size=fx["chunk"]["size"],
                                overlap=fx["chunk"]["overlap"])
        members = [d["pair"]["a"], d["pair"]["b"]] + d["distractors"]
        for m in members:
            assert 40 <= normalised_length(m["quote"]) <= fx["l_max"]
            assert normalise(d["text"]).count(normalise(m["quote"])) == 1
            assert m["quote"] in split_sentences(d["text"])
            assert d["text"][m["start"]:m["end"]] == m["quote"]
            containing = [c["id"] for c in chunks
                          if c["start"] <= m["start"] and m["end"] <= c["end"]]
            assert containing == m["chunk_ids"]
        # planted/control pair crosses chunk boundaries: no shared chunk
        assert not (set(d["pair"]["a"]["chunk_ids"])
                    & set(d["pair"]["b"]["chunk_ids"]))


def test_generator_deterministic():
    gen = load_module("generate_fixtures", "generate_fixtures.py")
    assert gen.build_fixtures() == load_json("fixtures.json")


def test_classification_labels_cover_pool():
    fx = load_json("fixtures.json")
    labels = load_json("classification_labels.json")["labels"]
    assert len(labels) >= 60
    assert {l["id"] for l in labels} == {p["id"] for p in fx["classification_pool"]}
    assert {l["label"] for l in labels} <= {
        "constraint", "target", "instrument", "commitment", "assumption",
        "context"}


def test_protocol_hash_recorded_and_unchanged():
    digest = hashlib.sha256(
        open(os.path.join(VAL, "PROTOCOL.md"), "rb").read()).hexdigest()
    recorded = open(os.path.join(VAL, "PROTOCOL.sha256")).read().split()[0]
    assert digest == recorded


def test_results_schema_and_denominators():
    res = load_json("results.json")
    assert res["meta"]["model_calls"] == 0
    assert res["meta"]["ir2023_used"] is False
    assert res["meta"]["protocol_sha256"] == hashlib.sha256(
        open(os.path.join(VAL, "PROTOCOL.md"), "rb").read()).hexdigest()
    assert len(res["thresholds"]) == 12
    vf = res["fixtures"]["verification"]
    assert vf["precision"]["denominator"] == vf["tp"] + vf["fp"]
    assert vf["recall_end_to_end"]["denominator"] == 30
    assert res["classification"]["accuracy"]["denominator"] >= 60
    # NDS candidates are unadjudicated, never a false-positive rate
    assert "unadjudicated" in res["nds"]["caveat"]
    assert "false_positive_rate" not in json.dumps(res["nds"])


# --- regression tests for bugs found by validation ---------------------------
def test_classify_cue_inflections_and_limitation_phrases():
    assert classify("The Department aims for complete energy "
                    "self-sufficiency by 2029.") == "target"
    assert classify("Existing capacity is capped at 30 units per year "
                    "until new facilities open.") == "constraint"
    assert classify("Semiconductor capacity remains limited, and full "
                    "output is unavailable until 2032.") == "constraint"
    assert classify("The government pledges to defend allied "
                    "territory.") == "commitment"
    assert classify("The assessment assumes no major war occurs.") == "assumption"
    # noun forms are not instrument verbs: procurement / investment alone
    # must not flip a commitment to instrument
    assert classify("We shall maintain domestic procurement production "
                    "for national security needs.") == "commitment"
    assert classify("We must be good stewards of that generational "
                    "investment in defence.") == "commitment"


def test_forecast_with_will_is_assumption_not_commitment():
    assert classify("Analysts project that demand for interceptors will "
                    "rise sharply in a crisis.") == "assumption"
    assert classify("We anticipate allied contributions will increase.") \
        == "assumption"
    # a plain pledge with will is still a commitment
    assert classify("We will stand by our allies.") == "commitment"


def _claim(cid, quote, kind, polarity="positive", numbers=None, years=None):
    return Claim(cid, "doc", 0, quote, 0, len(quote), None, kind,
                 ["semiconductors"], numbers or [], years or [], polarity)


def test_will_not_and_shall_not_are_negative_polarity():
    text = ("We shall maintain domestic semiconductor production. "
            "We shall not maintain domestic semiconductor production.")
    doc = Document("doc", "doc", "x", "1", text, "", len(text), [])
    chunk = {"id": 0}
    pos = structure("C1", doc, chunk, validate_occurrence(
        text, "We shall maintain domestic semiconductor production."))
    neg = structure("C2", doc, chunk, validate_occurrence(
        text, "We shall not maintain domestic semiconductor production."))
    assert pos.polarity == "positive" and neg.polarity == "negative"
    pair = {"score": 0, "shared_topics": ["semiconductors"]}
    assert verify_pair(pos, neg, pair)["label"] == "conditional"


def test_compatible_numeric_pair_is_not_a_candidate():
    target = _claim("C1", "The target is semiconductor capacity of 30 "
                          "units per year by 2030.", "target",
                    numbers=[{"value": 30.0, "unit": "units"}],
                    years=[2030])
    limit = _claim("C2", "Semiconductor output cannot exceed 90 units "
                         "per year with existing facilities.", "constraint",
                   polarity="negative",
                   numbers=[{"value": 90.0, "unit": "units"}])
    pair = {"score": 0, "shared_topics": ["semiconductors"]}
    result = verify_pair(target, limit, pair)
    assert result["label"] == "unsupported"
    assert any("at or below" in r for r in result["reasons"])


def test_incompatible_numeric_pair_still_demonstrated():
    target = _claim("C1", "The target is semiconductor capacity of 100 "
                          "units per year by 2028.", "target",
                    numbers=[{"value": 100.0, "unit": "units"}],
                    years=[2028])
    limit = _claim("C2", "Semiconductor capacity is limited to 40 units "
                         "per year through 2028.", "constraint",
                   polarity="negative",
                   numbers=[{"value": 40.0, "unit": "units"}])
    pair = {"score": 0, "shared_topics": ["semiconductors"]}
    assert verify_pair(target, limit, pair)["label"] == "demonstrated"


def test_compatible_numeric_with_dependency_alone_rejected():
    target = _claim("C1", "The target is domestic semiconductor capacity "
                          "of 30 units per year.", "target",
                    numbers=[{"value": 30.0, "unit": "units"}])
    limit = _claim("C2", "Semiconductor output cannot exceed 90 units "
                         "per year and depends on foreign suppliers.",
                   "constraint", polarity="negative",
                   numbers=[{"value": 90.0, "unit": "units"}])
    pair = {"score": 0, "shared_topics": ["semiconductors"]}
    result = verify_pair(target, limit, pair)
    assert result["label"] == "unsupported"
    assert result["incompatibility"]["gates"][
        "constraint_prevents"]["status"] == "fail"
