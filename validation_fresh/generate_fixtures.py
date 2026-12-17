#!/usr/bin/env python3
"""Deterministic generator for the FRESH offline labelled validation set.

Seed 1357911. Writes fixtures.json next to this script. No model calls.
Design, eligibility, novelty and run-once rules: see PROTOCOL.md
(pre-registered and hashed before this generator was written or run).
IR2023 is not read or used anywhere here. The old validation/fixtures.json
is read ONLY to build the verbatim-repeat exclusion set required by the
protocol. This generator calls no classify/extract/pair/verify function:
only chunking, sentence splitting and normalisation for eligibility.
"""
import hashlib
import json
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from horizonseed_engine.ingestion import Document, chunk_document
from horizonseed_engine.registries import normalise, normalised_length
from horizonseed_engine.extraction import split_sentences

SEED = 1357911
L_MAX = 500
CHUNK_SIZE, CHUNK_OVERLAP = 4000, 800
HERE = os.path.dirname(os.path.abspath(__file__))
NDS_PATH = os.path.join(HERE, "..", "data", "nds_canonical_text.txt")
OLD_FIXTURES_PATH = os.path.join(HERE, "..", "validation", "fixtures.json")

ORGS = ["The Ministry", "The Agency", "The Joint Command",
        "The Infrastructure Board", "The National Authority",
        "The Defence Secretariat"]

# Topic strata. In-vocabulary phrases name subject areas inside the engine's
# specific-topic vocabulary, in fresh sentence structures. Novel phrases name
# subject areas outside that vocabulary. Stratum is a design label only;
# whether any given sentence carries a topic keyword is part of what is
# measured, not asserted here.
IN_VOCAB_PHRASES = {
    "semiconductors": ["advanced semiconductor fabrication",
                       "domestic chip packaging",
                       "semiconductor wafer output",
                       "logic chip production"],
    "energy": ["grid-scale energy storage", "electricity generation",
               "energy transmission capacity", "power generation reserves"],
    "workforce": ["specialist workforce recruitment",
                  "engineering workforce training",
                  "skilled workforce retention",
                  "technical workforce pipelines"],
    "supply_chain": ["critical supply chain resilience",
                     "supply chain diversification",
                     "component supply chain depth",
                     "supply chain mapping"],
    "procurement": ["defence procurement reform", "procurement contracting",
                    "equipment procurement pipelines",
                    "procurement approval timelines"],
}
NOVEL_PHRASES = {
    "shipbuilding": ["naval hull construction", "submarine refit throughput",
                     "shipyard dry-dock availability"],
    "munitions": ["artillery shell stockpiles",
                  "precision munitions reserves",
                  "propellant production lines"],
    "space_launch": ["satellite launch cadence",
                     "orbital launch vehicle assembly",
                     "spaceport range availability"],
    "housing": ["military family housing", "barracks accommodation standards",
                "service housing maintenance"],
    "water": ["reservoir storage capacity", "water treatment throughput",
              "drought reserve planning"],
    "rail_freight": ["rail freight corridors",
                     "locomotive maintenance depots",
                     "freight wagon availability"],
    "cyber_operations": ["cyber operations teams",
                         "defensive cyber monitoring",
                         "network incident response"],
    "medical_logistics": ["field hospital capacity",
                          "medical evacuation fleets",
                          "blood supply logistics"],
}
ALL_PHRASES = {**IN_VOCAB_PHRASES, **NOVEL_PHRASES}


def cap(s):
    return s[0].upper() + s[1:]


def phrase_for(rng, topic):
    return rng.choice(ALL_PHRASES[topic])


# --- planted pair templates -------------------------------------------------
# Each returns (sentence_a, sentence_b, intended_kind_a, intended_kind_b).
# Variants deliberately mix documented cue vocabulary with natural synonyms;
# intended kinds are design labels, classifier agreement is measured, never
# asserted in the generator.

def plant_numeric(rng, topic):
    p, org = phrase_for(rng, topic), rng.choice(ORGS)
    unit = rng.choice(["units per year", "percent", "GW", "MW",
                       "million tonnes", "billion"])
    hi, lo = rng.choice([(80, 35), (95, 40), (120, 50), (60, 25), (150, 70)])
    if unit == "percent":
        hi, lo = rng.choice([(90, 55), (85, 50), (95, 60)])
    yr = rng.choice([2028, 2029, 2030, 2031])
    v = rng.randrange(4)
    if v == 0:
        return (f"Ministers have set a goal of {hi} {unit} for {p} by {yr}, "
                f"describing it as the minimum credible scale.",
                f"Auditors note that {p} is capped at {lo} {unit} under "
                f"current licences and staffing.",
                "target", "constraint")
    if v == 1:
        return (f"By {yr}, {org.lower()} intends {p} to reach {hi} {unit}, "
                f"a figure repeated in every planning round.",
                f"Existing arrangements limit {p} to {lo} {unit}, and no "
                f"expansion has been approved.",
                "target", "constraint")
    if v == 2:
        return (f"{org} aims to lift {p} to {hi} {unit} before {yr}.",
                f"The present ceiling for {p} is {lo} {unit}, set by "
                f"infrastructure that predates the current plan.",
                "target", "constraint")
    return (f"Planning documents commit {org.lower()} to {hi} {unit} of "
            f"{p} by {yr}.",
            f"{cap(p)} cannot exceed {lo} {unit} until replacement "
            f"facilities enter service.",
            "commitment", "constraint")


def plant_dependency(rng, topic):
    p, org = phrase_for(rng, topic), rng.choice(ORGS)
    yr = rng.choice([2028, 2029, 2030, 2031])
    v = rng.randrange(4)
    if v == 0:
        return (f"The long-term ambition is a sovereign, domestic base for "
                f"{p}, free of overseas chokepoints by {yr}.",
                f"Today {p} depends on imported components, and no "
                f"qualified domestic substitute exists.",
                "target", "constraint")
    if v == 1:
        return (f"{org} will end reliance on foreign suppliers for {p} and "
                f"build a domestic alternative this decade.",
                f"Nearly every critical input for {p} is imported, and "
                f"suppliers abroad can halt deliveries at short notice.",
                "instrument", "constraint")
    if v == 2:
        return (f"Self-sufficiency in {p} is the stated goal for {yr}, "
                f"whatever the transitional cost.",
                f"Provision of {p} remains limited by dependence on "
                f"external vendors for spares and tooling.",
                "target", "constraint")
    return (f"{org} pledges a domestic {p} capability that no external "
            f"supplier can switch off.",
            f"The current {p} arrangement is dependent on foreign "
            f"suppliers and cannot be replaced before {yr + 3}.",
            "commitment", "constraint")


def plant_instrument(rng, topic):
    p, org = phrase_for(rng, topic), rng.choice(ORGS)
    yr = rng.choice([2028, 2029, 2030])
    v = rng.randrange(4)
    if v == 0:
        return (f"A dedicated fund will finance expansion of {p} across "
                f"three regional sites.",
                f"Expansion of {p} is throttled by a shortage of certified "
                f"specialists, with waiting lists stretching beyond {yr}.",
                "instrument", "constraint")
    if v == 1:
        return (f"{org} has approved grants to modernise {p} and shorten "
                f"delivery queues.",
                f"Delivery queues for {p} are rationed because test "
                f"facilities cannot handle more than a fraction of demand.",
                "instrument", "constraint")
    if v == 2:
        return (f"New procurement contracts will expand {p} under a "
                f"multi-year framework agreement.",
                f"The workforce behind {p} is insufficient for even the "
                f"current workload, let alone expansion.",
                "instrument", "constraint")
    return (f"The strategy establishes a joint programme office to "
            f"accelerate {p}.",
            f"Progress on {p} is bottlenecked by a single ageing facility "
            f"that cannot be duplicated quickly.",
            "instrument", "constraint")


def plant_commitment(rng, topic):
    p, org = phrase_for(rng, topic), rng.choice(ORGS)
    v = rng.randrange(4)
    if v == 0:
        return (f"{org} will maintain {p} as a national priority for the "
                f"next decade.",
                f"{org} will not maintain {p} beyond the current contract "
                f"and will let the capability lapse.",
                "commitment", "commitment")
    if v == 1:
        return (f"We shall protect {p} from budget raids, whatever "
                f"pressures emerge elsewhere.",
                f"We shall not protect {p} when savings are required; it "
                f"is first in line for cuts.",
                "commitment", "commitment")
    if v == 2:
        return (f"{org} pledges to keep {p} under domestic control "
                f"permanently.",
                f"{org} must not keep {p} under domestic control and "
                f"should transfer it to foreign suppliers.",
                "commitment", "commitment")
    return (f"Ministers commit to sustaining {p} through the next "
            f"spending review.",
            f"Ministers will not sustain {p} through the next spending "
            f"review, officials confirmed.",
            "commitment", "commitment")


def plant_timeline(rng, topic):
    p, org = phrase_for(rng, topic), rng.choice(ORGS)
    yr = rng.choice([2028, 2029, 2030])
    v = rng.randrange(4)
    if v == 0:
        return (f"The goal is full readiness in {p} by {yr}.",
                f"Readiness in {p} cannot be achieved before {yr + 4} "
                f"because training pipelines are too narrow.",
                "target", "constraint")
    if v == 1:
        return (f"{org} aims to complete the {p} upgrade by {yr}.",
                f"The {p} upgrade is capped by facility availability and "
                f"cannot finish before {yr + 3}.",
                "target", "constraint")
    if v == 2:
        return (f"By {yr}, {p} should reach the standard set out in the "
                f"review.",
                f"Specialist shortages mean {p} will remain below standard "
                f"until at least {yr + 5}.",
                "target", "constraint")
    return (f"The ambition is operational {p} within "
            f"{rng.choice([2, 3])} years.",
            f"Operational {p} is unavailable until {yr + 3} at the "
            f"earliest, given current build rates.",
            "target", "constraint")


def plant_commitment_constraint(rng, topic):
    p, org = phrase_for(rng, topic), rng.choice(ORGS)
    v = rng.randrange(4)
    if v == 0:
        return (f"{org} will guarantee continuity of {p} for every region.",
                f"Continuity of {p} cannot be guaranteed while a single "
                f"site handles all demand.",
                "commitment", "constraint")
    if v == 1:
        return (f"We must ensure {p} never falls below the minimum "
                f"service level.",
                f"{cap(p)} is limited to a single provider, and service "
                f"levels already breach the minimum.",
                "commitment", "constraint")
    if v == 2:
        return (f"{org} pledges uninterrupted {p} throughout the "
                f"transition.",
                f"Interruptions to {p} are unavoidable this winter because "
                f"reserves are insufficient.",
                "commitment", "constraint")
    return (f"The government shall uphold standards for {p} without "
            f"exception.",
            f"Standards for {p} cannot be upheld with the present "
            f"staffing model, inspectors warn.",
            "commitment", "constraint")


PLANT_TYPES = {
    "numeric_quantitative": plant_numeric,
    "dependency": plant_dependency,
    "instrument_vs_constraint": plant_instrument,
    "commitment_vs_commitment": plant_commitment,
    "target_vs_constraint_timeline": plant_timeline,
    "commitment_vs_constraint": plant_commitment_constraint,
}


# --- control (hard-negative) pairs ------------------------------------------

def control_pair(rng, ctype, topic):
    p, org = phrase_for(rng, topic), rng.choice(ORGS)
    yr = rng.choice([2028, 2029, 2030])
    if ctype == "compatible_numeric":
        unit = rng.choice(["units per year", "percent", "MW"])
        lo, hi = (40, 90) if unit != "percent" else (45, 80)
        if rng.randrange(2):
            return (f"Ministers have set a goal of {lo} {unit} for {p} by "
                    f"{yr}, well inside present headroom.",
                    f"Auditors note that {p} is capped at {hi} {unit} "
                    f"under current licences and staffing.",
                    "target", "constraint")
        return (f"{org} aims to lift {p} to {lo} {unit} before {yr}.",
                f"{cap(p)} cannot exceed {hi} {unit} until replacement "
                f"facilities enter service.",
                "target", "constraint")
    if ctype == "feasible_timeline":
        return (f"The goal is full readiness in {p} by {yr + 4}.",
                f"Current limits on {p} cannot be lifted before {yr}, "
                f"after which capacity expands rapidly.",
                "target", "constraint")
    if ctype == "aligned_instrument_target":
        return (f"A dedicated fund will finance expansion of {p} across "
                f"three regional sites.",
                f"The goal is full readiness in {p} by {yr + 2}.",
                "instrument", "target")
    if ctype == "historical_constraint_resolved":
        return (f"Five years ago a shortage of specialists left {p} unable "
                f"to meet demand; that shortfall has since closed.",
                f"{org} will maintain {p} at the recovered level for the "
                f"next decade.",
                "context", "commitment")
    if ctype == "agreeing_commitments":
        return (f"{org} will maintain {p} as a national priority for the "
                f"next decade.",
                f"We shall protect {p} from budget raids, whatever "
                f"pressures emerge elsewhere.",
                "commitment", "commitment")
    if ctype == "unrelated_topic_pair":
        others = [t for t in NOVEL_PHRASES if t != topic]
        q = phrase_for(rng, rng.choice(others))
        return (f"The goal is full readiness in {p} by {yr}.",
                f"{cap(q)} cannot expand this year because its single "
                f"site is already saturated.",
                "target", "constraint")
    raise ValueError(ctype)


CONTROL_TYPES = ["compatible_numeric", "feasible_timeline",
                 "aligned_instrument_target",
                 "historical_constraint_resolved", "agreeing_commitments",
                 "unrelated_topic_pair"]


# --- distractors: six fixed roles, topics outside the document's pairs ------

def distractors(rng, exclude_topics):
    pool = [t for t in ALL_PHRASES if t not in exclude_topics]
    rng.shuffle(pool)
    p = [phrase_for(rng, t) for t in pool[:6]]
    org = rng.choice(ORGS)
    return [
        ("historical_context",
         f"In the past, ministers deferred decisions on {p[0]} and allowed "
         f"backlogs to accumulate quietly."),
        ("third_party_capability",
         f"Allied facilities could absorb more {p[1]} work if contracts "
         f"were placed early enough."),
        ("unrelated_constraint",
         f"{cap(p[2])} faces a shortage of experienced staff and cannot "
         f"expand this year."),
        ("aligned_instrument",
         f"{org} will invest in a programme to refresh {p[3]} facilities "
         f"over the coming decade."),
        ("assumption",
         f"Planners expect demand for {p[4]} to grow steadily and "
         f"forecast no abrupt change in requirements."),
        ("context_statistic",
         f"Spending on {p[5]} accounted for a modest share of the budget "
         f"last year, auditors reported."),
    ]


# --- background --------------------------------------------------------------
REGIONS = ["the northern approaches", "the eastern flank", "the southern "
           "sea lanes", "the high north", "the western approaches",
           "the island chain", "the continental interior"]
SYNTHETIC_TEMPLATES = [
    "Readiness in {r} depends on dispersal, repair speed and stocks held close to the point of need.",
    "{org} will publish a revised basing plan for {r} before the end of {y}.",
    "Joint exercises in {r} rehearsed reinforcement under degraded communications and poor weather.",
    "Commanders must weigh immediate presence against the cost of sustaining it through {y}.",
    "The review emphasises spare parts depth, contractor support and honest readiness reporting.",
    "Partners in {r} asked for clearer consultation before any change to posture or deployments.",
    "Visible presence in {r} reassures partners and complicates adversary calculations in a crisis.",
    "{org} will improve fuel storage and runway repair at two airfields serving {r}.",
    "Intelligence sharing with partners in {r} supports a common picture of maritime activity.",
    "Stockpiles must cover the opening phase of a crisis without assuming rapid resupply in {y}.",
    "Satellite navigation and timing underpin precision effects across every domain of operations.",
    "Units will practise operating when satellite links are jammed and headquarters are dispersed.",
    "Access arrangements in {r} rest on years of diplomatic groundwork and local consent.",
    "Maintenance backlogs are tracked monthly, with cannibalisation of airframes reported openly.",
    "{org} aims to shorten approval chains without weakening safety or legal review.",
    "Homeland resilience requires layered sensing and rehearsed civil-military coordination.",
    "Partners in {r} are investing in coastal surveillance and resilient communications.",
    "Adaptation speed matters as much as mass when threats change faster than procurement cycles.",
    "{org} will expand prepositioned equipment sets at locations supporting {r}.",
    "Training pipelines must produce enough crews for platforms entering service before {y}.",
    "Logistics planning assumes damaged ports, contested airspace and intermittent satellite coverage.",
    "The strategy directs commanders to prioritise consequential threats over lesser risks.",
    "Reserve forces provide depth for mobilisation and homeland response after {y}.",
    "Commanders in {r} will rehearse reinforcement under realistic political constraints.",
    "Medical support planning covers casualty evacuation chains from {r} to home hospitals.",
    "Cyber teams will test incident response with civilian infrastructure operators in {y}.",
    "The estate programme consolidates ageing sites and releases land for housing near {r}.",
    "Recruitment advertising will focus on technical trades where vacancies persist longest.",
    "Environmental compliance at training areas in {r} is audited annually by civilian inspectors.",
    "Procurement officials must record why urgency justified any contract awarded without competition.",
]


def synthetic_background(rng, count):
    pool = []
    for t in SYNTHETIC_TEMPLATES:
        for r in REGIONS:
            for y in (2027, 2028, 2029, 2030):
                for org in ORGS:
                    pool.append(t.format(r=r, y=y, org=org))
    rng.shuffle(pool)
    seen, out = set(), []
    for s in pool:
        if s not in seen:
            seen.add(s)
            out.append(s)
        if len(out) >= count:
            return out
    raise RuntimeError("synthetic background pool exhausted")


def nds_sentences(exclude_texts):
    text = open(NDS_PATH, encoding="utf-8").read()
    out, seen = [], set()
    for s in split_sentences(text):
        if not (40 <= len(s) <= 300):
            continue
        if "UNCLASSIFIED" in s or "KKK" in s or len(s.split()) < 8:
            continue
        if not (s[0].isupper() or s[0].isdigit()):
            continue
        if sum(c.isalpha() for c in s) < 0.6 * len(s):
            continue
        if s in seen or normalise(s) in exclude_texts:
            continue
        seen.add(s)
        out.append(s)
    return text, out


def old_exclusion_set():
    """Normalised old authored sentences + old classification pool texts.
    Read only for the protocol's verbatim-repeat novelty check."""
    old = json.load(open(OLD_FIXTURES_PATH, encoding="utf-8"))
    authored, pool_texts = set(), set()
    for d in old["documents"]:
        authored.add(normalise(d["pair"]["a"]["quote"]))
        authored.add(normalise(d["pair"]["b"]["quote"]))
        for dist in d["distractors"]:
            authored.add(normalise(dist["quote"]))
    for item in old["classification_pool"]:
        pool_texts.add(normalise(item["text"]))
    return authored, pool_texts


# Authored synthetic classification sentences, fresh domains (design kind in
# comment groups; authoritative hand labels live in
# classification_labels.json, written by applying PROTOCOL.md labelling
# rules before the single evaluation run).
SYNTHETIC_CLASSIFICATION = [
    # constraint by design
    "Reservoir storage leaves the city with six weeks of water if the rains fail again.",
    "Hospital wards are capped at eighty percent occupancy while nursing vacancies persist.",
    "There is a shortage of air traffic controllers at every major airport in the region.",
    "Rural clinics cannot recruit midwives, and two maternity units have already closed.",
    "Ferry capacity is limited to three crossings a day until the harbour is dredged.",
    "Class sizes are constrained by a lack of qualified physics teachers in secondary schools.",
    # target by design
    "The goal is ninety percent vaccination coverage among infants by 2028.",
    "Ministers aim to halve rough sleeping within five years.",
    "The ambition is a rail link to the airport before the next election.",
    "By 2030 the target is carbon-neutral heating in every public building.",
    "The objective is full fibre coverage for rural households this decade.",
    "Our aim is to reach a million apprenticeship starts over the parliament.",
    # instrument by design
    "A revolving loan fund will finance insulation upgrades in social housing.",
    "The council will build three new primary schools on the northern estate.",
    "Grants will support farmers who restore hedgerows and wetlands.",
    "Officials established a delivery unit to coordinate the hospital rebuild.",
    "A subsidy for heat pumps begins next spring for low-income households.",
    "The agency procures satellite imagery for flood mapping each season.",
    # commitment by design
    "We will not abandon coastal communities facing erosion.",
    "The government pledges to keep the national parks open to everyone.",
    "Ministers must answer for failures in the water industry.",
    "We shall defend the independence of the courts.",
    "The mayor commits to weekly collections whatever the budget pressures.",
    "We will stand behind small businesses through the transition.",
    # assumption by design
    "Economists expect house prices to flatten as borrowing costs ease.",
    "The forecast projects rainfall twenty percent above average this winter.",
    "Officials anticipate demand for passports will surge before summer.",
    "The model assumes traffic grows two percent a year on the ring road.",
    "Analysts project that offshore wind costs will keep falling.",
    "Planners expect the population of the capital to pass ten million by 2035.",
    # context by design
    "The cathedral has stood above the river for eight centuries.",
    "In the past, the port handled most of the region's grain exports.",
    "Neighbouring countries operate larger ferry fleets than our own.",
    "The report describes how the railway transformed market towns in the nineteenth century.",
    "Tourism accounts for a tenth of employment in the coastal counties.",
    "Earlier governments encouraged councils to sell housing stock and bank the receipts.",
]


def assemble(rng, background, specials):
    """specials: list of (target_offset, role, sentence). Background
    sentences are consumed in order, skipping duplicates of specials or of
    earlier sentences."""
    specials = sorted(specials)
    used = {s for _, _, s in specials}
    items, length, bg = [], 0, iter(background)
    doc_target = specials[-1][0] + rng.randint(1100, 1500)

    def next_bg():
        for s in bg:
            if s not in used:
                used.add(s)
                return s
        raise RuntimeError("background exhausted")

    for target, role, sentence in specials:
        while length < target:
            s = next_bg()
            items.append(s)
            length += len(s) + 1
        items.append(sentence)
        length += len(sentence) + 1
    while length < doc_target:
        s = next_bg()
        items.append(s)
        length += len(s) + 1
    parts = []
    for i, s in enumerate(items):
        parts.append(s)
        parts.append("\n\n" if (i + 1) % 6 == 0 else " ")
    return "".join(parts).strip()


def check_sentence(doc_text, quote, chunks, old_authored):
    """Pre-registered eligibility: length, unique occurrence, sentence
    boundary recovery, containment in >=1 chunk, novelty vs old set."""
    assert 40 <= normalised_length(quote) <= L_MAX, quote
    assert normalise(doc_text).count(normalise(quote)) == 1, quote
    assert quote in split_sentences(doc_text), quote
    assert normalise(quote) not in old_authored, quote
    start = doc_text.index(quote)
    end = start + len(quote)
    containing = [c["id"] for c in chunks
                  if c["start"] <= start and end <= c["end"]]
    assert containing, quote
    return {"quote": quote, "start": start, "end": end,
            "chunk_ids": containing,
            "normalised_length": normalised_length(quote)}


def build_document(rng, doc_id, background_stratum, kind, pair_specs,
                   nds_pool, old_authored):
    """pair_specs: list of dicts with pair_type, topic, topic_stratum,
    sentence_a/b, intended kinds. One spec for controls and single-pair
    planted docs; two or three for multi-pair planted docs."""
    early_offsets = [700, 1400, 2100]
    late_offsets = [6500, 7100, 7700]
    specials = []
    for i, spec in enumerate(pair_specs):
        specials.append((early_offsets[i] + rng.randint(-150, 150),
                         f"pair{i}_a", spec["sentence_a"]))
        specials.append((late_offsets[i] + rng.randint(-150, 150),
                         f"pair{i}_b", spec["sentence_b"]))
    exclude = {spec["topic"] for spec in pair_specs}
    ds = distractors(rng, exclude)
    for (role, s), t in zip(ds, [350, 2800, 3600, 4400, 5200, 5900]):
        specials.append((t + rng.randint(-200, 200),
                         f"distractor:{role}", s))
    if background_stratum == "synthetic":
        background = synthetic_background(rng, 110)
    else:
        background = [s for s in rng.sample(nds_pool, 110)
                      if 70 <= len(s) <= 300]
    text = assemble(rng, background, specials)
    assert 7000 <= len(text) <= 13000, (doc_id, len(text))
    doc = Document(doc_id, doc_id, "fixtures.json", "1", text,
                   hashlib.sha256(text.encode()).hexdigest(), len(text), [])
    chunks = chunk_document(doc, size=CHUNK_SIZE, overlap=CHUNK_OVERLAP)
    pairs = []
    for i, spec in enumerate(pair_specs):
        pa = check_sentence(text, spec["sentence_a"], chunks, old_authored)
        pb = check_sentence(text, spec["sentence_b"], chunks, old_authored)
        assert not (set(pa["chunk_ids"]) & set(pb["chunk_ids"])), \
            f"{doc_id} pair{i} shares a chunk {pa['chunk_ids']} {pb['chunk_ids']}"
        pa["intended_kind"], pb["intended_kind"] = spec["kinds"]
        pairs.append({
            "pair_id": f"{doc_id}-p{i + 1}",
            "pair_type": spec["pair_type"], "topic": spec["topic"],
            "topic_stratum": spec["topic_stratum"],
            "expected": "candidate" if kind == "planted"
                        else "no_verified_candidate",
            "a": pa, "b": pb})
    distractor_records = []
    for role, s in ds:
        rec = check_sentence(text, s, chunks, old_authored)
        rec["role"] = role
        distractor_records.append(rec)
    return {
        "doc_id": doc_id, "background_stratum": background_stratum,
        "kind": kind, "text": text, "sha256": doc.sha256,
        "chars": len(text), "pairs": pairs,
        "distractors": distractor_records,
    }


def build_fixtures(seed=SEED):
    rng = random.Random(seed)
    old_authored, old_pool_texts = old_exclusion_set()
    nds_text, nds_pool = nds_sentences(old_pool_texts)

    # 48 planted pair specs: 6 types x 8 (4 in-vocabulary topic, 4 novel).
    specs = []
    in_vocab = list(IN_VOCAB_PHRASES)
    novel = list(NOVEL_PHRASES)
    for ti, (pair_type, fn) in enumerate(PLANT_TYPES.items()):
        for j in range(8):
            if j < 4:
                topic, stratum = in_vocab[(ti + j) % len(in_vocab)], "in_vocab"
            else:
                topic, stratum = novel[(ti + j) % len(novel)], "novel"
            a, b, ka, kb = fn(rng, topic)
            specs.append({"pair_type": pair_type, "topic": topic,
                          "topic_stratum": stratum, "sentence_a": a,
                          "sentence_b": b, "kinds": (ka, kb), "j": j})
    # Interleave by (j, type) so multi-pair documents mix types/strata.
    specs.sort(key=lambda s: (s["j"], s["pair_type"]))
    for s in specs:
        del s["j"]
    assert len(specs) == 48
    # Duplicate authored sentences across the fresh set would make planted
    # quote-pair identity ambiguous across documents; forbid them outright.
    authored = [s["sentence_a"] for s in specs] + \
               [s["sentence_b"] for s in specs]
    assert len({normalise(s) for s in authored}) == len(authored), \
        "duplicate fresh planted sentence"

    documents = []
    # 20 single-pair, 8 double-pair, 4 triple-pair planted documents;
    # background stratum alternates synthetic / real_nds.
    groups = [[s] for s in specs[:20]] + \
             [specs[i:i + 2] for i in range(20, 36, 2)] + \
             [specs[i:i + 3] for i in range(36, 48, 3)]
    assert len(groups) == 32
    for i, group in enumerate(groups):
        stratum = "synthetic" if i % 2 == 0 else "real_nds"
        documents.append(build_document(
            rng, f"fresh-planted-{i + 1:02d}", stratum, "planted", group,
            nds_pool, old_authored))

    # 12 controls: 6 types x 2 (one synthetic, one real background each).
    for j, ctype in enumerate(CONTROL_TYPES):
        for k, stratum in enumerate(["synthetic", "real_nds"]):
            if (j + k) % 2 == 0:
                topic = in_vocab[(j + k) % len(in_vocab)]
                tstratum = "in_vocab"
            else:
                topic = novel[(j + k) % len(novel)]
                tstratum = "novel"
            a, b, ka, kb = control_pair(rng, ctype, topic)
            spec = {"pair_type": ctype, "topic": topic,
                    "topic_stratum": tstratum, "sentence_a": a,
                    "sentence_b": b, "kinds": (ka, kb)}
            documents.append(build_document(
                rng, f"fresh-control-{j * 2 + k + 1:02d}", stratum,
                "control", [spec], nds_pool, old_authored))

    # Classification pool: 36 real NDS (seeded, old pool excluded) +
    # 36 authored synthetic in fresh domains.
    for s in SYNTHETIC_CLASSIFICATION:
        assert normalise(s) not in old_authored, s
        assert normalise(s) not in old_pool_texts, s
    real_pool = rng.sample(nds_pool, 36)
    pool = [{"id": f"fresh-cls-real-{i + 1:02d}", "source": "real_nds",
             "text": s, "nds_offset": nds_text.find(s)}
            for i, s in enumerate(real_pool)]
    pool += [{"id": f"fresh-cls-synth-{i + 1:02d}", "source": "synthetic",
              "text": s}
             for i, s in enumerate(SYNTHETIC_CLASSIFICATION)]
    return {
        "schema_version": 1, "seed": seed, "l_max": L_MAX,
        "chunk": {"size": CHUNK_SIZE, "overlap": CHUNK_OVERLAP},
        "eligibility": {
            "normalised_length_min": 40, "normalised_length_max": L_MAX,
            "unique_normalised_occurrence_in_doc": True,
            "sentence_boundary_recovered_by_split_sentences": True,
            "contained_in_at_least_one_chunk": True,
            "pair_members_share_no_chunk": True,
            "doc_chars_min": 7000, "doc_chars_max": 13000,
            "no_verbatim_repeat_of_old_authored_sentence": True},
        "novelty_exclusion": {
            "old_fixtures_path": "validation/fixtures.json",
            "old_authored_sentences_excluded": len(old_authored),
            "old_classification_pool_texts_excluded": len(old_pool_texts)},
        "nds_source": {"path": "data/nds_canonical_text.txt",
                       "sha256": hashlib.sha256(
                           nds_text.encode()).hexdigest(),
                       "chars": len(nds_text)},
        "documents": documents,
        "classification_pool": pool,
    }


def main():
    fixtures = build_fixtures()
    out = os.path.join(HERE, "fixtures.json")
    with open(out, "w", encoding="utf-8") as f:
        f.write(json.dumps(fixtures, indent=2, sort_keys=True,
                           ensure_ascii=False) + "\n")
    planted = [d for d in fixtures["documents"] if d["kind"] == "planted"]
    print(f"wrote {out}: {len(fixtures['documents'])} documents "
          f"({len(planted)} planted / "
          f"{sum(len(d['pairs']) for d in planted)} planted pairs, "
          f"{len(fixtures['documents']) - len(planted)} control), "
          f"{len(fixtures['classification_pool'])} classification "
          f"sentences, sha256="
          f"{hashlib.sha256(open(out, 'rb').read()).hexdigest()}")


if __name__ == "__main__":
    main()
