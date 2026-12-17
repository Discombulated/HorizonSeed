"""Historical-precedent retrieval for candidate findings.

Two kinds of case, never confused:
- ``historical_sourced``: minimal facts checked against a named source
  on the recorded date. Only the sourced statements are asserted; the
  lesson/disanalogy fields are analyst framing, not source claims.
- ``synthetic_illustrative``: invented cases that illustrate a mechanism.
  They are NOT evidence, have no source, and must never be quoted as
  real events. ``validate_cases`` enforces the labelling.

Precedent is analogy, not proof: a match shows a mechanism has bitten
before (or could bite, for synthetic), never that this finding is real.
"""
import re

CASES = [
    {
        "id": "H-155MM",
        "title": "US 155mm artillery ammunition production ramp",
        "provenance": "historical_sourced",
        "verification_status": "source_checked_2026-12-17",
        "source": {"name": "US Department of Defense Inspector General, "
                           "Report No. DOWIG-2026-095 (9 July 2026)",
                   "url": "https://media.defense.gov/2026/Jul/10/2003960034/-1/-1/1/DOWIG-2026-095_REDACTED_FINAL%20SECURE.PDF",
                   "checked": "2026-12-17"},
        "finding_types": ["quantitative_infeasibility", "dependency",
                          "target_vs_mechanism", "instrument_vs_constraint"],
        "mechanism_tags": ["production", "munitions", "bottleneck",
                           "capacity", "industrial", "ramp", "shells"],
        "stated_aim": "Produce 100,000 155mm rounds per month by October 2025.",
        "constraint": "Projectile metal part production was the limiting "
                      "factor for reaching the goal.",
        "outcome": "Monthly production rose from 14,000 to 36,000 rounds "
                   "by March 2026; the October 2025 goal was not met.",
        "disanalogies": ["Different country/programme scale and urgency.",
                         "Wartime demand shock, not peacetime planning."],
        "lesson": "A production target is only as feasible as its slowest "
                  "qualified sub-component; funding assembly does not "
                  "create upstream parts.",
        "quantitative_pattern": "target_rate vs bottleneck_rate; "
                                "shortfall = target - min(stage rates)",
    },
    {
        "id": "H-AJAX",
        "title": "UK Ajax armoured vehicle programme",
        "provenance": "historical_sourced",
        "verification_status": "source_checked_2026-12-17",
        "source": {"name": "UK National Audit Office, The Ajax programme "
                           "(11 March 2022)",
                   "url": "https://www.nao.org.uk/wp-content/uploads/2022/03/The-Ajax-programme-Summary.pdf?ref=restoremag.com",
                   "checked": "2026-12-17"},
        "finding_types": ["timeline_vs_capability", "instrument_vs_constraint",
                          "target_vs_mechanism"],
        "mechanism_tags": ["procurement", "vehicle", "schedule", "trials",
                           "complexity", "contract"],
        "stated_aim": "589 vehicles under a GBP 5.522bn firm-priced contract; "
                      "initial operating capability July 2020, later revised "
                      "to June 2021.",
        "constraint": "Excessive noise and vibration concerns; design and "
                      "manufacture overlapped far more than expected.",
        "outcome": "The June 2021 date was missed; by December 2021 the "
                   "Department had received 26 vehicles and paid "
                   "GBP 3.167bn.",
        "disanalogies": ["Single-platform programme, not a strategy-wide "
                         "commitment set.",
                         "Firm-priced contract structure is specific."],
        "lesson": "Concurrency (manufacture before design maturity) "
                  "converts a schedule commitment into a trials-and-rework "
                  "queue; count received/accepted units, not hulls built.",
        "quantitative_pattern": "accepted_units vs paid_share; "
                                "overlap_years vs planned_overlap",
    },
    {
        "id": "H-COLLINS",
        "title": "Australia Collins-class submarine life-of-type extension",
        "provenance": "historical_sourced",
        "verification_status": "source_checked_2026-12-17",
        "source": {"name": "Australian National Audit Office, Collins class "
                           "Life of Type Extension audit (May 2026), text "
                           "via ANAO senate estimates page",
                   "url": "https://www.anao.gov.au/senate-estimates/foreign-affairs-defence-and-trade",
                   "checked": "2026-12-17"},
        "finding_types": ["timeline_vs_capability", "dependency",
                          "scope_vs_breadth"],
        "mechanism_tags": ["submarine", "availability", "maintenance",
                           "capability", "gap", "transition", "fleet"],
        "stated_aim": "Extend Collins-class service life to avoid a "
                      "submarine capability gap during transition to a "
                      "future fleet.",
        "constraint": "Boats entered service 1996-2003 with a 28-year "
                      "design life; without extension, withdrawal was "
                      "scheduled 2026-2036.",
        "outcome": "ANAO found planning/implementation partly effective, "
                   "with delays accumulated and capability risks remaining "
                   "as at May 2026.",
        "disanalogies": ["Ageing-fleet sustainment, not new production.",
                         "Transition depends on a separate future-fleet "
                         "programme."],
        "lesson": "Availability during transition is a queueing problem: "
                  "dock capacity and certification clocks, not hull count, "
                  "set how many boats are usable.",
        "quantitative_pattern": "available = fleet - in_dock - in_maintenance; "
                                "certification expiry vs dock slot",
    },
    {
        "id": "S-SIMULTANEITY",
        "title": "Synthetic: two-theatre commitment, one-theatre support",
        "provenance": "synthetic_illustrative",
        "verification_status": "not_a_real_event",
        "source": None,
        "finding_types": ["scope_vs_breadth"],
        "mechanism_tags": ["allies", "regions", "simultaneous", "support",
                           "prioritise", "theatre"],
        "stated_aim": "Illustrative: deter in every region, including "
                      "simultaneous crises.",
        "constraint": "Illustrative: support to secondary regions is "
                      "explicitly limited; primary effort is elsewhere.",
        "outcome": "Illustrative outcome only (not a real event): the "
                   "secondary-region plan depends on allied capacity that "
                   "the document never quantifies.",
        "disanalogies": ["Invented; no country, date or outcome is real."],
        "lesson": "Ask for allied capacity numbers and a simultaneity "
                  "assumption; breadth minus stated support is the gap.",
        "quantitative_pattern": "required_force(regions, simultaneous) "
                                "vs own + allied available force",
    },
    {
        "id": "S-WORKFORCE",
        "title": "Synthetic: specialist workforce target vs training pipeline",
        "provenance": "synthetic_illustrative",
        "verification_status": "not_a_real_event",
        "source": None,
        "finding_types": ["quantitative_infeasibility",
                          "timeline_vs_capability", "target_vs_mechanism"],
        "mechanism_tags": ["workforce", "training", "pipeline", "attrition",
                           "engineers", "skills"],
        "stated_aim": "Illustrative: double specialist headcount in 3 years.",
        "constraint": "Illustrative: training takes 2 years and annual "
                      "attrition is 10%.",
        "outcome": "Illustrative outcome only (not a real event): even "
                   "unlimited intake cannot deliver trained staff before "
                   "the lag elapses.",
        "disanalogies": ["Invented numbers; real pipelines differ."],
        "lesson": "Model intake, lag and attrition together; headcount "
                  "targets without a pipeline are wishes.",
        "quantitative_pattern": "workforce_pipeline() in feasibility.py",
    },
    {
        "id": "S-BUDGET",
        "title": "Synthetic: programme shares exceed the budget envelope",
        "provenance": "synthetic_illustrative",
        "verification_status": "not_a_real_event",
        "source": None,
        "finding_types": ["quantitative_infeasibility", "scope_vs_breadth"],
        "mechanism_tags": ["budget", "funding", "spending", "share", "gdp"],
        "stated_aim": "Illustrative: fund every priority programme in full.",
        "constraint": "Illustrative: stated shares sum to more than the "
                      "stated envelope.",
        "outcome": "Illustrative outcome only (not a real event): at least "
                   "one programme must slip, shrink or be re-funded.",
        "disanalogies": ["Invented; envelopes can be revised politically."],
        "lesson": "Sum the shares before debating strategy; arithmetic "
                  "first, rhetoric second.",
        "quantitative_pattern": "budget_share() in feasibility.py",
    },
    {
        "id": "S-DEPENDENCY",
        "title": "Synthetic: independence aim, single-source input",
        "provenance": "synthetic_illustrative",
        "verification_status": "not_a_real_event",
        "source": None,
        "finding_types": ["dependency", "target_vs_mechanism"],
        "mechanism_tags": ["dependency", "imported", "supplier", "domestic",
                           "independence", "supply"],
        "stated_aim": "Illustrative: sovereign production of a critical "
                      "system.",
        "constraint": "Illustrative: one imported component has a single "
                      "qualified supplier.",
        "outcome": "Illustrative outcome only (not a real event): output "
                   "is capped by that supplier whatever domestic assembly "
                   "capacity is built.",
        "disanalogies": ["Invented; stockpiles/second sources may exist "
                         "but must be evidenced, not assumed."],
        "lesson": "Trace the bill of materials to the single-source item; "
                  "that item is the real ceiling.",
        "quantitative_pattern": "production_ceiling() bottleneck stage",
    },
    {
        "id": "S-LEADTIME",
        "title": "Synthetic: capability promised before its longest lead time",
        "provenance": "synthetic_illustrative",
        "verification_status": "not_a_real_event",
        "source": None,
        "finding_types": ["timeline_vs_capability"],
        "mechanism_tags": ["timeline", "deadline", "lead", "schedule",
                           "delivery"],
        "stated_aim": "Illustrative: operational capability in 18 months.",
        "constraint": "Illustrative: one subsystem has a 30-month lead "
                      "time and trials follow delivery.",
        "outcome": "Illustrative outcome only (not a real event): the "
                   "critical path already exceeds the promise.",
        "disanalogies": ["Invented durations; expediting may be possible "
                         "at cost."],
        "lesson": "Sum the critical path, not the average task; slack is "
                  "deadline minus longest chain.",
        "quantitative_pattern": "critical_path() in feasibility.py",
    },
]

_REQUIRED = {"id", "title", "provenance", "verification_status", "source",
             "finding_types", "mechanism_tags", "stated_aim", "constraint",
             "outcome", "disanalogies", "lesson", "quantitative_pattern"}


def validate_cases(cases=CASES):
    """Schema + provenance labelling checks. Raises ValueError on breach."""
    seen = set()
    for c in cases:
        missing = _REQUIRED - set(c)
        if missing:
            raise ValueError(f"{c.get('id')}: missing {sorted(missing)}")
        if c["id"] in seen:
            raise ValueError(f"duplicate case id {c['id']}")
        seen.add(c["id"])
        if c["provenance"] == "historical_sourced":
            src = c["source"] or {}
            if not src.get("url", "").startswith("https://") \
                    or not src.get("name") or not src.get("checked"):
                raise ValueError(f"{c['id']}: historical case needs named "
                                 "source, https URL and checked date")
        elif c["provenance"] == "synthetic_illustrative":
            if c["source"] is not None:
                raise ValueError(f"{c['id']}: synthetic case must not "
                                 "carry a source (it is not evidence)")
            if "not a real event" not in c["outcome"].lower():
                raise ValueError(f"{c['id']}: synthetic outcome must be "
                                 "labelled not a real event")
        else:
            raise ValueError(f"{c['id']}: unknown provenance "
                             f"{c['provenance']!r}")
    return True


def search_precedents(finding_types=(), text="", limit=3,
                      include_synthetic=True):
    """Rank cases by finding-type overlap + mechanism-tag hits in text.

    Every result carries its provenance and a ``use`` instruction so a
    synthetic illustration can never be mistaken for evidence.
    """
    validate_cases()
    words = set(re.findall(r"[a-z]+", (text or "").lower()))
    scored = []
    for c in CASES:
        if c["provenance"] == "synthetic_illustrative" and not include_synthetic:
            continue
        type_hits = sorted(set(finding_types) & set(c["finding_types"]))
        tag_hits = sorted(set(c["mechanism_tags"]) & words)
        score = 3 * len(type_hits) + len(tag_hits)
        if score:
            scored.append((score, c, type_hits, tag_hits))
    scored.sort(key=lambda t: (-t[0], t[1]["id"]))
    out = []
    for score, c, type_hits, tag_hits in scored[:limit]:
        out.append({**c, "match_score": score,
                    "matched_types": type_hits, "matched_tags": tag_hits,
                    "use": ("analogy only; check disanalogies before citing"
                            if c["provenance"] == "historical_sourced"
                            else "mechanism illustration only; NOT evidence, "
                                 "never quote as a real event")})
    return out
