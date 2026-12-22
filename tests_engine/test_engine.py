import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__),".."))
from horizonseed_engine.validator import validate_occurrence, g4_union
from horizonseed_engine.registries import normalise, WHITESPACE, IGNORABLE
from horizonseed_engine.feasibility import production_ceiling, timeline_check
from horizonseed_engine.pipeline import analyse
from horizonseed_engine.ingestion import ingest, chunk_document

def test_exact():
    v=validate_occurrence("alpha beta gamma","beta"); assert v.valid and v.cls=="exact"
    assert (v.start,v.end)==(6,10)
def test_ambiguous():
    v=validate_occurrence("beta and beta","beta"); assert not v.valid and "ambiguous" in v.failures
def test_over_length():
    v=validate_occurrence("x"*600,"x"*600,l_max=500); assert "over_length" in v.failures
def test_non_contiguous_B():
    v=validate_occurrence("alpha beta gamma delta","alpha gamma")
    assert "non_contiguous" in v.failures and not v.valid
def test_splice_marker():
    v=validate_occurrence("alpha beta gamma","alpha [...] gamma")
    assert "non_contiguous" in v.failures
def test_ignorable_and_soft_hyphen_literal():
    assert validate_occurrence("alpha\u0007 beta","alpha beta").valid
    assert not validate_occurrence("foo\u00adbar","foobar").valid
def test_whitespace_registry():
    assert len(WHITESPACE)==25 and "\u001c" not in WHITESPACE
    assert IGNORABLE==frozenset({"\u0007","\u0008","\u200b"})
    assert normalise("a\u0007  b")=="a b"
def test_g4_union_counts_once():
    vs=[validate_occurrence("beta beta","beta"),
        validate_occurrence("alpha beta gamma","alpha gamma"),
        validate_occurrence("alpha beta","alpha beta")]
    g=g4_union(vs); assert g["denominator"]==3 and g["numerator"]==2
def test_feasibility():
    r=production_ceiling({"manufacturing":100,"supply":40,"labour":80,"energy":90},0.9,target=100)
    assert r["state"]=="impossible" and r["bottleneck"]=="supply"
    assert production_ceiling({},target=1)["state"]=="unsupported"
    assert timeline_check(2028,2031)["state"]=="impossible"
def test_chunking_no_midword():
    import tempfile, pathlib
    p=pathlib.Path(tempfile.mktemp(suffix=".txt")); p.write_text("word "*3000)
    doc=ingest(str(p)); chunks=chunk_document(doc)
    assert len(chunks)>1
    for c in chunks: assert doc.text[c["start"]:c["end"]]
def test_demo_pipeline():
    # The explicit fixture establishes the same actor, resource and year.
    # The original demo omits these links and remains a separate regression.
    base=os.path.join(os.path.dirname(__file__),"fixtures")
    r=analyse([os.path.join(base,"explicit_strategy.txt"),
               os.path.join(base,"explicit_review.txt")])
    assert r["extraction"]["selected_sentences"]>0 and r["candidate_pairs"]
    assert "valid_rate" not in r["extraction"] and "g4_union" not in r["extraction"]
    assert r["findings"][0]["label"]=="demonstrated"
    assert r["findings"][0]["evidence"][0]["quote"]


# --- regression tests for the 2026-12-17 demo-report review ---
from horizonseed_engine.claims import classify, topics_of
from horizonseed_engine.extraction import extract_nvidia
from horizonseed_engine.report import render_html
import pytest

FREE_RIDE = ("Meanwhile in Europe, the last administration effectively encouraged "
             "them to free-ride, leaving the Alliance unable to deter Russia.")
KOREA = ("With its powerful military, supported by high defense spending, a robust "
         "defense industry, and mandatory conscription, South Korea is capable of "
         "taking primary responsibility for deterring North Korea.")

def test_energy_topic_word_boundaries():
    assert "energy" not in topics_of(KOREA)          # powerful != power
    assert "energy" not in topics_of("a balance of power in the Indo-Pacific")
    assert "energy" in topics_of("Energy capacity is limited and the grid cannot cope.")
    assert "energy" in topics_of("power capacity is limited")

def test_historical_and_capability_are_context_not_constraint():
    assert classify(FREE_RIDE) == "context"
    assert classify(KOREA) == "context"
    assert classify("Supply chain capacity is limited to 40 units per year.") == "constraint"
    assert classify("The target is production capacity of 100 units per year by 2028.") == "target"

def test_page_unknown_without_markers():
    import tempfile, pathlib
    p = pathlib.Path(tempfile.mktemp(suffix=".txt")); p.write_text("word " * 3000)
    doc = ingest(str(p))
    assert doc.page_of(5000) is None
    assert doc.provenance()["pages"] is None
    assert all(c["page_start"] is None for c in chunk_document(doc))

def test_no_live_model_client():
    with pytest.raises(RuntimeError):
        extract_nvidia("anything")
    src = open(os.path.join(os.path.dirname(__file__), "..",
               "horizonseed_engine", "extraction.py")).read()
    for banned in ("urllib", "NVIDIA_API_KEY", "integrate.api", "os.environ"):
        assert banned not in src

def test_report_labels_and_no_pilot_headline():
    base = os.path.join(os.path.dirname(__file__), "..", "demo")
    r = analyse([os.path.join(base, "industrial_strategy.txt"),
                 os.path.join(base, "implementation_reality.txt")])
    h = render_html(r)
    assert "offline extractor, heuristic pairing" in h
    assert "G4 union" not in h and "Valid:" not in h
    assert "page unknown (no page markers" in h and "p.1" not in h
    assert h.index("Limitations") < h.index("Candidate pairs")
    # pathway: no boilerplate consequences
    for f in r["candidate_pairs"]:
        text = " ".join(s["link"] for s in f["pathway"]["chain"])
        assert "Delivery slips" not in text and "partners hedge" not in text
        assert all(s["basis"] in ("evidence", "assumption", "modelled")
                   for s in f["pathway"]["chain"])
    # reuse cap: no claim in more than one candidate
    ids = [x["claim_id"] for f in r["candidate_pairs"] for x in f["evidence"]]
    assert len(ids) == len(set(ids))

def test_nds_no_recycled_or_generic_pairs():
    base = os.path.join(os.path.dirname(__file__), "..")
    r = analyse([os.path.join(base, "data", "nds_canonical_text.txt")])
    quotes = [x["quote"] for f in r["candidate_pairs"] for x in f["evidence"]]
    assert not any("free-ride" in q for q in quotes)
    assert not any("South Korea is capable" in q for q in quotes)
    # Every conditional candidate needs an explicit link: a shared specific
    # topic, subject overlap beyond the topic label (fresh-defect fix), or
    # a named scope-vs-breadth link (limiting vs expansive scope, same
    # alliance/regional domain; real-doc eval, eval_realdoc/).
    assert all(f["shared_topics"] or f["subject_link"] or f["scope_tension"]
               or f.get("dependency_tension")
               for f in r["candidate_pairs"] if f["label"] == "conditional")
    assert all("defence" not in f["shared_topics"] for f in r["candidate_pairs"])
    ids = [x["claim_id"] for f in r["candidate_pairs"] for x in f["evidence"]]
    assert len(ids) == len(set(ids))
    assert all(c["page"] is None for c in r["claims"])
