"""
test_contradiction_logic.py

Tests entity resolution and structural candidate mining against the REAL
production module (contradiction_logic.py) — no more hand-synced copies.

RUN:
    python test_contradiction_logic.py
or:
    pytest test_contradiction_logic.py -v
"""

from typing import Optional, Set, Tuple

from contradiction_logic import (
    _resolve_entity,
    extract_dated_roles,
    find_structural_candidates,
)

# ---------- OLD resolver kept ONLY here, as a regression fixture ----------
# This is deliberately NOT in contradiction_logic.py — it's the buggy
# prefix-only, longest-name version we replaced. Keeping it here lets us
# prove the new resolver actually fixes the failure modes it was meant to.

def _resolve_entity_old(text_lower: str, match_start: int, entities: Set[str]) -> Optional[str]:
    prefix = text_lower[:match_start]
    for e in sorted(entities, key=len, reverse=True):
        if e in prefix[-200:]:
            return e
    return None


def _extract_dated_roles_old_resolver(doc_text: str, entities: Set[str]):
    """Same as extract_dated_roles but forces the OLD resolver, for A/B tests."""
    def old_resolver(text_lower, val_start, val_end, ents):
        e = _resolve_entity_old(text_lower, val_start, ents)
        return (e, 1.0) if e else (None, 0.0)
    return extract_dated_roles(doc_text, entities, resolver=old_resolver, min_confidence=0.0)


def _find_structural_candidates_old_resolver(doc_text: str, entities: Set[str]):
    def old_resolver(text_lower, val_start, val_end, ents):
        e = _resolve_entity_old(text_lower, val_start, ents)
        return (e, 1.0) if e else (None, 0.0)
    return find_structural_candidates(doc_text, entities, resolver=old_resolver, min_confidence=0.0)


# ======================================================================
# SYNTHETIC FIXTURES
# ======================================================================

DOC_AFTER = (
    "The Hydrogen Strategy sets a target of 10GW by 2030 for electrolytic capacity. "
    "Later chapters discuss delivery risk."
)

DOC_BEFORE = (
    "A capacity target of 10GW by 2030 is set out for the Hydrogen Strategy in this section. "
    "Delivery risk is discussed separately."
)

DOC_PROXIMITY = (
    "The Offshore Wind Acceleration Programme sits alongside other measures. "
    "The Hydrogen Strategy targets 10GW by 2030 for electrolytic capacity."
)

DOC_FAR_DISTRACTOR = (
    "The Hydrogen Strategy was launched in 2019 to support the transition to clean fuels. "
    + ("Filler text discussing implementation background and stakeholder engagement. " * 6)
    + "A target of 10GW by 2030 is set for electrolytic capacity."
)

DOC_CROSS_CHAPTER = (
    "EXECUTIVE SUMMARY\n"
    "The Hydrogen Strategy targets 10GW by 2030 for electrolytic hydrogen production, "
    "underpinning the broader decarbonisation pathway.\n\n"
    + ("Unrelated background paragraph about stakeholder consultation and timelines. " * 40)
    + "\n\nANNEX C: DELIVERY ASSUMPTIONS\n"
    "Delivery modelling for the Hydrogen Strategy is based on a capacity target of 5GW by 2030, "
    "reflecting supply chain constraints identified by industry respondents."
)

DOC_DIFFERENT_YEARS = (
    "The Hydrogen Strategy targets 5GW by 2030 for electrolytic capacity. "
    + ("Filler text about interim milestones. " * 10)
    + "The Hydrogen Strategy targets 10GW by 2035 for electrolytic capacity."
)

DOC_ADVERSARIAL_MISATTRIBUTION = (
    "The Offshore Wind Acceleration Programme sits alongside other measures. "
    "The Hydrogen Strategy targets 10GW by 2030 for electrolytic capacity. "
    + ("Filler paragraph about consultation timelines and industry feedback. " * 30)
    + "The Offshore Wind Acceleration Programme targets 40GW by 2030 for installed capacity."
)

ENTITIES = {"hydrogen strategy", "offshore wind acceleration programme", "net zero strategy"}


def _find_number_span(doc: str, needle: str) -> Tuple[int, int]:
    idx = doc.lower().find(needle.lower())
    assert idx != -1, f"test fixture broken: {needle!r} not found in doc"
    return idx, idx + len(needle)


# ======================================================================
# TESTS
# ======================================================================

def test_after_entity_both_resolvers_pass():
    start, end = _find_number_span(DOC_AFTER, "10gw")
    text_lower = DOC_AFTER.lower()
    new_entity, new_conf = _resolve_entity(text_lower, start, end, ENTITIES)
    old_entity = _resolve_entity_old(text_lower, start, ENTITIES)
    assert new_entity == "hydrogen strategy", f"new resolver got {new_entity!r}"
    assert old_entity == "hydrogen strategy", f"old resolver got {old_entity!r}"
    assert new_conf > 0.5


def test_before_entity_old_fails_new_passes():
    start, end = _find_number_span(DOC_BEFORE, "10gw")
    text_lower = DOC_BEFORE.lower()
    new_entity, new_conf = _resolve_entity(text_lower, start, end, ENTITIES)
    old_entity = _resolve_entity_old(text_lower, start, ENTITIES)
    assert old_entity is None, f"expected OLD resolver to fail, got {old_entity!r}"
    assert new_entity == "hydrogen strategy", f"new resolver should find it looking forward, got {new_entity!r}"
    assert new_conf > 0.3


def test_proximity_tiebreak_prefers_nearest_not_longest():
    start, end = _find_number_span(DOC_PROXIMITY, "10gw")
    text_lower = DOC_PROXIMITY.lower()
    new_entity, new_conf = _resolve_entity(text_lower, start, end, ENTITIES)
    old_entity = _resolve_entity_old(text_lower, start, ENTITIES)
    assert old_entity == "offshore wind acceleration programme", (
        f"expected OLD resolver's longest-name bug to misattribute, got {old_entity!r}"
    )
    assert new_entity == "hydrogen strategy", (
        f"expected NEW resolver to correctly pick the nearer entity, got {new_entity!r}"
    )


def test_far_distractor_rejected_by_confidence_gate():
    start, end = _find_number_span(DOC_FAR_DISTRACTOR, "10gw")
    text_lower = DOC_FAR_DISTRACTOR.lower()
    new_entity, new_conf = _resolve_entity(text_lower, start, end, ENTITIES)
    if new_entity is not None:
        assert new_conf < 0.15, (
            f"entity {new_entity!r} found but confidence {new_conf:.3f} should be below the 0.15 gate"
        )


def test_cross_chapter_conflict_detected():
    candidates = find_structural_candidates(DOC_CROSS_CHAPTER, ENTITIES)
    assert len(candidates) >= 1, "expected the 10GW vs 5GW cross-chapter conflict to be found"
    c = candidates[0]
    assert c["entity"] == "hydrogen strategy"
    assert c["dimension"] == "power"
    values = {c["claim_a"]["value"], c["claim_b"]["value"]}
    # Values are normalized to MW downstream (10 GW → 10000 MW, 5 GW → 5000 MW).
    assert values == {10000.0, 5000.0}, f"expected {{10000.0, 5000.0}}, got {values}"


def test_different_years_not_flagged_as_conflict():
    candidates = find_structural_candidates(DOC_DIFFERENT_YEARS, ENTITIES)
    assert len(candidates) == 0, (
        f"5GW-by-2030 vs 10GW-by-2035 are staged targets, not a conflict — got {candidates}"
    )


def test_old_resolver_produces_false_candidate_new_resolver_does_not():
    old_candidates = _find_structural_candidates_old_resolver(DOC_ADVERSARIAL_MISATTRIBUTION, ENTITIES)
    new_candidates = find_structural_candidates(DOC_ADVERSARIAL_MISATTRIBUTION, ENTITIES)

    old_flagged = [(c["entity"], c["claim_a"]["value"], c["claim_b"]["value"]) for c in old_candidates]
    new_flagged = [(c["entity"], c["claim_a"]["value"], c["claim_b"]["value"]) for c in new_candidates]
    print(f"    old resolver candidates: {old_flagged}")
    print(f"    new resolver candidates: {new_flagged}")

    assert any(c["entity"] == "offshore wind acceleration programme" for c in old_candidates), (
        "expected old resolver to fabricate a false conflict on the wind programme via misattribution"
    )
    assert not any(c["entity"] == "offshore wind acceleration programme" for c in new_candidates), (
        "new resolver should NOT misattribute the Hydrogen Strategy's 10GW to the wind programme"
    )


def test_max_candidates_cap_respected():
    # Build a doc with many distinct conflicting entities to check the cap holds.
    parts = []
    entities = set()
    for i in range(20):
        name = f"programme {i}"
        entities.add(name)
        parts.append(f"{name} targets {10 + i}gw by 2030. ")
        parts.append(f"{name} targets {50 + i}gw by 2030. ")
    doc = " ".join(parts)
    candidates = find_structural_candidates(doc, entities, max_candidates=5)
    assert len(candidates) <= 5, f"expected cap of 5, got {len(candidates)}"


TESTS = [
    test_after_entity_both_resolvers_pass,
    test_before_entity_old_fails_new_passes,
    test_proximity_tiebreak_prefers_nearest_not_longest,
    test_far_distractor_rejected_by_confidence_gate,
    test_cross_chapter_conflict_detected,
    test_different_years_not_flagged_as_conflict,
    test_old_resolver_produces_false_candidate_new_resolver_does_not,
    test_max_candidates_cap_respected,
]


if __name__ == "__main__":
    passed, failed = 0, 0
    for t in TESTS:
        name = t.__name__
        try:
            t()
            print(f"PASS  {name}")
            passed += 1
        except AssertionError as e:
            print(f"FAIL  {name}\n      {e}")
            failed += 1
        except Exception as e:
            print(f"ERROR {name}\n      {type(e).__name__}: {e}")
            failed += 1
    print(f"\n{passed} passed, {failed} failed")
