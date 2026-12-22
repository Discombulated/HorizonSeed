from horizonseed_engine.source_provenance import bind_claims
from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery
from horizonseed_engine.formal import proof_verdict_id
import hashlib


def claim(quote, page=None):
    return {"claim_id": "C1", "quote": quote, "page": page}


def test_offsets_replay_unicode_and_whitespace():
    source = "Résumé.\n\nThe agency\n  requires  12 homes."
    result = bind_claims("D", source, [claim("The agency requires 12 homes.")])
    record = result["records"][0]
    assert result["complete"]
    assert source[record["start"]:record["end"]] == record["source_text"]
    assert record["source_text"] == "The agency\n  requires  12 homes."
    assert record["page"] is None
    assert record["pdf_byte_offsets"] is None


def test_repeated_text_requires_a_unique_page_match():
    source = "The agency must act.\fThe agency must act."
    assert not bind_claims("D", source, [claim("The agency must act.")])["complete"]
    result = bind_claims("D", source, [claim("The agency must act.", 2)])
    assert result["complete"]
    assert result["records"][0]["page"] == 2
    assert result["records"][0]["start"] == source.rindex("The agency")


def test_rewritten_or_wrong_page_quote_is_unresolved():
    source = "The agency must act.\fThe council may wait."
    for item in [claim("The agency shall act.", 1),
                 claim("The agency must act.", 2)]:
        result = bind_claims("D", source, [item])
        assert result["records"][0]["status"] == "unresolved"
        assert not result["complete"]


def test_line_end_hyphen_candidate_preserves_source_without_proving_it():
    source = "The agency requires a long-\nterm plan."
    result = bind_claims("D", source, [claim("The agency requires a longterm plan.")])
    record = result["records"][0]
    assert record["status"] == "reconstructed"
    assert source[record["start"]:record["end"]] == record["source_text"] == source
    assert record["transformation"] == "possible_line_end_hyphen_join"
    assert not result["complete"]


def test_bridge_records_original_input_and_blocks_changed_analysis():
    source = "The agency requires 12 homes. " + "1" * 25
    result = run_bridge("D", source)
    assert result["source_provenance"]["analysis_text_changed"]
    assert not result["fidelity_gate"]["gate_pass"]
    assert result["fidelity_gate"]["analysis_text_changed"]
    assert all(p["verdict"] != "proven_violated" for p in result["proof_objects"])


def test_demoted_proof_identity_reflects_final_verdict():
    source = ("Alpha requires 60 MW of grid power capacity in Scotland in 2027. "
              "Grid power capacity is capped at 50 MW in Scotland in 2027. "
              + "1" * 25)
    proofs = run_bridge("D", source)["proof_objects"]
    assert proofs
    for proof in proofs:
        assert proof["verdict"] != "proven_violated"
        assert proof["verdict_id"] == proof_verdict_id(proof, proof["verdict"])


def test_discovery_preserves_bridge_source_gate():
    first = "Alpha requires 60 MW of grid power capacity in Scotland in 2027."
    source = (first + " Grid power capacity is capped at 50 MW in Scotland in 2027. "
              + first)
    result = run_discovery([("D", source)])
    gate = result["fidelity_gates"]["D"]
    assert not gate["source_binding_complete"]
    assert not gate["gate_pass"]
    assert not any(p["verdict"] == "proven_violated" for p in result["proof_objects"])


def test_manifest_binds_pdf_identity_and_rejects_tampering():
    source = "The agency must deliver 12 homes."
    digest = hashlib.sha256(source.encode()).hexdigest()
    pdf_hash = "a" * 64
    manifest = {"version": "pdf-source-manifest/1", "pdf_sha256": pdf_hash,
                "text_sha256": digest, "complete": True, "page_count_matches": True,
                "coordinate_system": "unicode_code_points_half_open",
                "pages": [{"document_id": "D", "pdf_sha256": pdf_hash,
                           "page": 1, "start": 0, "end": len(source),
                           "text_sha256": digest, "method": "tesseract",
                           "confidence": None, "sparse": False}]}
    result = bind_claims("D", source, [claim(source, 1)], source_manifest=manifest)
    assert result["complete"]
    assert result["records"][0]["pdf_sha256"] == pdf_hash
    assert result["records"][0]["extraction_method"] == "tesseract"
    bad = bind_claims("D", source + "!", [claim(source, 1)], source_manifest=manifest)
    assert not bad["complete"]
    assert "text_hash_mismatch" in bad["manifest_errors"]
    wrong_version = bind_claims("D", source, [claim(source, 1)],
                                source_manifest=manifest, document_version="v2")
    assert "document_version_mismatch" in wrong_version["manifest_errors"]
    bridge = run_bridge("D", source + "!", source_manifest=manifest)
    assert not bridge["fidelity_gate"]["gate_pass"]
