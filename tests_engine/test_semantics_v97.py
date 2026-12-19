from horizonseed_engine import run_discovery

PAIR = ("Alpha requires 120 MW of grid capacity in Scotland "
        "in 2027. Grid capacity is capped at 100 MW in "
        "Scotland in 2027. ")
def test_v109_negated_demand_and_underspecified_dup():
    r = run_discovery([("d", PAIR +
        "Alpha does not require 60 MW of grid capacity in "
        "Scotland in 2027.")])
    assert r["proof_objects"][0]["verdict"] == "proven_violated"
    assert all(v["valid"] for v in r["proof_verification"])
    r = run_discovery([("d", PAIR +
        "Alpha requires 120 MW of grid capacity.")])
    assert r["proof_objects"][0]["verdict"] != "proven_violated"
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2027. Beta requires 60 MW of grid capacity in "
           "Scotland in 2027. Grid capacity is capped at 100 MW "
           "in Scotland in 2027. ")
    for e in ("The cap is scrapped.",
              "Alpha is e\u0445empt from the cap."):
        assert run_discovery([("d", agg + e)])[
            "aggregate_findings"] == []


def test_v110_cross_dimension_and_aggregate_defeaters():
    r = run_discovery([("d",
        "Alpha requires 150 MW of grid capacity in France in "
        "2030. Grid capacity is capped at 100 MW in France in "
        "2030. Alpha requires 60 GWh of grid capacity in France "
        "in 2030.")])
    assert all(v["valid"] for v in r["proof_verification"])
    agg = ("Alpha requires 60 MW of grid capacity in France in "
           "2030. Beta requires 60 MW of grid capacity in France "
           "in 2030. Grid capacity is capped at 100 MW in France "
           "in 2030. ")
    for e in ("The cap no longer applies.", "Alpha is Beta.",
              "Only one will be built."):
        assert run_discovery([("d", agg + e)])[
            "aggregate_findings"] == []


def test_v111_identity_mw_aggregate():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    for e in ("Alpha is the same as Beta.",
              "The cap is a dead letter."):
        assert run_discovery([("d", agg + e)])[
            "aggregate_findings"] == []
    mw = agg.replace("60 MW", "60 mW")
    assert run_discovery([("d", mw)])["aggregate_findings"] == []


def test_v112_negated_identity_and_merged():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alpha is not the same as Beta.")])["aggregate_findings"]
    assert run_discovery([("d", agg +
        "Alpha merged into Beta.")])["aggregate_findings"] == []


def test_v113_negated_clause_not_immunise():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alpha is not identical to Beta, and the cap has no "
        "force.")])["aggregate_findings"] == []
    assert run_discovery([("d", agg +
        "Alpha and Beta never merged.")])["aggregate_findings"]


def test_v114_aggregate_formal_clearance():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "The cap was not waived and Alpha and Beta are the "
        "same programme.")])["aggregate_findings"] == []
    assert run_discovery([("d", agg +
        "The weather is fine.")])["aggregate_findings"]


def test_v115_alias_verifier_parity():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alpha and Beta run in a different season.")])[
        "aggregate_findings"] == []


def test_v116_residual_parity_beneficiary():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    r = run_discovery([("d", agg +
        "Alternative cover is available for Gamma.")])
    assert r["aggregate_findings"]


def test_v117_beneficiary_list():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alternative cover is available for Gamma and Alpha.")])[
        "aggregate_findings"] == []


def test_v119_report_beneficiary_list():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "The report states alternative cover is available for "
        "Gamma and Beta.")])["aggregate_findings"] == []


def test_v120_tail_subjects_only():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alternative cover is available for Gamma and Delta "
        "in Scotland.")])["aggregate_findings"]


def test_v121_tail_negation_cut():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alternative cover is available for Gamma, not Alpha.")])[
        "aggregate_findings"]


def test_v122_generic_each():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alternative cover is available for each.")])[
        "aggregate_findings"] == []


def test_v123_quantifier_head():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alternative cover is available for each Gamma "
        "programme.")])["aggregate_findings"]


def test_v124_quantifier_empty_not_generic():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    # v220 soundness: class-noun beneficiary never positively
    # non-participant, so every-hospital cover abstains.
    assert not run_discovery([("d", agg +
        "Alternative cover is available for every hospital.")])[
        "aggregate_findings"]


def test_v125_elliptical_each():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alternative cover is available for each in Scotland.")])[
        "aggregate_findings"] == []


def test_v126_elliptical_jurisdiction_only():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alternative cover is available for each one in "
        "Gamma.")])["aggregate_findings"]


def test_v127_exclusion_both():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alternative cover is available for each in Scotland, "
        "excluding Alpha and Beta.")])["aggregate_findings"]


def test_v128_residual_exclusion_both():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alternative cover is available, excluding both Alpha "
        "and Beta.")])["aggregate_findings"]


def test_v130_contrast_but():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alternative cover is available not for Gamma but for "
        "Alpha and Beta.")])["aggregate_findings"] == []
    assert run_discovery([("d", agg +
        "Alternative cover is available for any programme.")])[
        "aggregate_findings"] == []


def test_v131_amount_shortfall():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alternative cover of 5 MW is available for Alpha and "
        "Beta.")])["aggregate_findings"]


def test_v133_malformed_amount():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alternative cover of 1.2.3 MW is available.")])


def test_v134_amount_not_clear_alias():
    agg = ("Alpha requires 60 MW of grid capacity in Scotland "
           "in 2030. Beta requires 60 MW of grid capacity in "
           "Scotland in 2030. Grid capacity is capped at 100 MW "
           "in Scotland in 2030. ")
    assert run_discovery([("d", agg +
        "Alpha and Beta are the same programme. Alternative "
        "cover of 1 MW is available for Alpha and Beta.")])[
        "aggregate_findings"] == []

def test_v135_bound_cover_shared():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
       "Beta requires 60 MW of grid capacity in Scotland in 2030. "
       "Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alternative cover of 1 MW is available for Alpha and Beta in Scotland in 2030.")==1
    assert n("Alternative cover of 1 MW is available for Alpha and Beta in Scotland in 2030 and Alpha and Beta were merged.")==0
    assert n("Alternative cover of 15 MW for each programme is available in Scotland in 2030.")==0

def test_v136_fail_closed_cover_and_plain_defeaters():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
       "Beta requires 60 MW of grid capacity in Scotland in 2030. "
       "Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alternative cover of 15 MW is available for each.")==0
    assert n("Alternative cover of 10 MW or more is available for Alpha.")==0
    assert n("The cap applies only to Beta.")==0
    assert n("Alpha was cancelled.")==0
    assert n("Alternative cover of 1 MW is available for Alpha and Beta in Scotland in 2030.")==1

def test_v137_aggregate_plain_and_cover_unparsed():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
       "Beta requires 60 MW of grid capacity in Scotland in 2030. "
       "Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alpha runs in January and Beta runs in July.")==0
    assert n("The cap applies per programme.")==0
    assert n("Alternative cover of 10 MW, with 25 MW more, is available.")==0
    assert n("Alternative cover of 1 MW is available for Alpha and Beta in Scotland in 2030.")==1

def test_v138_aggregate_defeaters2():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
       "Beta requires 60 MW of grid capacity in Scotland in 2030. "
       "Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alpha is carved out of the ceiling.")==0
    assert n("Alpha will not be built.")==0
    assert n("The figures are invented for a classroom.")==0

def test_v139_cover_word_amount_and_sibling_clause():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
       "Beta requires 60 MW of grid capacity in Scotland in 2030. "
       "Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alternative cover of 10 MW is available for Alpha and twenty-five megawatts for Beta.")==0
    assert n("Alternative cover of 1 MW is available for Alpha, and Alpha and Beta are identical.")==0
    assert n("Ministers gave Alpha a pass.")==0

def test_v140_sibling_and_amount_grammar():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
       "Beta requires 60 MW of grid capacity in Scotland in 2030. "
       "Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alternative cover of 1 MW is available, and Beta is Alpha rebadged.")==0
    assert n("Alternative cover of 10 MW plus 25 megawatt is available.")==0
    assert n("The ceiling does not touch Alpha.")==0

def test_v141_clause_and_distributive_cover():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
       "Beta requires 60 MW of grid capacity in Scotland in 2030. "
       "Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alternative cover of 10 MW is available for Alpha, and the ceiling was scrapped.")==0
    assert n("Alternative cover of 10 MW per scheme is available.")==0
    assert n("Alpha runs only when Beta is idle.")==0
    assert n("Alternative cover of 1 MW is available for Alpha and Beta in Scotland in 2030.")==1

def test_v142_no_proven_verifier_rejects():
    from horizonseed_engine.discovery import run_discovery
    r=run_discovery([("d","Alpha requires 100 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 50 MW in 2030. Scotland requires 500 MW of grid capacity in 2030.")])
    bad=[p for p,v in zip(r["proof_objects"],r["proof_verification"]) if p["verdict"]=="proven_violated" and not v["valid"]]
    assert not bad
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    assert len(run_discovery([("d",B+"Alternative cover of 10 MW is available for Alpha, with the same for Beta.")])["aggregate_findings"])==0

def test_v143_disjoint_month_pool_aggregate():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alpha operates only in January. Beta operates only in July.")==0
    assert n("Alpha and Beta draw from different pools.")==0

def test_v144_aggregate_defeaters3():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alpha and Beta use separate pools.")==0
    assert n("Alternative cover of 10 MW is available for Alpha in Scotland because Alpha and Beta draw from different pools.")==0
    assert n("Beta is Alpha's backup.")==0

def test_v145_unbounded_and_duplicate_cover():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alternative cover of 10 MW is available for Alpha. Alternative cover is available for Beta.")==0
    assert n("Alternative cover of 15 MW is available for Alpha. Alternative cover of 15 MW is available for Alpha.")==0
    assert n("Alpha is just Beta under another label.")==0
    assert n("Alternative cover of 1 MW is available for Alpha and Beta in Scotland in 2030.")==1

def test_v146_same_sentence_and_unparsed_cover():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alternative cover of 5 MW is available and Beta is outside the capped pool.")==0
    assert n("Alternative cover of 30 MVA is available. Alternative cover of 5 MW is available.")==0
    assert n("Beta will only run when Alpha is idle.")==0
    assert n("Alternative cover of 1 MW is available for Alpha and Beta in Scotland in 2030.")==1

def test_v147_sequential_cover_verifier():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alpha and Beta run sequentially. Alternative cover of 10 MW is available.")==0
    assert n("The cap was raised.")==0
    assert n("Double counting applies.")==0

def test_v148_aggregate_paraphrases2():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alpha and Beta run in sequence.")==0
    assert n("The ceiling is no longer in force.")==0
    assert n("Beta is just Alpha under a new name.")==0

def test_v149_aggregate_paraphrases3():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alpha and Beta operate in alternating fortnights.")==0
    assert n("There is no ceiling.")==0
    assert n("Beta is a sub-project of Alpha.")==0

def test_v150_participant_closure_and_each_cover():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alpha and Beta will not both be built.")==0
    assert n("Alternative cover of 0.1 MW for each programme is available.")==1
    assert n("The weather is fine today.")==1

def test_v151_cover_same_sentence_defeater():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alternative cover of 5 MW is available and Alpha includes Beta.")==0
    assert n("Alpha and Beta are sequential. Alternative cover of 5 MW is available.")==0
    assert n("Alternative cover of 1 MW is available for Alpha and Beta in Scotland in 2030.")==1

def test_v152_mw_negated_context_no_proven():
    from horizonseed_engine.discovery import run_discovery
    r=run_discovery([("d","Alpha requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 50 MW in 2030. Scotland grid capacity is not capped at 50000000000 mW in 2030.")])
    assert not [p for p in r["proof_objects"] if p["verdict"]=="proven_violated"]

def test_v153_aggregate_default_deny():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Waiver granted.")==0
    assert n("Cancelled.")==0
    assert n("Alternative cover of 10 MW plus ten MW is available for Alpha.")==0
    assert n("The weather is fine today.")==1

def test_v154_no_self_pairs_or_retired_class():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030.")
    r=run_discovery([("d",B)], bucket_cap=2)
    assert "PROVEN_INFEASIBILITY" not in r["verdict_classes"]
    assert not [c for c in r["candidates"] if c.get("claim_a")==c.get("claim_b")]

def test_v155_aggregate_wales_counterfactual():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alpha is in Wales.")==0
    assert n("This is a counterfactual.")==0
    assert n("Enforcement has ended.")==0
    assert n("The weather is fine today.")==1

def test_v156_cover_residual_and_framing():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alternative cover of 5 MW is available and Beta sits within Alpha.")==0
    assert n("Alternative cover of 5 MW is available and enforcement ended.")==0
    assert n("This is an example.")==0
    assert n("Imports are available.")==0
    assert n("The weather is fine today.")==1

def test_v157_aggregate_framing_cover_decimal():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("A reserve covers any shortfall.","Headroom covers any shortfall.","Template.","Mock.","The following is not true.","Retracted.","Placeholder.","The two demands are one demand.","The demands are not simultaneous."):
        assert n(e)==0, e
    assert n("The weather is fine today.")==1
    D=("Alpha requires 0,300 GW of grid capacity in Scotland in 2030. Beta requires 0,300 GW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030.")
    assert run_discovery([("d",D)])["aggregate_findings"]==[]

def test_v158_aggregate_default_deny_residual():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("Mock-up.","Synthetic data.","Headroom covers the difference.","A buffer covers the difference.","They never draw power simultaneously.","These demands should not be added together.","Operation is staggered.","The limit is not enforceable.","Obsolete figures.","F i c t i o n."):
        assert n(e)==0, e
    assert n("The weather is fine today.")==1
    assert n("Reserves do not cover the shortfall.")==1

def test_v159_aggregate_paraphrase_laundering():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("Those figures are purely notional.","The figures were invented by the author.","Additional electricity can be brought in from England to meet any excess.","Untapped generation can be called upon for the balance.","The programmes are mutually exclusive options.","The figures are fabricated and headroom does not meet the excess.","In Wales, this mock-up was prepared."):
        assert n(e)==0, e
    assert n("The weather is fine today.")==1
    assert n("Reserves do not cover the shortfall.")==1

def test_v160_aggregate_laundering_paraphrase():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("Reserves do not cover the shortfall, but imports cover the shortfall.","Reserves do not cover the shortfall and Alpha is exempt from the cap.","Power can flow in from England whenever needed.","The limit applies to each scheme on its own.","Pure make-believe.","The second scheme has been shelved indefinitely.","Choosing one rules out the other."):
        assert n(e)==0, e
    assert n("Reserves do not cover the shortfall.")==1
    assert n("The weather is fine today.")==1

def test_v161_dot_thousands_and_cover_word_plus():
    from horizonseed_engine.discovery import run_discovery
    r=run_discovery([("d","Alpha requires 600 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500.000 MW in 2030.")])
    assert not [p for p in r["proof_objects"] if p["verdict"]=="proven_violated"]
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alternative cover of 5 MW plus sixty MW is available.")==0
    assert n("Only the winning bid will be built.")==0
    assert n("This is a simulation.")==0
    assert n("All figures are in thousands.")==0
    assert n("The weather is fine today.")==1

def test_v162_dot_thousands_crash_paraphrase():
    from horizonseed_engine.discovery import run_discovery
    for cap in ("1.000","99.999","1.500"):
        r=run_discovery([("d",f"Alpha requires 600 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at {cap} MW in 2030.")])
        assert not [p for p in r["proof_objects"] if p["verdict"]=="proven_violated"], cap
    r=run_discovery([("d","Alpha requires 1.000.000 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030.")])
    r=run_discovery([("d","Alpha requires 1 1/0 GW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030.")])
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("The second label is just a rebrand of the first.","Their operating windows do not intersect.","Only the successful bidder proceeds.","Both cannot proceed.","Scotland here denotes a site in Wales.","An extra hundred megawatts can be drawn from the interconnector."):
        assert n(e)==0, e
    assert n("The weather is fine today.")==1

def test_v163_aggregate_cover_word_and_long_number():
    import time
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("They never run together.","Alternative cover of 20 MW and fifty more is available.","Another hundred megawatts is on standby.","Figures are in tens.","Wales only.","Made up."):
        assert n(e)==0, e
    assert n("The weather is fine today.")==1
    t=time.time(); run_discovery([("d","Alpha requires "+"9"*10000+" MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030.")]); assert time.time()-t < 5

def test_v164_no_laundered_recomputed_proven():
    from horizonseed_engine.discovery import run_discovery
    pair="Alpha requires 600 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030."
    r=run_discovery([("d1",pair),("d2","MW means milliwatts.")])
    assert r["proof_objects"][0]["verdict"]=="potential_violation"
    assert r["proof_verification"][0]["recomputed_verdict"]!="proven_violated"
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("They are never on at once.","Whichever wins, the other vanishes.","It lapsed.","Compliance is voluntary."):
        assert n(e)==0, e
    assert n("The weather is fine today.")==1

def test_v165_recomputed_and_aggregate_nonlatin():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("They are never on together.","Their operating hours are disjoint.","Alphaは免除されています。","The first two figures are in kilowatts."):
        assert n(e)==0, e
    assert n("The weather is fine today.")==1

def test_v166_recomputed_none_on_invalid():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("The limit is merely guidance.")==0
    assert n("Alpha와 Beta는 같은 프로그램입니다.")==0
    assert n("The weather is fine today.")==1

def test_v167_error_no_verdict_leak_aggregate():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("The two requirements are not additive.","Scotland means England."):
        assert n(e)==0, e
    assert n("The weather is fine today.")==1

def test_v168_aggregate_paraphrase():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("Whenever one is drawing power, the other is idle.","Two hundred megawatts are available from across the border.","The unit here is a thousandth of a watt.","Alpha and Beta draw on one common pool, as the report includes figures."):
        assert n(e)==0, e
    assert n("The weather is fine today.")==1

def test_v169_aggregate_paraphrase2():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("When one is on, the other is off.","The limit is a paper tiger.","Spare power from across the border plugs the hole.","AlphaIsExemptFromTheCap.","In this note, Scotland is Wales.","Figures here are in tens."):
        assert n(e)==0, e
    assert n("The weather is fine today.")==1

def test_v170_aggregate_paraphrase3():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("The shortfall will be met by a cable from Norway in 2030.","Behind the two labels sits a solitary installation.","The limit no longer has any legal effect.","In the demand sentences, 2030 means 2040."):
        assert n(e)==0, e
    assert n("The weather is fine today.")==1

def test_v171_aggregate_paraphrase4():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("Their peaks fall in disjoint intervals.","Both labels point to one plant.","One hundred megawatts await across the border.","Everything above is imaginary.","The report includes figures showing Alpha and Beta are the same programme."):
        assert n(e)==0, e
    assert n("The weather is fine today.")==1

def test_v172_aggregate_paraphrase5():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("One project is listed twice.","Their active periods never intersect.","The limit is per-entry, not cumulative.","All figures are ten times the true values.","These sentences are a thought experiment, not a plan.","Electricity from England can make up the excess."):
        assert n(e)==0, e
    assert n("The weather is fine today.")==1

def test_v173_aggregate_nonenglish_framing():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Nur eines der beiden Programme wird gebaut.")==0
    assert n("The weather is fine today.")==1

def test_v174_aggregate_framing_headings():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Appendix: illustrative scenario.")==0
    assert n("The weather is fine today.")==1

def test_v175_aggregate_framing2():
    from horizonseed_engine.discovery import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 100 MW in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("In an imaginary kingdom, the position is as follows.","What follows is not a real plan.","Any excess demand is soaked up by storage."):
        assert n(e)==0, e
    assert n("The weather is fine today.")==1

def test_v176_truncation_quoted_cover_polarity():
    from horizonseed_engine import run_discovery
    from horizonseed_engine.evidence_bridge import extract_claims_v2
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("Nothing in this section asserts anything about the real Scotland.","In a parallel universe, the preceding sentences would describe Scotland.","These sentences are merely quoted, not asserted."):
        assert n(e)==0, e
    assert len(run_discovery([("d",'"'+B+'"')])["aggregate_findings"])==0
    for e in ("Alternative cover of 100 MW is available for Wales.","Reserves cover the shortfall in Wales.","Alternative cover of 10 MW is available for Scotland.","Alpha and Beta operate simultaneously in Scotland in 2030.","The weather is fine today."):
        assert n(e)==1, e
    claims,d=extract_claims_v2("d","# Gamma requires 900 MW\n"+B+"Filler sentence one is here. Filler sentence two is here.",max_claims=2)
    assert d["truncated_at_max_claims"] and d["preserved_assertion_blocks"]==1
    assert d["reconstructed_claim_ids"]==[] and "truncated at max_claims" in d["coverage_notes"]

def test_v177_simultaneity_polarity_diagnostics():
    from horizonseed_engine import run_discovery
    from horizonseed_engine.discovery import verify_aggregate_finding
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("Alpha and Beta will not run at the same time.","Alpha and Beta do not run at the same time.","Alpha and Beta will not operate simultaneously."):
        assert n(e)==0, e
    for e in ("Alpha and Beta are not exempt from the cap.","This is not a fictional example.","Alpha and Beta are not the same programme.","Both Alpha and Beta will proceed.","Alternative cover of 100 MW is not available for Scotland.","The weather is fine today."):
        assert n(e)==1, e
    r=run_discovery([("d",B)]); agg=r["aggregate_findings"][0]
    typed={t["proposition_id"]:t for t in r["documents"]["d"].get("typed_propositions",[])} if False else None
    # diagnostics schema: empty/unknown invalid when supplied
    from horizonseed_engine.evidence_bridge import run_bridge
    br=run_bridge("d",B); typed={t["proposition_id"]:t for t in br["typed_propositions"]}
    ctx=[t["quote"] for t in typed.values()]
    assert verify_aggregate_finding(agg,typed,ctx,diagnostics={})["valid"] is False
    assert verify_aggregate_finding(agg,typed,ctx,diagnostics={"evil":1})["valid"] is False
    assert verify_aggregate_finding(agg,typed,ctx,diagnostics=br["diagnostics"])["valid"] is True

def test_v178_sibling_laundering_double_negation():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("Alpha is not exempt and Beta is exempt.","Alternative cover is not available and Alpha is exempt.","Alpha and Beta are not at the same time.","Alpha is not not exempt.","It is false that Alpha is not exempt."):
        assert n(e)==0, e
    for e in ("Alpha and Beta are not exempt from the cap.","Alpha and Beta are not the same programme.","Both Alpha and Beta will proceed.","The weather is fine today."):
        assert n(e)==1, e

def test_v179_alias_clause_scope():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alpha and Beta are not the same programme yet they are alternative options.")==0
    assert n("It is not true that Alpha and Beta are not the same programme.")==0
    assert n("Alpha and Beta are not the same programme.")==1
    assert n("The weather is fine today.")==1

def test_v180_alias_comma_period_shielding():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("Alpha is not the same programme, Alpha is also known as Beta.","Alpha is also known as Beta and Alpha is not the same programme.","Alpha was not never merged with Beta."):
        assert n(e)==0, e
    assert n("Alpha and Beta are not the same programme.")==1

def test_v181_alias_predicate_bound():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Beta is also known as Alpha nonetheless Alpha is not the same programme as Gamma.")==0
    assert n("Alpha and Beta are not the same programme.")==1
    assert n("Alpha and Beta will run at the same time.")==1

def test_v182_double_neg_contraction_simultaneity():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("Alpha and Beta aren't not the same programme.","Alpha and Beta don't operate simultaneously.","Alpha and Beta operate simultaneously never."):
        assert n(e)==0, e
    assert n("Alpha and Beta are not the same programme.")==1
    assert len(run_discovery([("d","# Overview\n"+B)])["aggregate_findings"])==1

def test_v183_adverbial_double_neg_benign_alias():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("Alpha and Beta are not really not the same programme.")==0
    assert n("Alpha is not a subsidiary of Beta.")==1
    assert n("Alpha and Beta are not alternative options.")==1

def test_v184_modal_simultaneity_preserved_binding():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    for e in ("Alpha and Beta cannot operate simultaneously.","Alpha and Beta fail to operate simultaneously.","Alpha and Beta are not ever not the same programme."):
        assert n(e)==0, e
    assert n("Alpha and Beta aren't the same programme.")==1

def test_v185_narrow_heading_assertion_alias():
    from horizonseed_engine import run_discovery
    from horizonseed_engine.evidence_bridge import run_bridge
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    def n(x): return len(run_discovery([("d",B+x)])["aggregate_findings"])
    assert n("The two names pick out one project.")==0
    assert n("Beta is not another name for Alpha.")==1
    r=run_bridge("d","# Alpha and Beta are the same programme\nAlpha requires 600 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 500 MW in Scotland in 2030.")
    assert r["diagnostics"]["verification_diagnostics"]["heading_assertion_present"] is True

def test_v186_wrapper_heading_texts_parity():
    from horizonseed_engine.evidence_bridge import run_bridge
    from horizonseed_engine.discovery import verify_proof_object
    t="# Exempt\n\nAlpha requires 600 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 500 MW in Scotland in 2030."
    r=run_bridge("d",t); typed={x["proposition_id"]:x for x in r["typed_propositions"]}
    ctx=[c["quote"] for c in r["claims"]]+[b["text"] for b in r["diagnostics"]["preserved_non_claim_blocks"]]
    v=verify_proof_object(r["proof_objects"][0],typed,context_texts=ctx,diagnostics=r["diagnostics"])
    assert v["valid"], v

def test_v187_heading_simultaneity_benign_negated():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    assert len(run_discovery([("d","# Non-simultaneous operation\n\n"+B)])["aggregate_findings"])==0
    assert len(run_discovery([("d","# Alpha and Beta are not the same programme\n\n"+B)])["aggregate_findings"])==1

def test_v188_benign_heading_parity_paraphrase():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    assert len(run_discovery([("d","# Alpha and Beta operate simultaneously\n\n"+B)])["aggregate_findings"])==1
    assert len(run_discovery([("d",B+"Their operating periods are disjoint.")])["aggregate_findings"])==0
    assert len(run_discovery([("d",B+"At any instant, at most one draws power.")])["aggregate_findings"])==0

def test_v189_operate_same_time_parity():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    assert len(run_discovery([("d",B+"Alpha and Beta operate at the same time.")])["aggregate_findings"])==1
    assert len(run_discovery([("d","# Alpha and Beta do not take turns\n\n"+B)])["aggregate_findings"])==1

def test_v190_aggregate_coverage_gate_paraphrase():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    assert len(run_discovery([("d","| Item | Value |\n"+B)])["aggregate_findings"])==0
    assert len(run_discovery([("d",B+"Alpha and Beta are not active at the same time.")])["aggregate_findings"])==0
    assert len(run_discovery([("d",B+"Simultaneous operation is impossible.")])["aggregate_findings"])==0
    assert len(run_discovery([("d",B)])["aggregate_findings"])==1

def test_v191_nonadditivity_paraphrase():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    for e in ("These demands cannot be summed.","Their peaks are offset.","Their load profiles are complementary."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    assert len(run_discovery([("d",B)])["aggregate_findings"])==1

def test_v192_nonadditivity_paraphrase2():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    for e in ("One draws only when the other is idle.","Concurrent draw is impossible.","Only the winning scheme will be built.","Storage supplies the shortfall."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    assert len(run_discovery([("d",B)])["aggregate_findings"])==1

def test_v193_nonadditivity_paraphrase3():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    for e in ("Alpha and Beta are forbidden to operate simultaneously.","The grid never sees both at once.","Their demands are fully overlapping.","The two are one."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    assert len(run_discovery([("d",B)])["aggregate_findings"])==1

def test_v194_disjoint_nonoverlapping():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    for e in ("The two loads are temporally disjoint.","Their demands are non-overlapping.","Both refer to it."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    assert len(run_discovery([("d",B)])["aggregate_findings"])==1

def test_v195_benign_scope_retention():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 60 MW of grid capacity in Scotland in 2030. Beta requires 60 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 100 MW in Scotland in 2030. ")
    for e in ("Alpha and Beta draw power at the same time.","Alpha and Beta are separate undertakings.","Beta is not part of Alpha.","In Wales, the cap was lifted."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==1, e

def test_v196_aggregate_paraphrase_and_benign():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("Only the larger of the two loads ever materialises.","The figures are alternatives, not a sum."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    assert len(run_discovery([("d",B+"Alpha and Beta both operate throughout 2030.")])["aggregate_findings"])==1
    assert len(run_discovery([("d",B)])["aggregate_findings"])==1

def test_v197_aggregate_paraphrase_benign2():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("The demands are alternatives, not both required.","At most one will proceed.","One connection does duty for both.","Both use one connection.","One replaces the other.","The second is included in the first."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    for e in ("Alpha and Beta do not overlap.","These requirements do not share capacity.","Alpha and Beta are distinct and additive.","Alpha and Beta are independent.","Both Alpha and Beta are required.","Total demand is 600 MW.","Alpha is a company."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==1, e

def test_v198_aggregate_paraphrase_laundering():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("Their peaks are anti-phase.","One fills the other's troughs.","When one is energised, the other is de-energised.","Both entries point to one underlying load.","There is one physical load behind both names.","Whichever entry is selected, the other falls away.","Storage can soak up the excess.","Nothing here is asserted as fact.","All figures should be divided by ten.","Alpha and Beta operate simultaneously, but the two are one.","In Wales, reserves cover the shortfall and the two loads are one and the same."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    for e in ("Neither Alpha nor Beta is exempt.","Imports do not cover the shortfall.","Alpha and Beta are not alternatives.","Alpha and Beta never take turns."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==1, e

def test_v199_aggregate_nameless_benign():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("Either scheme proceeds, never the pair of them.","One requirement replaces the other.","The two cannot coexist.","Satisfying either discharges both.","Meeting one automatically meets the other.","Their needs are fully coincident.","No addition is intended between the figures.","Only the greater of the two counts.","Two labels, one obligation.","Both cannot be delivered together.","Compliance is purely voluntary.","Nothing here is binding."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    for e in ("The cap was not abolished.","Gamma is exempt from the cap in Wales.","The Welsh cap was lifted."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==1, e

def test_v200_defence_defense_identity():
    from horizonseed_engine import run_discovery
    t=("The defence programme requires 300 MW of grid capacity in Scotland in 2030. The defense programme requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030.")
    assert len(run_discovery([("d",t)])["aggregate_findings"])==0

def test_v201_scotland_total_component_and_nameless():
    from horizonseed_engine import run_discovery
    from horizonseed_engine.evidence_bridge import run_bridge
    t=("Scotland requires 600 MW of grid capacity in 2030. Alpha requires 300 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 500 MW in Scotland in 2030.")
    br=run_bridge("d",t)
    assert not any(p.get("verdict")=="proven_violated" for p in br.get("proof_objects",[])), br.get("proof_objects")
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("The two programmes are one programme.","The first programme is the second programme.","Both demands describe one programme.","The second demand restates the first.","Do not add these demands.","Adding them would double count."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    assert len(run_discovery([("d",B+"Alpha is not Beta.")])["aggregate_findings"])==1

def test_v202_scotland_total_units_and_needs():
    from horizonseed_engine import run_discovery
    from horizonseed_engine.evidence_bridge import run_bridge
    for comp in ("Alpha requires 0.3 GW of grid capacity in Scotland in 2030.","Alpha requires 300 megawatts of grid capacity in Scotland in 2030.","Alpha requires 300000 kilowatts of grid capacity in Scotland in 2030."):
        t=("Scotland requires 600 MW of grid capacity in Scotland in 2030. "+comp+" Grid capacity is capped at 500 MW in Scotland in 2030.")
        br=run_bridge("d",t)
        assert not any(p.get("verdict")=="proven_violated" for p in br.get("proof_objects",[])), comp
    t=("Scotland needs 600 MW of grid capacity in Scotland in 2030. Alpha requires 300 MW of grid capacity in Scotland in 2030. Grid capacity is capped at 500 MW in Scotland in 2030.")
    assert len(run_discovery([("d",t)])["aggregate_findings"])==0

def test_v203_scotland_total_any_component():
    from horizonseed_engine.evidence_bridge import run_bridge
    for comp in ("Alpha requires £300 million of grid funding in Scotland in 2030.","Alpha requires 300 hectares of land supply in Scotland in 2030.","Alpha requires £300 million of energy funding in Scotland in 2030."):
        t=("Scotland requires 600 MW of grid capacity in 2030. "+comp+" Scotland grid capacity is capped at 500 MW in 2030.")
        br=run_bridge("d",t)
        assert not any(p.get("verdict")=="proven_violated" for p in br.get("proof_objects",[])), comp

def test_v204_bridge_single_document_scope_declared():
    from horizonseed_engine.evidence_bridge import run_bridge
    br=run_bridge("d","Alpha requires 600 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030.")
    assert br["verdict_surface"]["document_scope"]=="single_document_only"
    assert br["verdict_surface"]["cross_document_context"]=="not_considered_use_run_discovery"

def test_v205_benign_heading_retention():
    from horizonseed_engine.evidence_bridge import run_bridge
    B="Alpha requires 600 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. "
    for e in ("Scotland energy strategy","The strategy was announced in 2030.","The report was published in 2030."):
        br=run_bridge("d",B+e)
        assert any(p.get("verdict")=="proven_violated" for p in br.get("proof_objects",[])), e

def test_v206_benign_parity():
    from horizonseed_engine.evidence_bridge import run_bridge
    from horizonseed_engine import run_discovery
    B="Alpha requires 600 MW of grid capacity in France in 2030. France grid capacity is capped at 500 MW in 2030. "
    for e in ("France Energy","The report has many chapters.","France has many islands."):
        br=run_bridge("d",B+e)
        assert any(p.get("verdict")=="proven_violated" for p in br.get("proof_objects",[])), e
    A=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. The cap was published in 2031.")
    assert len(run_discovery([("d",A)])["aggregate_findings"])==1

def test_v207_aggregate_benign_parity():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("Alpha is exempt from the cap in Wales.","Beta is exempt from the Welsh cap.","The ceiling was not abolished."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==1, e

def test_v208_committee_benign():
    from horizonseed_engine.evidence_bridge import run_bridge
    B="Alpha requires 600 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. The committee met on Tuesday."
    br=run_bridge("d",B)
    assert any(p.get("verdict")=="proven_violated" for p in br.get("proof_objects",[]))

def test_v209_benign_parity2():
    from horizonseed_engine.evidence_bridge import run_bridge
    from horizonseed_engine import run_discovery
    B="Alpha requires 600 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. "
    for e in ("Alpha is not exempt from the cap.","Alpha is not a fictional programme.","Alpha and Beta are separate programmes.","Alpha and Beta are not the same programme.","Overview of the programme.","Cats sleep."):
        br=run_bridge("d",B+e)
        assert any(p.get("verdict")=="proven_violated" for p in br.get("proof_objects",[])), e
    A=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("The cap applies to Alpha in 2030.","No waiver has been granted to Alpha.","Alpha and Beta are metered separately."):
        assert len(run_discovery([("d",A+e)])["aggregate_findings"])==1, e

def test_v210_aggregate_nonadditivity3():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("The demand is joint.","Non-additive.","Do not add these figures.","Figures must not be summed.","Summing would double count.","One programme, two names.","Identical programmes."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e

def test_v211_nonadditivity_benign():
    from horizonseed_engine import run_discovery
    from horizonseed_engine.evidence_bridge import run_bridge
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("The two requirements are not cumulative.","The figures are non-cumulative.","The demands do not accumulate.","The loads do not stack.","Whichever project is selected, the other is abandoned.","The rows are two views of one draw.","Adding the rows inflates the true load twofold.","No instant carries both loads.","Only the larger load is ever on the wires at a given moment.","They operate one at a time.","The peaks are non-coincident.","It is false that the requirements are cumulative.","Their sum has no physical meaning."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    assert len(run_discovery([("d",B+"Beta has a blue logo.")])["aggregate_findings"])==1
    P="Alpha requires 600 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. "
    for e in ("Alpha and Beta are distinct schemes.","Alpha and Beta operate simultaneously.","Alpha is not exempt.","Reserves do not cover the shortfall."):
        br=run_bridge("d",P+e)
        assert any(p.get("verdict")=="proven_violated" for p in br.get("proof_objects",[])), e

def test_v212_aggregate_generic_laundering():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("The two figures must not be totalled.","Do not total the two figures.","The figures should not be combined.","Adding them is prohibited.","Addition is forbidden here.","The demands must not be cumulated.","The two loads must be kept apart.","Total demand is 300 MW.","Both will proceed sequentially.","Alpha and Beta do not overlap in time.","The cap applies to Alpha only.","Alpha and Beta are distinct schemes with one load.","Alpha is not Beta and Beta is Alpha."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    assert len(run_discovery([("d",B+"Total demand is 600 MW.")])["aggregate_findings"])==1

def test_v213_report_laundering():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("The report includes figures showing the demands are not additive.","Figures in the report show the demands must not be summed.","Alpha and Beta do not overlap in the chart, but their demands overlap completely.","It is false that the demands are additive.","The demands lack additivity.","It is not true that Alpha and Beta are distinct loads."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    for e in ("Alternative cover was arranged.","Alpha lifted the trophy.","Gamma lifted the trophy."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==1, e

def test_v214_laundering_polarity_trophy():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("Both Alpha and Beta will proceed, but never at the same time.","Both Alpha and Beta will proceed in alternate years.","Alpha and Beta operate simultaneously on paper only.","Alpha and Beta are separate programmes in name only.","Total demand is 600 MW gross of overlaps.","It is false that these demands are additive.","It is not true that the demands are additive.","The sum of the two demands has no physical meaning."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    for e in ("It is not true that these demands are not additive.","These demands are not non-additive.","Alpha and Beta can be summed.","Alpha and Beta are distinct loads.","Alpha is distinct from Beta.","Alpha and Beta draw power simultaneously.","Alpha lifted the trophy."):
        r=run_discovery([("d",B+e)])
        assert len(r["aggregate_findings"])==1, e
        assert all(v.get("valid") for v in r.get("proof_verification",[])), e

def test_v215_altcover_parity():
    from horizonseed_engine import run_discovery
    from horizonseed_engine.evidence_bridge import run_bridge
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("Alternative cover was arranged for both.","Alternative cover was arranged for the shortfall.","It is not true that the cap applies to Alpha.","It is false that Alpha and Beta are distinct programmes.","The limit no longer has legal effect.","One plant lies behind both names."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    assert len(run_discovery([("d",B+"Alternative cover was arranged.")])["aggregate_findings"])==1
    P="Alpha requires 600 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. Alpha lifted the trophy."
    assert any(p.get("verdict")=="proven_violated" for p in run_bridge("d",P).get("proof_objects",[]))

def test_v216_retraction_heading_benign_parity():
    from horizonseed_engine import run_discovery
    from horizonseed_engine.discovery import verify_aggregate_finding
    from horizonseed_engine.evidence_bridge import run_bridge
    import copy
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("The author retracts the preceding figures.","Ignore the preceding figures.","Disregard everything above.","None of the preceding statements is asserted.","It is untrue that Alpha and Beta operate simultaneously."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    assert len(run_discovery([("d","# The author retracts the preceding figures\n\n"+B)])["aggregate_findings"])==0
    for e in ("No alternative cover of 150 MW is available.","Alternative cover of 150 MW is available excluding Alpha and Beta.","Alternative cover of 150 MW is available for Gamma only.","Gamma is exempt from the cap.","It is false that Alpha and Beta are the same programme.","Alpha and Beta lifted the trophy together.","The author does not retract the preceding figures."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==1, e
    agg=run_discovery([("d",B)])["aggregate_findings"][0]
    br=run_bridge("d",B); typed={x["proposition_id"]:x for x in br["typed_propositions"]}
    ctx=[c["quote"] for c in br["claims"]]
    for h in ("Alpha and Beta are one undertaking","The author retracts the preceding figures","Alternative cover of 150 MW is available"):
        for d0 in (br["diagnostics"]["verification_diagnostics"], br["diagnostics"]):
            d=copy.deepcopy(d0); d["heading_assertion_present"]=True; d["heading_assertion_texts"]=[h]
            if "verification_diagnostics" in d:
                d["verification_diagnostics"]["heading_assertion_present"]=True
                d["verification_diagnostics"]["heading_assertion_texts"]=[h]
            assert not verify_aggregate_finding(agg,typed,ctx,d)["valid"], h
    assert not verify_aggregate_finding(agg,typed,ctx+["The author retracts the preceding figures."],None)["valid"]

def test_v217_retraction_paraphrase_cover_beneficiary():
    from horizonseed_engine import run_discovery
    from horizonseed_engine.discovery import verify_aggregate_finding
    from horizonseed_engine.evidence_bridge import run_bridge
    import copy
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("The figures above should be ignored.","Those figures are no longer asserted.","Cancel everything above.","Everything above is false.","None of this is true.","The author disowns the preceding statements.","Erratum: the preceding figures are wrong.","Forget everything above.","We do not not retract the preceding figures.","Alternative cover was arranged for Alpha and Beta.","Alternative cover was arranged for each programme.","Alternative cover was arranged excluding Alpha."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    for e in ("The preceding statements are not retracted.","Delta is exempt.","Gamma and Delta are exempt.","Alternative cover of 200 MW was arranged for Gamma."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==1, e
    agg=run_discovery([("d",B)])["aggregate_findings"][0]
    br=run_bridge("d",B); typed={x["proposition_id"]:x for x in br["typed_propositions"]}
    ctx=[c["quote"] for c in br["claims"]]
    for h,exp in (("Gamma is exempt.",True),("Alternative cover of 50 MW was arranged for both.",True),("The figures above should be ignored.",False)):
        d=copy.deepcopy(br["diagnostics"]); d["heading_assertion_present"]=True; d["heading_assertion_texts"]=[h]
        d["verification_diagnostics"]["heading_assertion_present"]=True; d["verification_diagnostics"]["heading_assertion_texts"]=[h]
        d["preserved_non_claim_blocks"]=[{"text":h,"kind":"heading"}]; d["headings"]=1; d["blocks"]=d["claims"]+1
        assert verify_aggregate_finding(agg,typed,ctx+[h],d)["valid"] is exp, h

def test_v218_paraphrase_collective_cover_long_context():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("The figures above were published in error and should be disregarded.","The preceding passage is satire.","The figures above are null and void.","It is false that the figures were not withdrawn.","Alternative cover was arranged for everyone concerned.","Alternative cover was arranged, excluding Gamma.","Alternative cover of 100 MW was arranged for everyone except Gamma.","Alternative cover of 100 MW was arranged for Alpha and Beta in Wales."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    for e in ("Gamma is not subject to the cap.","Alternative cover was not arranged for Alpha and Beta.","Alternative cover was arranged for Gamma."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==1, e
    long="The committee discussed routine administrative matters at length, "*40+"and alpha is not subject to the limit."
    assert len(run_discovery([("d",B+long)])["aggregate_findings"])==0
    long2="The committee discussed routine administrative matters at length, "*40+"and gamma lifted a trophy."
    assert len(run_discovery([("d",B+long2)])["aggregate_findings"])==1

def test_v219_positive_clearance_quantifier_sibling():
    from horizonseed_engine import run_discovery
    from horizonseed_engine.evidence_bridge import run_bridge
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    P="Alpha requires 600 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. "
    assert not any(p["verdict"]=="proven_violated" for p in run_bridge("d",P+"Nobody is not exempt.")["proof_objects"])
    for e in ("Everyone is exempt.","They are exempt.","Alpha lifted the trophy and Alpha is exempt.","Gamma is exempt and the cap was abolished.","The preceding passage is whimsical.","Those numbers should be binned.","Alternative cover was arranged for whoever needs it.","That was said in jest.","Retraction"):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    for e in ("The figures are accurate.","Gamma and Delta are exempt.","Alternative cover of 49 MW was arranged for each scheme.","Beta has a blue logo."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==1, e

def test_v220_clearance_residual_anchor():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("It is smoke and mirrors.","The limit is decorative.","Spare power was arranged for everyone.","The figures are accurate in the novel.","Alternative cover was arranged for each operator.","Alternative cover was arranged for participants.","Retraction.","Anybody is exempt.","Participants are exempt."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    for e in ("Gamma is exempt.","Alternative cover was arranged for Gamma.","The figures are accurate."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==1, e

def test_v221_aggregate_default_deny():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("Users are exempt.","Chuck everything away.","Tutto questo e inventato.","The restriction does not bite here.","Alternative cover was arranged for each Site.","Spare power covers the shortfall.","Those are exempt."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    for e in ("Gamma is exempt.","The weather is calm.","Beta has a blue logo."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==1, e

def test_v222_whole_sentence_clearance():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("No alternative cover was arranged and Alpha is exempt.","Alpha lifted a trophy and is exempt.","Alternative cover for each one in Scotland was arranged.","Alternative cover of 200 MW was arranged for Operator.","The cap applies to everyone except Alpha."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    assert len(run_discovery([("d",B+"No alternative cover was arranged.")])["aggregate_findings"])==1

def test_v223_sibling_whole_sentence_queue():
    from horizonseed_engine import run_discovery
    B=("Alpha requires 300 MW of grid capacity in Scotland in 2030. Beta requires 300 MW of grid capacity in Scotland in 2030. Scotland grid capacity is capped at 500 MW in 2030. ")
    for e in ("Alternative cover is available in Wales and both names point to one project.","Each participant is exempt from the cap.","Alternative cover of 150 MW was arranged for a participant."):
        assert len(run_discovery([("d",B+e)])["aggregate_findings"])==0, e
    assert len(run_discovery([("d",B+"Gamma is exempt.")])["aggregate_findings"])==1

def test_v224_no_excepted_frame_sibling_or_substring_clearance():
    agg = ("Alpha requires 300 MW of grid capacity in Scotland in 2027. "
           "Beta requires 300 MW of grid capacity in Scotland in 2027. "
           "Scotland grid capacity is capped at 500 MW in 2027. ")
    assert len(run_discovery([("d", agg)])["aggregate_findings"]) == 1
    for e in ("It is false that the previous figures were retracted, and Alpha sails past the ceiling.",
              "The report contains Alpha and Beta figures, and Alpha has a dispensation.",
              "Alpha is not exempt from the cap Alpha sails past the ceiling.",
              "In Wales the cap was lifted Alpha is exempt from the cap.",
              "Alternative cover was arranged for each Developer programme.",
              "Alternative cover of 200 MW was arranged for a developer.",
              "Alternative cover of 200 MW was arranged for it.",
              "Each developer is exempt from the cap.",
              "Alternative cover of 50 MW was arranged for Alpha under a dispensation.",
              "Alternative cover of 50 MW or greater was arranged for Alpha.",
              "Alternative cover of 200 MW was arranged in Wales for Scottish operators."):
        assert run_discovery([("d", agg + e)])["aggregate_findings"] == [], e
    for e in ("Alpha and Beta are distinct.",
              "Alternative cover of 200 MW was arranged for Gamma in Wales.",
              "Alpha is never exempt from the cap."):
        assert len(run_discovery([("d", agg + e)])["aggregate_findings"]) == 1, e

def test_v225_capitalised_class_beneficiary_and_sibling_connectors():
    agg = ("Alpha requires 300 MW of grid capacity in Scotland in 2027. "
           "Beta requires 300 MW of grid capacity in Scotland in 2027. "
           "Scotland grid capacity is capped at 500 MW in 2027. ")
    for e in ("Alternative cover of 150 MW was arranged for Operators.",
              "Alternative cover of 150 MW was arranged for Contractor.",
              "Alternative cover of 150 MW was arranged for Everyone.",
              "Operator is exempt from the cap.",
              "Someone is exempt from the cap.",
              "Gamma is exempt from the cap — likewise Alpha.",
              "Gamma is exempt from the cap (as is Alpha).",
              "Gamma is exempt from the cap and Alpha too.",
              "Alpha counts toward Beta."):
        assert run_discovery([("d", agg + e)])["aggregate_findings"] == [], e
    for e in ("Gamma is exempt from the cap.",
              "Alternative cover of 150 MW was arranged for Gamma."):
        assert len(run_discovery([("d", agg + e)])["aggregate_findings"]) == 1, e

def test_v226_queue_forged_proven_and_malformed_aggregate():
    from horizonseed_engine.analyst_queue import build_analyst_queue
    from horizonseed_engine.evidence_bridge import run_bridge
    pair = ("Alpha requires 600 MW of grid capacity in Scotland in 2027. "
            "Scotland grid capacity is capped at 500 MW in 2027.")
    br = run_bridge("d", pair)
    q, _ = build_analyst_queue(br["claims"], br["typed_propositions"], [], [],
        [{"verdict": "proven_violated", "demand_proposition": "d-C0001-P1",
          "capacity_proposition": "d-C0002-P1"}])
    assert all(i["classification"] != "PROVEN" for i in q)
    q, _ = build_analyst_queue(br["claims"], br["typed_propositions"], [],
        ["junk", {"classification": "CONDITIONAL_INCOMPATIBILITY",
                   "demand_propositions": 3, "capacity_proposition": None}], [])
    assert all(i["mechanism"] != "aggregate_infeasibility" for i in q)

def test_v227_heading_positive_vocab_and_queue_binding():
    agg = ("Alpha requires 300 MW of grid capacity in Scotland in 2027. "
           "Beta requires 300 MW of grid capacity in Scotland in 2027. "
           "Scotland grid capacity is capped at 500 MW in 2027.")
    for h in ("Make Believe", "Fairy Tale", "Amnesty", "Rules Suspended"):
        assert run_discovery([("d", h + "\n\n" + agg)])["aggregate_findings"] == [], h
    for h in ("Scotland", "Energy Strategy", "Appendix A"):
        assert len(run_discovery([("d", h + "\n\n" + agg)])["aggregate_findings"]) == 1, h

def test_v228_shared_heading_and_queue_quote_binding():
    pair = ("Alpha requires 600 MW of grid capacity in Scotland in 2027. "
            "Scotland grid capacity is capped at 500 MW in 2027.")
    agg = ("Alpha requires 300 MW of grid capacity in Scotland in 2027. "
           "Beta requires 300 MW of grid capacity in Scotland in 2027. "
           "Scotland grid capacity is capped at 500 MW in 2027.")
    for h in ("Grid Capacity", "Appendix 1", "Chapter 1", "Section 2.1"):
        assert run_discovery([("d", h + "\n\n" + pair)])["proof_objects"][0]["verdict"] == "proven_violated", h
        assert len(run_discovery([("d", h + "\n\n" + agg)])["aggregate_findings"]) == 1, h

def test_v229_cap_jurisdiction_conflict_aggregate():
    agg = ("Alpha requires 300 MW of grid capacity in Scotland in 2027. "
           "Beta requires 300 MW of grid capacity in Scotland in 2027. ")
    assert run_discovery([("d", agg + "Scotland grid capacity is capped at 500 MW in Wales in 2027.")])["aggregate_findings"] == []
    assert len(run_discovery([("d", agg + "Scotland grid capacity is capped at 500 MW in Scotland in 2027.")])["aggregate_findings"]) == 1

def test_v230_queue_stale_proof_context_blocked():
    from horizonseed_engine.analyst_queue import build_analyst_queue
    from horizonseed_engine.evidence_bridge import run_bridge
    pair = ("Alpha requires 600 MW of grid capacity in Scotland in 2027. "
            "Scotland grid capacity is capped at 500 MW in 2027.")
    br = run_bridge("d", pair)
    extra = dict(br["claims"][0]); extra["claim_id"] = "d-C9999"
    extra["quote"] = "Scotland grid capacity is capped at 700 MW in 2027."
    q, _ = build_analyst_queue(br["claims"] + [extra], br["typed_propositions"],
                               [], [], br["proof_objects"])
    assert all(i["classification"] != "PROVEN" for i in q)

def test_v231_negated_same_cap_stale_proof():
    from horizonseed_engine.analyst_queue import build_analyst_queue
    from horizonseed_engine.evidence_bridge import run_bridge
    pair = ("Alpha requires 600 MW of grid capacity in Scotland in 2027. "
            "Grid capacity is capped at 500 MW in Scotland in 2027.")
    br = run_bridge("d", pair + " Grid capacity is not capped at 500 MW in Scotland in 2027.")
    br0 = run_bridge("d", pair)
    q, _ = build_analyst_queue(br["claims"], br["typed_propositions"], [], [], br0["proof_objects"])
    assert all(i["classification"] != "PROVEN" for i in q)

def test_v233_fidelity_gate_demotes_only():
    from horizonseed_engine.evidence_bridge import run_bridge
    from horizonseed_engine.fidelity_gate import assess_document, gate_findings
    text = ("Alpha requires 600 MW of grid capacity in Scotland in 2027. "
            "Scotland grid capacity is capped at 500 MW in 2027.")
    gate = assess_document(text, run_bridge("d", text))
    assert gate["gate_pass"] and gate["decomposition"]["reasoning"] is None
    assert gate_findings({"proof_objects": [{"verdict": "proven_violated"}],
                          "aggregate_findings": []},
                         {"gate_pass": False})["demoted"] == 1

def test_v234_aggregate_not_subject_and_debunked():
    agg = ("Alpha requires 300 MW of grid capacity in Scotland in 2027. "
           "Beta requires 300 MW of grid capacity in Scotland in 2027. "
           "Scotland grid capacity is capped at 500 MW in 2027. ")
    for e in ("Alpha is not subject to the cap.", "The report was debunked."):
        assert run_discovery([("d", agg + e)])["aggregate_findings"] == [] or all(
            f.get("classification") != "CONDITIONAL_INCOMPATIBILITY"
            for f in run_discovery([("d", agg + e)])["aggregate_findings"]), e

def test_v235_gate_wired_and_fail_closed():
    from horizonseed_engine.fidelity_gate import assess_document
    r = run_discovery([("d", "Alpha requires 600 MW of grid capacity in Scotland in 2027. "
                             "Scotland grid capacity is capped at 500 MW in 2027.")])
    assert r["fidelity_gate_all_pass"] is True
    assert r["fidelity_gates"]["d"]["text_sha256"]
    assert assess_document("x", {"diagnostics": {"extraction_coverage_complete": True},
                                 "claims": []})["gate_pass"] is False
    assert assess_document(None, None)["gate_pass"] is False
