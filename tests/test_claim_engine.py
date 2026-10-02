from claim_engine import build_claim_graph


def hit(entity, role, value, dimension, start, end):
    return {"entity": entity, "role": role, "value": value, "dimension": dimension, "start": start, "end": end, "entity_confidence": 1.0}


def test_total_vs_per_project_is_not_conflict():
    text = "The Green Fund has £80 million for the programme and awards up to £1.58 million per project."
    result = build_claim_graph(text, [
        hit("Green Fund", "funding_cap", 80_000_000, "currency", 23, 34),
        hit("Green Fund", "funding_cap", 1_580_000, "currency", 60, 74),
    ], "doc1")
    assert len(result.claims) == 2
    assert not result.candidates


def test_same_scope_numeric_conflict_is_candidate():
    text = "The programme will fund £80 million. Elsewhere the programme states funding is £50 million."
    result = build_claim_graph(text, [
        hit("programme", "funding_cap", 80_000_000, "currency", 26, 38),
        hit("programme", "funding_cap", 50_000_000, "currency", 86, 98),
    ], "doc1")
    assert result.candidates


def test_time_series_is_not_conflict():
    text = "Between 2011 and 2021, the programme reported £4.1 billion and £3.3 billion."
    result = build_claim_graph(text, [
        hit("programme", "funding_cap", 4_100_000_000, "currency", 56, 69),
        hit("programme", "funding_cap", 3_300_000_000, "currency", 74, 87),
    ], "doc1")
    assert not result.candidates
