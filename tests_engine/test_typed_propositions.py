from horizonseed_engine.evidence_bridge import BridgeClaim
from horizonseed_engine.formal import typed_propositions


def test_non_numeric_claim_is_preserved_as_typed_proposition():
    claim = BridgeClaim(
        claim_id="DOC-1-C1",
        doc_id="DOC-1",
        quote="The ministry commits to expand domestic production.",
        page=4,
        column=1,
        kind="commitment",
        typing_basis="explicit_commitment_cue",
        actor="The ministry",
    )

    propositions = typed_propositions(claim)

    assert len(propositions) == 1
    proposition = propositions[0]
    assert proposition.proposition_id == "DOC-1-C1-P1"
    assert proposition.predicate == "commitment"
    assert proposition.claim_kind == "commitment"
    assert proposition.typing_basis == "explicit_commitment_cue"
    assert proposition.subject == "The ministry"
    assert proposition.interval.known is False
    assert proposition.interval.kind == "unknown"
    assert proposition.evidence_ref == {
        "claim_id": "DOC-1-C1",
        "doc_id": "DOC-1",
        "locator": "page 4, column 1",
        "quote_hash": claim.quote_hash,
    }


def test_numeric_proposition_preserves_numeric_role_and_claim_type():
    quote = "The grid requires 60 MW of additional capacity."
    start = quote.index("60")
    claim = BridgeClaim(
        claim_id="DOC-2-C1",
        doc_id="DOC-2",
        quote=quote,
        page=7,
        column=0,
        kind="constraint",
        typing_basis="numeric_requirement",
        actor="The grid",
        numeric=[{
            "role": "demand",
            "resource": "electricity",
            "resource_key": "electricity_capacity",
            "value_normalised": 60.0,
            "value_high_normalised": None,
            "unit_base": "MW",
            "currency": None,
            "span": [start, start + 2],
        }],
    )

    propositions = typed_propositions(claim)

    assert len(propositions) == 1
    proposition = propositions[0]
    assert proposition.predicate == "demand"
    assert proposition.claim_kind == "constraint"
    assert proposition.typing_basis == "numeric_requirement"
    assert proposition.resource_key == "electricity_capacity"
    assert proposition.interval.known is True
    assert proposition.interval.lo == 60.0
    assert proposition.interval.hi == 60.0
    assert proposition.evidence_ref["locator"] == "page 7, column 0"


def test_empty_numeric_collection_does_not_drop_claim():
    claim = BridgeClaim(
        claim_id="DOC-3-C1",
        doc_id="DOC-3",
        quote="The report records a historical observation.",
        page=1,
        column=0,
        kind="observation",
        typing_basis="observation_cue",
        numeric=[],
    )

    propositions = typed_propositions(claim)

    assert len(propositions) == 1
    assert propositions[0].predicate == "observation"
    assert propositions[0].interval.known is False
