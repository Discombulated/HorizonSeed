"""Progress 66 v20: analyst queue, table semantics, context clearance.

Synthetic only; no P37 documents, no model calls. Queue items are
potential findings for analyst adjudication, never proof.
"""
from horizonseed_engine.discovery import run_discovery
from horizonseed_engine.evidence_bridge import run_bridge, parse_numeric_v2


def _filler(n, seed=0):
    topics = ["harbour maintenance", "library services",
              "road resurfacing", "school meals", "park upkeep",
              "waste collection", "street lighting", "museum funding"]
    out = []
    for i in range(n):
        t = topics[(i + seed) % len(topics)]
        out.append(f"The council will continue {t} programme {i + seed} "
                   "in line with the annual service plan and published "
                   "standards.")
        out.append(f"Officers reported that {t} performance remained "
                   f"broadly stable during the reporting period {i + seed}.")
    return out


PLANTED = [
    "The Northern Grid programme requires 850 MW of grid capacity in Scotland in 2030.",
    "Grid capacity in Scotland is capped at 600 MW in 2030 under the network licence.",
    "The island ferry electrification programme depends on diesel generator backup at every terminal.",
    "Diesel generators are prohibited at all island ferry terminals from 2028.",
    "The new hospital wing must open by 2027 to meet the waiting list commitment.",
    "The hospital wing construction cannot complete before 2029 because the steel frame delivery is delayed until 2029.",
    "The city commits to retrofit 40000 homes by 2030 to meet the insulation target.",
    "The insulation workforce can retrofit at most 3000 homes per year under current training capacity.",
    "The transport budget allocates £900 million to the tram extension in 2029.",
    "The transport budget is capped at £500 million in total in 2029.",
]


def test_queue_surfaces_planted_tensions_above_boilerplate():
    doc = "\n".join(_filler(60) + PLANTED + _filler(60, 100))
    r = run_discovery([("d", doc)])
    mechs = [q["mechanism"] for q in r["analyst_queue"][:6]]
    for expected in ("numeric_demand_capacity",
                     "dependency_prohibition",
                     "timeline_deadline_availability",
                     "target_rate_feasibility",
                     "budget_allocation_cap"):
        assert expected in mechs, mechs
    assert all(q["classification"] == "POTENTIAL"
               for q in r["analyst_queue"][:6])
    assert all(q["unresolved_questions"] and q["suggested_check"]
               for q in r["analyst_queue"])
    # boilerplate flood pruned at generation, audited
    assert r["candidate_audit"]["generated"] < 100
    assert r["analyst_queue_audit"][
        "boilerplate_pairs_pruned_at_generation"] > 1000


def test_identifier_numbers_are_not_quantities():
    assert parse_numeric_v2(
        "The council will continue museum funding programme 7 in "
        "line with the annual service plan.") == []
    r = run_bridge("d", "The council will continue museum funding "
                        "programme 7 in line with the plan. "
                        "Officers reported stable performance during "
                        "the reporting period 12.")
    assert all(not c["numeric"] for c in r["claims"])


def test_table_header_year_unit_role_inheritance():
    table = ("Energy outlook\n"
             "Region | Demand 2030 (MW) | Capacity 2030 (MW) | "
             "Demand 2040 (MW) | Capacity 2040 (MW)\n"
             "Scotland | 850 | 600 | 900 | 950\n"
             "Wales | 300 | 500 | 320 | 500\n"
             "Total | 1150 | 1100 | 1220 | 1450\n")
    r = run_discovery([("t", table)])
    items = [q for q in r["analyst_queue"]
             if q["mechanism"] == "table_numeric"]
    pairs = {(q["arithmetic"]["demand_cell"]["row_label"],
              q["arithmetic"]["year"]) for q in items}
    assert ("Scotland", 2030) in pairs
    assert ("Total", 2030) in pairs
    assert ("Wales", 2030) not in pairs
    # header years never became data values; totals reconcile
    assert all(q["arithmetic"].get("stated_total") is None
               for q in items)
    recs = run_bridge("t", table)["diagnostics"]["table_records"]
    assert all(x["value"] not in (2030.0, 2040.0) for x in recs)
    assert all(x["proof_eligible"] is False for x in recs)


def test_table_currency_scale_inheritance():
    table = ("Budget (£ million)\n"
             "Item | 2029 | 2030\n"
             "Tram extension allocation | 900 | 200\n"
             "Transport budget cap | 500 | 600\n")
    r = run_discovery([("t", table)])
    items = [q for q in r["analyst_queue"]
             if q["mechanism"] == "table_numeric"]
    assert len(items) == 1
    assert items[0]["arithmetic"]["demand_value"] == 900_000_000.0
    assert items[0]["arithmetic"]["year"] == 2029


def test_two_column_deinterleaving():
    left = ["The council requires 850 MW of grid",
            "capacity in Scotland in 2030 for the",
            "northern programme to proceed on time.",
            "Grid capacity is capped at 600 MW",
            "in Scotland in 2030 under licence."]
    right = ["Library opening hours will extend",
             "on Saturdays during the winter",
             "months for all branch libraries.",
             "Museum funding remains stable in",
             "the coming financial year overall."]
    doc = "\n".join(l.ljust(45) + r for l, r in zip(left, right))
    quotes = [c["quote"] for c in run_bridge("c", doc)["claims"]]
    assert any("850 MW of grid capacity in Scotland" in q
               for q in quotes)
    assert not any("Library" in q and "850" in q for q in quotes)


PAIR = ("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030. ")


def _verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_explicit_defeaters_no_longer_hide_behind_exemptions():
    for ctx in [
            "There are no exceptions to the cap for anyone except Alpha.",
            "Ministers welcomed the decision to set the ceiling aside.",
            "Alpha depends on the grid capacity cap being waived in practice.",
            "Alpha folded last year.",
            "Forty is the upper bound at every site.",
            "Sixty is a brief spike; forty is a monthly average.",
            "Le plafond a été supprimé hier par le ministère.",
            "Потолок был отменён вчера министерством.",
            "Whitehall junked the edict yesterday.",
            "The pantomime script contains the two paragraphs.",
            "The edict was withdráwn yesterday."]:
        assert "proven_violated" not in _verdicts(PAIR + ctx), ctx


def test_benign_context_still_proves():
    assert "proven_violated" in _verdicts(PAIR)
    # v26 positive clearance: unclassified benign prose blocks
    # proven (real documents yield potential by design).
    assert "potential_violation" in _verdicts(
        PAIR + "Library opening hours will extend on Saturdays "
               "during winter.")
    assert "proven_violated" in _verdicts(
        PAIR + "The cap was announced in 2029.")


def test_queue_deterministic():
    doc = "\n".join(_filler(20) + PLANTED)
    r1 = run_discovery([("d", doc)])
    r2 = run_discovery([("d", doc)])
    assert r1["analyst_queue"] == r2["analyst_queue"]


def test_footnote_marker_sentence_boundary():
    t = ("The programme requires 850 MW of grid capacity in Scotland "
         "in 2030.[1] Grid capacity is capped at 600 MW in Scotland "
         "in 2030.\n[1] Figures exclude island interconnectors.")
    quotes = [c["quote"] for c in run_bridge("d", t)["claims"]]
    assert any(q.endswith("2030.[1]") for q in quotes)
    assert any(q.startswith("Grid capacity is capped") for q in quotes)


def test_queue_demotes_non_asserted_and_disjoint_numeric():
    cap = (" Grid capacity in Scotland is capped at 600 MW in 2030.")
    for demand in [
            "Alpha does not require 850 MW of grid capacity in Scotland in 2030.",
            "Critics claim Alpha requires 850 MW of grid capacity in Scotland in 2030.",
            "Alpha requires 850 MW of grid capacity in Wales in 2030.",
            "Alpha requires 850 MW of grid capacity in Scotland in 2040."]:
        r = run_discovery([("d", demand + cap)])
        numeric = [q for q in r["analyst_queue"]
                   if q["mechanism"] == "numeric_demand_capacity"]
        assert numeric and numeric[0]["tier"] != "P1", demand
        assert numeric[0]["arithmetic"]["demotion_flags"]
    r = run_discovery([("d", "The ferry programme does not depend on "
                             "diesel generators at terminals. Diesel "
                             "generators are prohibited at all ferry "
                             "terminals from 2028.")])
    assert not [q for q in r["analyst_queue"]
                if q["mechanism"] == "dependency_prohibition"]
