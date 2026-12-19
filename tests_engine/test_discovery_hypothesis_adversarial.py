"""Progress 32-33: hypothesis generation + adversarial verification.

Synthetic, abstract fixtures only (Alpha/Beta, widgets).  Nothing here is
drawn from, or tuned on, any historical/validation document set, and no
model call is made: the modules under test are pure stdlib.
"""
import ast
import json
from dataclasses import replace
from pathlib import Path

import pytest

from horizonseed_engine.adversarial_verification import (
    self_challenge, verify_hypothesis)
from horizonseed_engine.hypothesis_generation import (
    EvidenceItem, generate_hypotheses)

ROOT = Path(__file__).resolve().parents[1]


def ev(eid, kind, quote, source="doc-a", **kw):
    kw.setdefault("topics", ("widget supply",))
    kw.setdefault("verified", True)
    return EvidenceItem(eid, quote, source, kind=kind, **kw)


def aim(**kw):
    fields = dict(actor="Alpha", scopes=("north",), period=(2030, 2032))
    fields.update(kw)
    return ev("E1", "target", "Alpha will deliver 100 widgets each year.",
              **fields)


def constraint(**kw):
    fields = dict(source="doc-b", actor="Alpha", scopes=("north",),
                  period=(2030, 2032))
    fields.update(kw)
    return ev("E2", "constraint",
              "Widget supply is capped at 40 units each year.", **fields)


# --- generation: competing readings, abstention, determinism -------------

def test_tension_always_paired_with_compatibility_competitor():
    hyps = generate_hypotheses([aim(), constraint()])
    assert {h.kind for h in hyps} == {
        "structural_tension", "compatible_via_qualification"}
    tension, compat = sorted(hyps, key=lambda h: h.kind, reverse=True)
    assert tension.competing_ids == (compat.hypothesis_id,)
    assert compat.competing_ids == (tension.hypothesis_id,)
    assert all(h.status == "candidate" for h in hyps)
    assert all(h.ceiling == "candidate_only_not_a_finding" for h in hyps)
    assert "not a demonstrated contradiction" in tension.statement


def test_input_order_does_not_change_output_or_ids():
    pool = [aim(), constraint(),
            ev("E3", "explanation", "An exception covers northern widgets.",
               source="doc-c", qualifiers=("exception",))]
    forward = generate_hypotheses(pool)
    backward = generate_hypotheses(list(reversed(pool)))
    assert [h.to_dict() for h in forward] == [h.to_dict() for h in backward]


def test_qualifying_evidence_cited_as_opposing_not_omitted():
    pool = [aim(), constraint(),
            ev("E3", "explanation", "Sequencing phases widget supply.",
               source="doc-c", qualifiers=("sequencing",))]
    tension = next(h for h in generate_hypotheses(pool)
                   if h.kind == "structural_tension")
    assert tension.opposing_ids == ("E3",)


def test_abstains_when_no_linked_complementary_pair():
    hyps = generate_hypotheses([
        aim(), ev("E9", "observation", "Rain fell on Tuesday.",
                  topics=("weather",))])
    assert len(hyps) == 1
    only = hyps[0]
    assert only.kind == "insufficient_evidence" and only.status == "abstain"
    assert only.supporting_ids == () and only.examined_ids == ("E1", "E9")
    assert only.uncertainty[0].evidence_ids == ("E1", "E9")
    assert only.falsifiers[0].evidence_needed


def test_empty_pool_abstains_explicitly():
    only = generate_hypotheses([])[0]
    assert only.status == "abstain" and only.examined_ids == ()
    assert only.uncertainty[0].code == "empty_evidence_pool"


def test_unlinked_pair_generates_nothing():
    other = ev("E2", "constraint", "Gadget output is capped.",
               topics=("gadget output",))
    assert generate_hypotheses([aim(), other])[0].status == "abstain"


def test_actor_mismatch_blocks_tension_but_keeps_compatibility():
    hyps = generate_hypotheses([aim(), constraint(actor="Beta")])
    assert [h.kind for h in hyps] == ["compatible_via_qualification"]
    assert "actor_mismatch" in hyps[0].statement


@pytest.mark.parametrize("override,blocker", [
    ({"scopes": ("south",)}, "disjoint_scopes"),
    ({"period": (2040, 2041)}, "disjoint_periods"),
    ({"qualifiers": ("resolved",)}, "resolved_constraint"),
])
def test_structured_blockers_prevent_tension(override, blocker):
    hyps = generate_hypotheses([aim(), constraint(**override)])
    assert all(h.kind != "structural_tension" for h in hyps)
    assert blocker in hyps[0].statement


def test_opposite_polarity_aims_generate_competing_pair():
    pool = [ev("E1", "commitment", "Alpha will expand widget supply.",
               polarity=1),
            ev("E2", "commitment", "Alpha will not expand widget supply.",
               source="doc-b", polarity=-1)]
    assert {h.kind for h in generate_hypotheses(pool)} == {
        "structural_tension", "compatible_via_qualification"}


# --- evidence-linked uncertainty ------------------------------------------

def test_uncertainty_is_evidence_linked_and_qualitative():
    pool = [aim(actor=None, scopes=(), period=None, verified=None),
            constraint(source="doc-a")]  # same source as aim
    tension = next(h for h in generate_hypotheses(pool)
                   if h.kind == "structural_tension")
    codes = {u.code: u for u in tension.uncertainty}
    assert {"single_source", "span_unverified", "unknown_actor",
            "unknown_scope", "unknown_period"} <= set(codes)
    for factor in tension.uncertainty:
        assert factor.level in ("low", "medium", "high")
        assert factor.evidence_ids, factor.code
        assert set(factor.evidence_ids) <= {"E1", "E2"}
        assert factor.resolvable_by
    blob = json.dumps(tension.to_dict())
    assert "probab" not in blob and "confidence" not in blob


def test_unquantified_tension_flagged_quantified_not():
    plain = [ev("E1", "target", "Alpha will deliver many widgets."),
             ev("E2", "constraint", "Widget supply is limited.",
                source="doc-b")]
    tension = next(h for h in generate_hypotheses(plain)
                   if h.kind == "structural_tension")
    assert "unquantified" in {u.code for u in tension.uncertainty}
    numbered = next(h for h in generate_hypotheses([aim(), constraint()])
                    if h.kind == "structural_tension")
    assert "unquantified" not in {u.code for u in numbered.uncertainty}


def test_every_candidate_cites_real_evidence_and_falsifiers():
    pool = [aim(), constraint()]
    ids = {i.evidence_id for i in pool}
    for hyp in generate_hypotheses(pool):
        assert set(hyp.supporting_ids) <= ids
        assert set(hyp.opposing_ids) <= ids
        assert hyp.falsifiers
        for falsifier in hyp.falsifiers:
            assert falsifier.would_support and falsifier.would_refute
            assert falsifier.evidence_needed


@pytest.mark.parametrize("kwargs", [
    {"kind": "nonsense"}, {"polarity": 2}, {"period": (2032, 2030)},
    {"span": (5, 5)}, {"qualifiers": ("maybe",)}, {"verified": "yes"},
])
def test_evidence_item_validation(kwargs):
    base = dict(evidence_id="E1", quote="q", source_id="s")
    with pytest.raises(ValueError):
        EvidenceItem(**{**base, **kwargs})


def test_duplicate_evidence_ids_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        generate_hypotheses([aim(), aim()])


# --- adversarial verification: challenge own conclusions -------------------

def test_self_challenge_never_confirms_own_generation():
    results = self_challenge([aim(), constraint()])
    assert len(results) == 2
    for hyp, result in results:
        assert result.hypothesis_id == hyp.hypothesis_id
        # No independent evidence exists yet: circularity must cap it.
        assert result.verdict == "undecidable_without_independent_evidence"
        assert "circular_or_absent_independent_verification" in {
            c.code for c in result.challenges}
        assert result.ceiling_preserved == hyp.ceiling
        assert result.next_evidence_needed


def test_independent_evidence_can_let_hypothesis_survive_not_prove():
    pool = [aim(), constraint(),
            ev("E7", "observation", "Audited widget capacity is 40 units.",
               source="audit-doc")]
    tension = next(h for h in generate_hypotheses(pool[:2])
                   if h.kind == "structural_tension")
    result = verify_hypothesis(tension, pool,
                               verification_evidence_ids=("E7",))
    assert result.verdict == "survives_challenges"
    assert "not proof" in result.note
    assert "proven" not in result.verdict


def test_stale_tension_refuted_by_resolved_constraint_in_pool():
    tension = next(h for h in generate_hypotheses([aim(), constraint()])
                   if h.kind == "structural_tension")
    later_pool = [aim(), constraint(),
                  ev("E8", "observation", "The widget cap has been lifted.",
                     source="doc-c", qualifiers=("resolved",))]
    result = verify_hypothesis(tension, later_pool,
                               verification_evidence_ids=("E8",))
    assert result.verdict == "refuted_as_stated"
    assert any(c.code == "uncited_opposing_evidence"
               and c.severity == "fatal" for c in result.challenges)


def test_cherry_picked_qualification_weakens_tension():
    tension = next(h for h in generate_hypotheses([aim(), constraint()])
                   if h.kind == "structural_tension")
    pool = [aim(), constraint(),
            ev("E3", "explanation", "An exception covers northern widgets.",
               source="doc-c", qualifiers=("exception",)),
            ev("E7", "observation", "Audit note.", source="audit-doc",
               topics=("audit",))]
    result = verify_hypothesis(tension, pool,
                               verification_evidence_ids=("E7",))
    assert result.verdict == "weakened"
    assert "uncited_opposing_evidence" in {c.code for c in result.challenges}


def test_failed_span_verification_is_fatal():
    pool = [aim(), constraint(verified=False)]
    tension = next(h for h in generate_hypotheses(pool)
                   if h.kind == "structural_tension")
    assert "span_verification_failed" in {
        u.code for u in tension.uncertainty}
    result = verify_hypothesis(tension, pool)
    assert result.verdict == "refuted_as_stated"


def test_single_source_and_duplicate_support_weaken():
    pool = [aim(), constraint(source="doc-a", span=(0, 40))]
    pool[0] = replace(pool[0], span=(10, 60))
    tension = next(h for h in generate_hypotheses(pool)
                   if h.kind == "structural_tension")
    result = verify_hypothesis(
        tension, pool + [ev("E7", "observation", "Audit.", source="x",
                            topics=("audit",))],
        verification_evidence_ids=("E7",))
    codes = {c.code for c in result.challenges}
    assert {"non_independent_support", "duplicated_evidence"} <= codes
    assert result.verdict == "weakened"


def test_overclaiming_statement_refuted():
    tension = next(h for h in generate_hypotheses([aim(), constraint()])
                   if h.kind == "structural_tension")
    inflated = replace(tension,
                       statement="This proves a demonstrated contradiction.")
    result = verify_hypothesis(inflated, [aim(), constraint()])
    assert result.verdict == "refuted_as_stated"
    assert "statement_overclaim" in {c.code for c in result.challenges}


def test_missing_refs_and_missing_verification_are_fatal():
    tension = next(h for h in generate_hypotheses([aim(), constraint()])
                   if h.kind == "structural_tension")
    assert verify_hypothesis(tension, [aim()]).verdict == "refuted_as_stated"
    result = verify_hypothesis(tension, [aim(), constraint()],
                               verification_evidence_ids=("ghost",))
    assert result.verdict == "refuted_as_stated"
    assert "missing_verification_evidence" in {
        c.code for c in result.challenges}


def test_actor_mismatch_in_handbuilt_tension_is_fatal():
    tension = next(h for h in generate_hypotheses([aim(), constraint()])
                   if h.kind == "structural_tension")
    result = verify_hypothesis(tension, [aim(), constraint(actor="Beta")])
    assert result.verdict == "refuted_as_stated"
    assert "tension_blocked" in {c.code for c in result.challenges}


def test_no_competing_hypothesis_is_flagged():
    tension = next(h for h in generate_hypotheses([aim(), constraint()])
                   if h.kind == "structural_tension")
    lone = replace(tension, competing_ids=())
    pool = [aim(), constraint(),
            ev("E7", "observation", "Audited widget supply capacity is 40.",
               source="x")]
    result = verify_hypothesis(lone, pool, verification_evidence_ids=("E7",))
    assert result.verdict == "survives_challenges_with_open_uncertainty"
    assert "no_competing_hypothesis" in {c.code for c in result.challenges}


def test_abstention_upheld_then_challenged_when_pool_grows():
    abstention = generate_hypotheses([aim()])[0]
    assert verify_hypothesis(abstention, [aim()]).verdict == \
        "abstention_upheld"
    stale = verify_hypothesis(abstention, [aim(), constraint()])
    assert stale.verdict == "weakened"
    assert "abstention_no_longer_warranted" in {
        c.code for c in stale.challenges}


def test_challenges_sorted_fatal_first_and_evidence_linked():
    pool = [aim(verified=None), constraint(verified=False)]
    tension = next(h for h in generate_hypotheses(pool)
                   if h.kind == "structural_tension")
    result = verify_hypothesis(tension, pool)
    severities = [c.severity for c in result.challenges]
    assert severities == sorted(
        severities, key={"fatal": 0, "major": 1, "minor": 2}.get)
    for challenge in result.challenges:
        assert challenge.evidence_ids
        assert challenge.resolvable_by
    json.dumps(result.to_dict())  # serialisable, no exotic types


# --- isolation guarantees ---------------------------------------------------

@pytest.mark.parametrize("module", ["hypothesis_generation",
                                    "adversarial_verification"])
def test_modules_isolated_no_model_network_or_pipeline_imports(module):
    tree = ast.parse((ROOT / "horizonseed_engine" / f"{module}.py")
                     .read_text())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    forbidden = {"socket", "urllib", "requests", "http", "openai",
                 "anthropic", "subprocess", "os", "pathlib"}
    assert not (imported & forbidden), imported
    assert not any(name.split(".")[-1] in {
        "pipeline", "model_client", "model_extraction", "pairing",
        "verification", "claims", "records", "server", "cli"}
        for name in imported), imported
