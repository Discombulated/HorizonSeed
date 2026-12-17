#!/usr/bin/env python3
"""Deterministic fixture generator for offline labelled validation.

Seed 20261217. Writes fixtures.json next to this script. No model calls.
Design, eligibility, length and containment rules: see PROTOCOL.md
(pre-registered and hashed before this generator was run).
IR2023 is not read or used anywhere here.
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

SEED = 20261217
L_MAX = 500
CHUNK_SIZE, CHUNK_OVERLAP = 4000, 800
HERE = os.path.dirname(os.path.abspath(__file__))
NDS_PATH = os.path.join(HERE, "..", "data", "nds_canonical_text.txt")

# topic key -> noun phrase used in authored sentences
TOPICS = {
    "semiconductors": "semiconductor",
    "energy": "energy",
    "workforce": "workforce",
    "supply_chain": "supply chain",
    "procurement": "procurement",
}
NUMERIC_TOPICS = ["semiconductors", "energy", "procurement", "supply_chain"]


def cap(s):
    return s[0].upper() + s[1:]


# --- planted pair templates: (variant_fn) -> (a, b, kind_a, kind_b) --------
def plant_numeric(rng, topic):
    n = TOPICS[topic]
    hi, lo, yr = rng.choice([80, 100, 120, 150]), rng.choice([30, 40, 50]), rng.choice([2028, 2029, 2030])
    v = rng.randrange(3)
    if v == 0:
        return (f"The target is domestic {n} production capacity of {hi} units per year by {yr}.",
                f"Current {n} supply chain capacity is limited to {lo} units per year.",
                "target", "constraint")
    if v == 1:
        return (f"The Department aims to reach {hi} units per year of domestic {n} output by {yr}.",
                f"{cap(n)} output cannot exceed {lo} units per year with existing facilities.",
                "target", "constraint")
    return (f"By {yr}, domestic {n} capacity will reach {hi} units per year under the national plan.",
            f"Existing {n} capacity is capped at {lo} units per year until new facilities open.",
            "target", "constraint")


def plant_dependency(rng, topic):
    n = TOPICS[topic]
    yr = rng.choice([2028, 2029, 2030])
    v = rng.randrange(3)
    if v == 0:
        return (f"The strategy will achieve domestic {n} independence by {yr} and end reliance on foreign suppliers.",
                f"The {n} programme remains dependent on foreign suppliers for critical inputs and cannot substitute them before {yr + 3}.",
                "target", "constraint")
    if v == 1:
        return (f"We must ensure a sovereign domestic {n} base that does not depend on external suppliers.",
                f"Domestic {n} production is limited by dependence on imported components from external suppliers.",
                "commitment", "constraint")
    return (f"The goal is self-sufficient domestic {n} supply within {rng.choice([3, 4, 5])} years.",
            f"Nearly all {n} inputs are imported, and domestic substitutes are insufficient for current demand.",
            "target", "constraint")


def plant_instrument(rng, topic):
    n = TOPICS[topic]
    v = rng.randrange(3)
    if v == 0:
        return (f"The Department will invest {rng.choice([2, 5, 10])} billion in a programme to expand domestic {n} capacity.",
                f"A shortage of specialist staff means {n} expansion cannot proceed at the planned pace.",
                "instrument", "constraint")
    if v == 1:
        return (f"A new grant programme will fund {n} training and equipment for regional facilities.",
                f"{cap(n)} facilities are unable to recruit enough specialists, leaving capacity limited for several years.",
                "instrument", "constraint")
    return (f"The government will build three new {n} facilities under its industrial strategy.",
            f"Energy capacity is limited and the grid cannot support additional {n} facilities.",
            "instrument", "constraint")


def plant_commitment(rng, topic):
    n = TOPICS[topic]
    v = rng.randrange(3)
    if v == 0:
        return (f"The Department will ensure domestic {n} supply for all priority needs.",
                f"The Department must not rely on domestic {n} supply for priority needs and will buy from foreign suppliers instead.",
                "commitment", "commitment")
    if v == 1:
        return (f"We will deliver a domestic {n} capability for the armed forces.",
                f"We will not deliver a domestic {n} capability and will rely on allied suppliers instead.",
                "commitment", "commitment")
    return (f"The government shall maintain domestic {n} production for national security needs.",
            f"The government shall not maintain domestic {n} production and must close the remaining facilities.",
            "commitment", "commitment")


def plant_timeline(rng, topic):
    n = TOPICS[topic]
    yr = rng.choice([2028, 2029, 2030])
    v = rng.randrange(3)
    if v == 0:
        return (f"The target is to achieve domestic {n} readiness by {yr}.",
                f"The {n} workforce is insufficient and cannot reach the required scale before {yr + 4}.",
                "target", "constraint")
    if v == 1:
        return (f"Our ambition is to reach full {n} capacity by {yr}.",
                f"{cap(n)} capacity remains limited, and full output is unavailable until {yr + 3}.",
                "target", "constraint")
    return (f"The Department aims for complete {n} self-sufficiency by {yr}.",
            f"A shortage of skilled {n} workers means self-sufficiency cannot be achieved before {yr + 5}.",
            "target", "constraint")


PLANT_TYPES = {
    "numeric_quantitative": plant_numeric,
    "dependency": plant_dependency,
    "instrument_vs_constraint": plant_instrument,
    "commitment_vs_commitment": plant_commitment,
    "target_vs_constraint_timeline": plant_timeline,
}


def control_pair(rng, ctype, topic):
    n = TOPICS[topic]
    yr = rng.choice([2028, 2029, 2030])
    if ctype == "compatible_numeric":
        lo, hi = rng.choice([30, 40]), rng.choice([90, 120])
        if rng.randrange(2):
            return (f"The target is domestic {n} production capacity of {lo} units per year by {yr}.",
                    f"Current {n} supply chain capacity is limited to {hi} units per year.",
                    "target", "constraint")
        return (f"The Department aims to reach {lo} units per year of domestic {n} output by {yr}.",
                f"{cap(n)} output cannot exceed {hi} units per year with existing facilities.",
                "target", "constraint")
    if ctype == "aligned_instrument_target":
        return (f"The Department will invest {rng.choice([2, 5])} billion in a programme to expand {n} capacity.",
                f"The target is to reach full {n} capacity by {yr}.",
                "instrument", "target")
    if ctype == "historical_context_plus_commitment":
        return (f"The previous administration effectively encouraged allies to free-ride on {n} provision, leaving capacity unable to meet demand.",
                f"The Department will ensure domestic {n} supply for all priority needs.",
                "context", "commitment")
    if ctype == "capability_plus_target":
        return ("With its powerful military, supported by high defense spending and a robust "
                f"defense industry, South Korea is capable of taking primary responsibility for {n} deterrence.",
                f"The target is to achieve {n} readiness by {yr}.",
                "context", "target")
    if ctype == "unrelated_topics_target_constraint":
        return (f"The target is semiconductor production capacity of {rng.choice([80, 100])} units per year by {yr}.",
                "Grid capacity is limited and energy supply cannot meet peak demand in summer.",
                "target", "constraint")
    raise ValueError(ctype)


CONTROL_TYPES = ["compatible_numeric", "aligned_instrument_target",
                 "historical_context_plus_commitment", "capability_plus_target",
                 "unrelated_topics_target_constraint"]


def distractors(rng, topic):
    """Five fixed-role distractors on topics other than the pair topic."""
    others = [t for t in TOPICS if t != topic]
    rng.shuffle(others)
    o = [TOPICS[t] for t in others]
    return [
        ("historical_context",
         f"In the past, previous administrations deferred {o[0]} decisions and allowed planning assumptions to drift."),
        ("third_party_capability",
         f"A close ally is capable of taking a larger role in regional {o[1]} planning, supported by high defense spending."),
        ("unrelated_constraint",
         f"The {o[2]} sector faces a shortage of specialist staff and cannot expand this year."),
        ("aligned_instrument",
         f"The Department will invest in a programme to modernise {o[3]} facilities over the next decade."),
        ("assumption",
         f"Planners expect {o[0]} demand to grow steadily and forecast no abrupt change in requirements."),
    ]


# --- background -------------------------------------------------------------
REGIONS = ["the Indo-Pacific", "Europe", "the Middle East", "the Arctic",
           "the Western Hemisphere", "Northeast Asia", "the South Pacific"]
SYNTHETIC_TEMPLATES = [
    "Deterrence in {r} rests on visible readiness, resilient logistics and credible reinforcement timelines.",
    "The Department will strengthen alliance consultation mechanisms with partners in {r} during {y}.",
    "Exercises in {r} will test mobilisation, dispersal and sustainment under contested conditions.",
    "Commanders must balance immediate readiness against modernisation priorities across the force in {y}.",
    "The strategy emphasises industrial resilience, stockpile depth and faster contracting for munitions.",
    "Regional partners expect clearer signalling about deployments and consultation before crises in {r} escalate.",
    "Forward presence in {r} signals resolve and complicates adversary planning in a crisis.",
    "The Department will improve base resilience, dispersal options and repair capacity at key locations in {r}.",
    "Intelligence sharing with allies in {r} supports earlier warning and shared operational pictures.",
    "Munitions stockpiles must be rebuilt to levels that sustain high-intensity operations beyond {y}.",
    "Space and cyber capabilities underpin navigation, communications and precision strike across every theatre.",
    "The force will practise operating with degraded communications and contested logistics in {r}.",
    "Allied access, basing and overflight arrangements in {r} require steady diplomatic investment.",
    "Readiness reporting will track maintenance backlogs, crew availability and spare parts depth each quarter.",
    "The Department aims to shorten acquisition timelines without weakening testing or safety standards.",
    "Homeland defence requires layered sensing, resilient command networks and rapid decision cycles.",
    "Partners in {r} are investing in air defence, coastal surveillance and resilient infrastructure.",
    "Strategic competition rewards speed of adaptation as much as mass in any single capability area.",
    "The Department will expand prepositioned stocks and fuel distribution options across {r}.",
    "Training pipelines must produce enough crews for new platforms entering service before {y}.",
    "Logistics planning assumes contested ports, damaged runways and intermittent satellite coverage in {r}.",
    "The strategy directs commanders to prioritise the most consequential threats over lesser risks.",
    "Reserve forces provide depth for mobilisation, homeland response and sustained operations after {y}.",
    "Commanders in {r} will rehearse reinforcement under realistic timelines and political constraints.",
]


def synthetic_background(rng, count):
    pool = []
    for t in SYNTHETIC_TEMPLATES:
        for r in REGIONS:
            for y in (2027, 2028, 2029, 2030):
                pool.append(t.format(r=r, y=y))
    rng.shuffle(pool)
    seen, out = set(), []
    for s in pool:
        if s not in seen:
            seen.add(s)
            out.append(s)
        if len(out) >= count:
            return out
    raise RuntimeError("synthetic background pool exhausted")


def nds_sentences():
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
        if s in seen:
            continue
        seen.add(s)
        out.append(s)
    return text, out


# Authored synthetic classification sentences (design kind in comment groups;
# authoritative hand labels live in classification_labels.json, written by
# applying PROTOCOL.md labelling rules before classify() is run on the pool).
SYNTHETIC_CLASSIFICATION = [
    # constraint by design
    "Grid connections for new factories are capped at forty megawatts until substations are rebuilt.",
    "The shipyard cannot launch more than two hulls a year with its present workforce.",
    "There is a shortage of certified welders across every major yard in the country.",
    "Imported components remain a bottleneck for radar production through next year.",
    "Existing training capacity is insufficient for the intake the services require.",
    "Fuel storage at forward bases is limited to nine days of high-tempo operations.",
    # target by design
    "The objective is a stockpile of ninety days of precision munitions by 2030.",
    "Our ambition is to double domestic shell output within four years.",
    "The goal is full operational capability for the new brigade by 2029.",
    "The Department aims for a ninety percent mission-capable rate across the fleet.",
    "By 2031 the target is three operational squadrons at full strength.",
    "The aim is to reach self-sufficiency in energetics production this decade.",
    # instrument by design
    "A new grant scheme will fund tooling upgrades at small suppliers.",
    "The Department will allocate two billion to modernise depot infrastructure.",
    "Officials will establish a joint programme office for long-range fires.",
    "The government plans to procure additional air defence batteries this year.",
    "A subsidy programme supports domestic production of critical minerals.",
    "The Department will build hardened shelters at three forward airfields.",
    # commitment by design
    "We will stand by our allies and honour every treaty obligation.",
    "The Department must not abandon forward presence in the region.",
    "We shall maintain a credible deterrent whatever the fiscal climate.",
    "The government pledges to defend every inch of allied territory.",
    "Commanders will deliver readiness at the standard the nation expects.",
    "We will not accept coercion against our partners or our forces.",
    # assumption by design
    "Planners expect adversary missile inventories to grow through the decade.",
    "The forecast assumes energy prices remain near current levels until 2029.",
    "Analysts project that demand for interceptors will rise sharply in a crisis.",
    "We anticipate allied contributions will increase as their budgets recover.",
    "The assessment assumes no major war occurs before the force is rebuilt.",
    "Officials expect recruitment to recover once housing improves.",
    # context by design
    "The previous administration effectively encouraged allies to free-ride on American power.",
    "South Korea is capable of taking primary responsibility for deterring North Korea.",
    "For decades the industrial base shrank as orders fell after the Cold War.",
    "The alliance has deterred major war in Europe for seventy-five years.",
    "Adversary shipbuilding capacity now exceeds that of the United States.",
    "In the past, stockpile policy assumed short wars and rapid resupply.",
]


def assemble(rng, background, specials):
    """specials: list of (target_offset, role, sentence). Returns (text, placed)
    where placed maps role -> sentence. Background sentences are consumed in
    order, skipping any that duplicate a special or an earlier sentence."""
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
    return "".join(parts).strip(), {role: s for _, role, s in specials}


def check_sentence(doc_text, quote, chunks):
    """Pre-registered eligibility: length, unique occurrence, sentence
    boundary recovery, containment in >=1 chunk. Returns placement dict."""
    assert 40 <= normalised_length(quote) <= L_MAX, quote
    assert normalise(doc_text).count(normalise(quote)) == 1, quote
    assert quote in split_sentences(doc_text), quote
    start = doc_text.index(quote)
    end = start + len(quote)
    containing = [c["id"] for c in chunks if c["start"] <= start and end <= c["end"]]
    assert containing, quote
    return {"quote": quote, "start": start, "end": end, "chunk_ids": containing,
            "normalised_length": normalised_length(quote)}


def build_document(rng, doc_id, stratum, kind, pair_type, pair, kinds, topic,
                   nds_pool):
    a, b = pair
    ds = distractors(rng, topic)
    a_target = rng.randint(900, 2400)
    b_target = rng.randint(6300, 6900)
    specials = [(a_target, "pair_a", a), (b_target, "pair_b", b)]
    for (role, s), t in zip(ds, [350, 1700, 3100, 4600, 5900]):
        specials.append((t + rng.randint(-200, 200), f"distractor:{role}", s))
    if stratum == "synthetic":
        background = synthetic_background(rng, 90)
    else:
        background = [s for s in rng.sample(nds_pool, 90) if 70 <= len(s) <= 300]
    text, _ = assemble(rng, background, specials)
    assert 6000 <= len(text) <= 12000, (doc_id, len(text))
    doc = Document(doc_id, doc_id, "fixtures.json", "1", text,
                   hashlib.sha256(text.encode()).hexdigest(), len(text), [])
    chunks = chunk_document(doc, size=CHUNK_SIZE, overlap=CHUNK_OVERLAP)
    pa = check_sentence(text, a, chunks)
    pb = check_sentence(text, b, chunks)
    assert not (set(pa["chunk_ids"]) & set(pb["chunk_ids"])), \
        f"{doc_id}: pair shares a chunk {pa['chunk_ids']} {pb['chunk_ids']}"
    pa["intended_kind"], pb["intended_kind"] = kinds
    pa["intended_topics"] = pb["intended_topics"] = [topic]
    distractor_records = []
    for role, s in ds:
        rec = check_sentence(text, s, chunks)
        rec["role"] = role
        distractor_records.append(rec)
    return {
        "doc_id": doc_id, "stratum": stratum, "kind": kind,
        "pair_type": pair_type, "topic": topic, "text": text,
        "sha256": doc.sha256, "chars": len(text),
        "pair": {"a": pa, "b": pb,
                 "expected": "candidate" if kind == "planted"
                             else "no_verified_candidate"},
        "distractors": distractor_records,
    }


def build_fixtures(seed=SEED):
    rng = random.Random(seed)
    nds_text, nds_pool = nds_sentences()
    documents = []
    # 30 planted: 5 types x 6 (3 synthetic + 3 real background each)
    idx = 0
    for pair_type, fn in PLANT_TYPES.items():
        topics = NUMERIC_TOPICS if pair_type == "numeric_quantitative" else list(TOPICS)
        for j in range(6):
            stratum = "synthetic" if j < 3 else "real_nds"
            topic = topics[(idx + j) % len(topics)]
            a, b, ka, kb = fn(rng, topic)
            idx += 1
            documents.append(build_document(
                rng, f"planted-{idx:02d}", stratum, "planted", pair_type,
                (a, b), (ka, kb), topic, nds_pool))
    # 10 clean controls: 5 types x 2 (1 synthetic + 1 real each)
    for j, ctype in enumerate(CONTROL_TYPES):
        for k, stratum in enumerate(["synthetic", "real_nds"]):
            topic = NUMERIC_TOPICS[(j + k) % len(NUMERIC_TOPICS)] \
                if ctype == "compatible_numeric" else list(TOPICS)[(j + k) % len(TOPICS)]
            a, b, ka, kb = control_pair(rng, ctype, topic)
            documents.append(build_document(
                rng, f"control-{j * 2 + k + 1:02d}", stratum, "control", ctype,
                (a, b), (ka, kb), topic, nds_pool))
    # classification pool: 36 real NDS (seeded sample) + 36 authored synthetic
    real_pool = rng.sample(nds_pool, 36)
    pool = [{"id": f"cls-real-{i + 1:02d}", "source": "real_nds", "text": s,
             "nds_offset": nds_text.find(s)} for i, s in enumerate(real_pool)]
    pool += [{"id": f"cls-synth-{i + 1:02d}", "source": "synthetic", "text": s}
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
            "doc_chars_min": 6000, "doc_chars_max": 12000},
        "nds_source": {"path": "data/nds_canonical_text.txt",
                       "sha256": hashlib.sha256(nds_text.encode()).hexdigest(),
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
    print(f"wrote {out}: {len(fixtures['documents'])} documents "
          f"({sum(d['kind'] == 'planted' for d in fixtures['documents'])} planted, "
          f"{sum(d['kind'] == 'control' for d in fixtures['documents'])} control), "
          f"{len(fixtures['classification_pool'])} classification sentences, "
          f"sha256={hashlib.sha256(open(out,'rb').read()).hexdigest()}")


if __name__ == "__main__":
    main()
