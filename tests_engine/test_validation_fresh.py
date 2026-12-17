"""Integrity tests for the fresh offline validation set.

These tests verify pre-registration, fixture structure, novelty,
deterministic regeneration and results consistency. They deliberately do
NOT re-run the evaluation (run-once rule, validation_fresh/PROTOCOL.md)
and do NOT assert that thresholds pass -- failures are findings.
"""
import hashlib
import importlib.util
import json
import os
from collections import Counter

ROOT = os.path.join(os.path.dirname(__file__), "..")
FRESH = os.path.join(ROOT, "validation_fresh")


def load(name):
    with open(os.path.join(FRESH, name), encoding="utf-8") as f:
        return json.load(f)


def sha256_file(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def test_protocol_hash_matches_recorded():
    recorded = open(os.path.join(FRESH, "PROTOCOL.sha256"),
                    encoding="utf-8").read().split()[0]
    assert sha256_file(os.path.join(FRESH, "PROTOCOL.md")) == recorded


def test_fixture_structure_counts():
    fx = load("fixtures.json")
    planted = [d for d in fx["documents"] if d["kind"] == "planted"]
    controls = [d for d in fx["documents"] if d["kind"] == "control"]
    assert len(planted) == 32
    assert len(controls) == 12
    assert sum(len(d["pairs"]) for d in planted) == 48
    assert Counter(len(d["pairs"]) for d in planted) == \
        Counter({1: 20, 2: 8, 3: 4})
    pair_types = Counter(p["pair_type"] for d in planted
                         for p in d["pairs"])
    assert len(pair_types) == 6 and set(pair_types.values()) == {8}
    strata = Counter(p["topic_stratum"] for d in planted
                     for p in d["pairs"])
    assert strata == Counter({"in_vocab": 24, "novel": 24})
    control_types = Counter(p["pair_type"] for d in controls
                            for p in d["pairs"])
    assert len(control_types) == 6 and set(control_types.values()) == {2}
    assert len(fx["classification_pool"]) == 72
    for d in fx["documents"]:
        assert 7000 <= d["chars"] <= 13000
        assert len(d["distractors"]) == 6


def test_pairs_cross_chunk_and_unique():
    fx = load("fixtures.json")
    for d in fx["documents"]:
        for p in d["pairs"]:
            assert not (set(p["a"]["chunk_ids"])
                        & set(p["b"]["chunk_ids"])), p["pair_id"]
            for m in ("a", "b"):
                assert 40 <= p[m]["normalised_length"] <= 500
                assert d["text"][p[m]["start"]:p[m]["end"]] == p[m]["quote"]


def test_fresh_authored_sentences_disjoint_from_old_set():
    import sys
    sys.path.insert(0, ROOT)
    from horizonseed_engine.registries import normalise
    old = json.load(open(os.path.join(ROOT, "validation", "fixtures.json"),
                         encoding="utf-8"))
    old_authored = set()
    for d in old["documents"]:
        old_authored.add(normalise(d["pair"]["a"]["quote"]))
        old_authored.add(normalise(d["pair"]["b"]["quote"]))
        for dist in d["distractors"]:
            old_authored.add(normalise(dist["quote"]))
    old_pool = {normalise(i["text"]) for i in old["classification_pool"]}
    fx = load("fixtures.json")
    for d in fx["documents"]:
        for p in d["pairs"]:
            assert normalise(p["a"]["quote"]) not in old_authored
            assert normalise(p["b"]["quote"]) not in old_authored
        for dist in d["distractors"]:
            assert normalise(dist["quote"]) not in old_authored
    for item in fx["classification_pool"]:
        assert normalise(item["text"]) not in old_pool


def test_labels_cover_pool_exactly():
    fx = load("fixtures.json")
    labels = load("classification_labels.json")["labels"]
    assert set(labels) == {i["id"] for i in fx["classification_pool"]}
    assert {v["label"] for v in labels.values()} <= {
        "constraint", "target", "instrument", "commitment", "assumption",
        "context"}


def test_fixtures_regenerate_byte_for_byte():
    spec = importlib.util.spec_from_file_location(
        "generate_fixtures_fresh",
        os.path.join(FRESH, "generate_fixtures.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    regenerated = json.dumps(module.build_fixtures(), indent=2,
                             sort_keys=True, ensure_ascii=False) + "\n"
    on_disk = open(os.path.join(FRESH, "fixtures.json"),
                   encoding="utf-8").read()
    assert regenerated == on_disk


def test_results_consistency_and_denominators():
    results = load("results.json")
    meta = results["meta"]
    assert meta["model_calls"] == 0
    assert meta["run_once_headline"] is True
    assert meta["protocol_sha256"] == sha256_file(
        os.path.join(FRESH, "PROTOCOL.md"))
    assert meta["fixtures_sha256"] == sha256_file(
        os.path.join(FRESH, "fixtures.json"))
    assert meta["labels_sha256"] == sha256_file(
        os.path.join(FRESH, "classification_labels.json"))
    assert meta["engine_hashes_match"] == \
        results["engine_hashes"]["all_match"]
    assert results["thresholds_total"] == 14
    assert results["thresholds_passed"] == sum(
        1 for t in results["thresholds"] if t["pass"])
    fx = results["fixtures_evaluation"]
    v = fx["verification"]
    assert v["tp"] + v["fp"] == v["precision"]["denominator"]
    assert v["tp"] + v["fn"] == 48
    assert v["recall"]["denominator"] == 48
    assert fx["ranking"]["precision_at_k"]["1"]["denominator"] > 0
    assert results["classification"]["accuracy"]["denominator"] == 72
    assert results["nds"]["deduped_claims"] > 0
    text = open(os.path.join(FRESH, "RESULTS.md"), encoding="utf-8").read()
    assert f"{results['thresholds_passed']}/14 thresholds met" in text
    assert "no model calls" in text.lower()
    assert "unadjudicated" in text.lower()
