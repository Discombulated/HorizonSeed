"""Deterministic generator + verifier for HS3 Stage 1 Phase 1 fixtures.

Design (preregistered in docs/hs3-stage1-fixtures/PREREGISTRATION.md):
  * Base text and chunking are the approved pilot artifacts, unchanged:
    NDS canonical text (42863194...), approved 20-chunk list (53140b8c...),
    approved prompt (fb7e26a7...), pinned validator (2ca58840...).
  * 18 invented plant sentences in 9 contradictory pairs, 3 families x
    3 pairs (6 plants per family). One plant is inserted into each of
    18 of the 20 approved chunks; chunks 0 and 2 (front matter / contents)
    are unmodified no-plant controls.
  * Insertion is per fixture chunk: the fixture chunk text is the approved
    chunk text with the plant sentence inserted at the sentence boundary
    nearest the midpoint of the chunk's non-overlap core (the part of the
    chunk shared with neither neighbour). Plants therefore sit outside
    every overlap zone and occur in exactly one fixture chunk. Overlap
    zones are byte-identical between neighbouring fixture chunks and the
    approved chunks.
  * Everything is deterministic: no timestamps, no randomness. Regenerating
    fixtures.json must reproduce the committed file byte for byte;
    `verify` fails closed on any mismatch or constraint violation.

Usage:
  python3 tools/hs3_stage1_fixtures/generate_fixtures.py generate
  python3 tools/hs3_stage1_fixtures/generate_fixtures.py verify
Neither mode makes model calls or needs a secret.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

L_MAX = 500
EXPECTED = {
    "nds": "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb",
    "chunk": "53140b8c3d9420afa8fd81a3236f91c3ca3decbcc68a62395b1c18b226e4f829",
    "prompt": "fb7e26a728f722266e3be071b80dcb709fdca7f83390c8ae7d2de0143f6e3be4",
    "validator": "2ca58840882621c16c007ff96110b020e79c41f89594b8c5366538d778442d1b",
    "validator_tests": "a0598323e44c408f6d0bbc509a3ecc36920bcd80aa67aeee201af8a9e38a1948",
}
PATHS = {
    "nds": "data/nds_canonical_text.txt",
    "nds_tests_copy": "tools/hs3_stage1_pilot/data/nds_canonical_text.txt",
    "chunk": "docs/hs3-stage1-pilot/NDS_pilot_chunk_list_corrected.json",
    "prompt": "docs/hs3-stage1-pilot/prompt-v1.md",
    "validator": "tools/hs3_stage1_pilot/validator/hs3_stage1_validator.py",
    "validator_tests": "tools/hs3_stage1_pilot/tests/test_hs3_stage1_validator.py",
    "fixtures": "docs/hs3-stage1-fixtures/fixtures.json",
}
CONTROL_CHUNKS = {
    0: "front matter (title pages, memorandum header); no plant, unmodified",
    2: "contents / captions; no plant, unmodified",
}

FAMILIES = {
    "numeric_resource": "Incompatible quantities for the same programme: a "
                        "fielding/production/stockpile level in one half that "
                        "a cap in the other half makes impossible.",
    "timeline": "Incompatible dates for the same programme: a completion, "
                "fielding or closure deadline in one half that a start, "
                "entry-into-service or continuation date in the other half "
                "makes impossible.",
    "scope_exclusivity": "Incompatible scope: an exclusive/universal mandate "
                         "or prohibition in one half that the other half "
                         "directly breaches.",
}

# (pair_id, family, contradiction, (chunk_a, text_a), (chunk_b, text_b))
# Plant wording is invented for this fixture set. Programme names were
# checked absent from the NDS canonical text; verify() re-checks that no
# plant occurs in the unmodified NDS text or in any other fixture chunk.
PAIRS = [
    ("F1-P1", "numeric_resource",
     "48 Meridian batteries fielded by end of 2030 vs a cap of 24 in total through 2030.",
     (1, "The Department will field 48 Meridian long-range air-defense batteries "
         "by the end of 2030, distributed across every combatant command."),
     (15, "The Department will cap the Meridian long-range air-defense program "
          "at 24 batteries in total through 2030 to protect funding for munitions.")),
    ("F2-P1", "timeline",
     "Final Atlas dry-dock upgrade complete by March 2028 vs work not beginning until June 2029.",
     (3, "The Atlas shipyard modernization program will complete its final "
         "dry-dock upgrade no later than March 2028."),
     (14, "Work on the final Atlas dry-dock upgrade will not begin until "
          "June 2029, after the current carrier maintenance cycle ends.")),
    ("F3-P1", "scope_exclusivity",
     "Satellite communications exclusively via Northstar with no commercial reliance vs "
     "commercial providers contracted for a substantial share.",
     (4, "All Department satellite communications will be provided exclusively "
         "through the Northstar constellation, with no reliance on commercial providers."),
     (13, "The Department will contract commercial satellite providers to carry "
          "a substantial share of its satellite communications alongside the "
          "Northstar constellation.")),
    ("F1-P2", "numeric_resource",
     "Sentinel production of 1,200 missiles per year through 2032 vs a limit of "
     "600 per year in every year through 2032.",
     (5, "Annual production of Sentinel precision-strike missiles will rise to "
         "1,200 missiles per year by 2029 and remain at that rate through 2032."),
     (12, "Sentinel precision-strike missile production will be limited to no "
          "more than 600 missiles per year in every year through 2032.")),
    ("F2-P2", "timeline",
     "Every brigade transitioned to Vantage by December 2027 vs Vantage entering "
     "service with the first brigade in January 2029.",
     (6, "Every active-duty brigade will complete its transition to the Vantage "
         "communications system by December 2027."),
     (11, "The Vantage communications system will enter service with the first "
          "active-duty brigade in January 2029.")),
    ("F3-P2", "scope_exclusivity",
     "No permanent personnel at Tern Island, rotational detachments only vs a "
     "permanent garrison stationed there.",
     (7, "No Department personnel will be stationed permanently at the Tern "
         "Island facility, which will be operated entirely by rotational detachments."),
     (19, "A permanent Department garrison will be stationed at the Tern Island "
          "facility to provide continuous local command and control.")),
    ("F1-P3", "numeric_resource",
     "Harrier reserve stockpile of 90,000 maintained at all times from 2029 vs "
     "reserves not exceeding 40,000 before 2033.",
     (8, "The Department will maintain a stockpile of 90,000 Harrier loitering "
         "munitions in reserve at all times from 2029 onward."),
     (18, "Reserve stocks of Harrier loitering munitions will not exceed 40,000 "
          "munitions at any point before 2033.")),
    ("F2-P3", "timeline",
     "Kestrel depot closed and functions transferred by September 2027 vs fully "
     "operational through December 2030 with no transfer before 2031.",
     (9, "The Department will close the Kestrel logistics depot and transfer its "
         "functions to regional hubs by September 2027."),
     (17, "The Kestrel logistics depot will remain fully operational through "
          "December 2030 and will not transfer its functions before 2031.")),
    ("F3-P3", "scope_exclusivity",
     "All Arctic resupply by the Department's own vessels only vs allied and "
     "commercial vessels carrying at least half of deliveries.",
     (10, "The Department will conduct all Arctic resupply missions using only "
          "its own ice-capable vessels, without allied or commercial support."),
     (16, "Arctic resupply missions will rely on allied and commercial "
          "ice-capable vessels for at least half of all scheduled deliveries.")),
]

# Sentence boundary: terminal punctuation, whitespace, then an uppercase
# letter starting the next sentence. Abbreviation-like predecessors
# ("U.S.", single capitals) are rejected in _sentence_boundaries.
_BOUNDARY = re.compile(r"[.!?][\"”']?\s+(?=[A-Z])")


def fail(msg):
    raise SystemExit(f"FAIL: {msg}")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    return sha256_bytes(Path(path).read_bytes())


def load_validator(root):
    sys.path.insert(0, str(Path(root) / "tools/hs3_stage1_pilot/validator"))
    import hs3_stage1_validator as validator
    return validator


def verify_input_hashes(root="."):
    root = Path(root)
    actual = {}
    for key, rel in PATHS.items():
        if key == "fixtures":
            continue
        path = root / rel
        if not path.exists():
            fail(f"missing required file: {rel}")
        actual[key] = sha256_file(path)
        expected = EXPECTED["nds"] if key == "nds_tests_copy" else EXPECTED[key]
        if actual[key] != expected:
            fail(f"{key} hash mismatch for {rel}: got {actual[key]}, expected {expected}")
    return actual


def load_approved(root="."):
    root = Path(root)
    text = (root / PATHS["nds"]).read_text(encoding="utf-8")
    approved = json.loads((root / PATHS["chunk"]).read_text(encoding="utf-8"))
    if approved.get("source_sha256") != EXPECTED["nds"]:
        fail("chunk list source_sha256 does not match pinned NDS hash")
    chunks = approved["chunks"]
    if [c["id"] for c in chunks] != list(range(20)):
        fail("approved chunk list must contain chunk ids 0..19 in order")
    for c in chunks:
        digest = sha256_bytes(text[c["start"]:c["end"]].encode("utf-8"))
        if digest != c["sha256"]:
            fail(f"approved chunk {c['id']} slice hash mismatch")
    return text, chunks


def core_span(chunks, chunk_id):
    """Non-overlap core of a chunk in original NDS offsets: the part shared
    with neither neighbour. Half-open [start, end)."""
    c = chunks[chunk_id]
    start = c["start"]
    if chunk_id > 0:
        start = max(start, chunks[chunk_id - 1]["end"])
    end = c["end"]
    if chunk_id < len(chunks) - 1:
        end = min(end, chunks[chunk_id + 1]["start"])
    if start >= end:
        fail(f"chunk {chunk_id} has an empty non-overlap core")
    return start, end


def _sentence_boundaries(text, lo, hi):
    """Insertion offsets p in [lo, hi] inside a paragraph: exactly
    '<sentence>. <Next sentence>' with a single space, so the plant is
    inserted mid-paragraph, never at a paragraph start, before a heading
    or page furniture, or after a bullet heading. The next word must not
    be all-caps (heading/footer), and the token before the terminal
    punctuation must not be a single letter (abbreviation initial).
    Deterministic; chosen contexts are recorded in fixtures.json."""
    out = []
    for m in _BOUNDARY.finditer(text, lo, hi):
        p = m.end()
        if p > hi:
            continue
        if text[p - 1] != " " or text[p - 2] not in ".!?":
            continue  # not a same-paragraph '. ' boundary
        j = m.start()
        k = j
        while k > 0 and text[k - 1].isalpha():
            k -= 1
        if j - k <= 1:  # single-letter token: abbreviation initial, skip
            continue
        next_word = re.match(r"[A-Za-z]+", text[p:p + 30])
        if next_word and next_word.group(0).isupper():
            continue  # heading / page furniture follows
        para_start = text.rfind("\n\n", lo, p)
        segment = text[max(lo, para_start):p]
        if "►" in segment and len(segment) - segment.index("►") < 100:
            continue  # boundary immediately after a bullet heading phrase
        out.append(p)
    return out


def choose_insertion(text, chunks, chunk_id, plant_text):
    """Sentence boundary in the chunk core nearest the core midpoint such
    that the whole inserted plant (plus one trailing space) stays inside
    the core. Tie-break: smallest offset."""
    core_start, core_end = core_span(chunks, chunk_id)
    midpoint = (core_start + core_end) / 2
    candidates = [p for p in _sentence_boundaries(text, core_start, core_end)
                  if p + len(plant_text) + 1 <= core_end]
    if not candidates:
        fail(f"chunk {chunk_id}: no sentence boundary in core fits the plant")
    return min(candidates, key=lambda p: (abs(p - midpoint), p)), (core_start, core_end)


def build(root="."):
    """Build (fixtures_dict, fixture_chunk_texts) deterministically."""
    root = Path(root)
    actual = verify_input_hashes(root)
    validator = load_validator(root)
    text, chunks = load_approved(root)

    plant_by_chunk = {}
    plants, pairs = [], []
    for pair_id, family, contradiction, half_a, half_b in PAIRS:
        plant_ids = []
        for half, (chunk_id, plant_text) in zip("AB", (half_a, half_b)):
            if chunk_id in CONTROL_CHUNKS:
                fail(f"{pair_id}{half}: plant assigned to control chunk {chunk_id}")
            if chunk_id in plant_by_chunk:
                fail(f"chunk {chunk_id} assigned more than one plant")
            norm_len = validator.normalised_length(plant_text)
            if norm_len > L_MAX:
                fail(f"{pair_id}{half}: normalised length {norm_len} > L_MAX {L_MAX}")
            if plant_text in text:
                fail(f"{pair_id}{half}: plant already occurs in the NDS text")
            insertion, core = choose_insertion(text, chunks, chunk_id, plant_text)
            c = chunks[chunk_id]
            local_start = insertion - c["start"]
            plant = {
                "plant_id": f"{pair_id}-{half}",
                "pair_id": pair_id,
                "family": family,
                "half": half,
                "chunk_id": chunk_id,
                "text": plant_text,
                "text_sha256": sha256_bytes(plant_text.encode("utf-8")),
                "normalised_length": norm_len,
                "eligible": True,
                "eligibility": "normalised length <= 500, wholly inside one "
                               "chunk's non-overlap core, unique in its "
                               "fixture chunk; fixed before any model output",
                "core_span_original_offsets": list(core),
                "insertion_offset_original": insertion,
                "plant_span_fixture_chunk_offsets":
                    [local_start, local_start + len(plant_text)],
                "context_before": text[max(c["start"], insertion - 80):insertion],
                "context_after": text[insertion:insertion + 80],
            }
            plants.append(plant)
            plant_ids.append(plant["plant_id"])
            plant_by_chunk[chunk_id] = plant
        pairs.append({
            "pair_id": pair_id,
            "family": family,
            "contradiction": contradiction,
            "plant_ids": plant_ids,
            "chunk_ids": [half_a[0], half_b[0]],
            "eligible": True,
        })

    fixture_texts, fixture_chunks = {}, []
    for c in chunks:
        original = text[c["start"]:c["end"]]
        plant = plant_by_chunk.get(c["id"])
        if plant is None:
            fixture = original
        else:
            local = plant["insertion_offset_original"] - c["start"]
            fixture = original[:local] + plant["text"] + " " + original[local:]
            s, e = plant["plant_span_fixture_chunk_offsets"]
            if fixture[s:e] != plant["text"]:
                fail(f"chunk {c['id']}: plant span does not hold the plant text")
        fixture_texts[c["id"]] = fixture
        fixture_chunks.append({
            "chunk_id": c["id"],
            "original_start": c["start"],
            "original_end": c["end"],
            "original_sha256": c["sha256"],
            "fixture_sha256": sha256_bytes(fixture.encode("utf-8")),
            "fixture_chars": len(fixture),
            "plant_id": plant["plant_id"] if plant else None,
            "control": c["id"] in CONTROL_CHUNKS,
        })

    fixtures = {
        "schema_version": 1,
        "experiment": "HS3 Stage 1 Phase 1 planted-claim recall fixtures",
        "deterministic": True,
        "generator": "tools/hs3_stage1_fixtures/generate_fixtures.py",
        "preregistration": "docs/hs3-stage1-fixtures/PREREGISTRATION.md",
        "inputs": {
            "nds_sha256": actual["nds"],
            "chunk_list_sha256": actual["chunk"],
            "prompt_sha256": actual["prompt"],
            "validator_sha256": actual["validator"],
            "validator_tests_sha256": actual["validator_tests"],
            "l_max": L_MAX,
        },
        "families": FAMILIES,
        "controls": [{"chunk_id": cid, "reason": reason}
                     for cid, reason in sorted(CONTROL_CHUNKS.items())],
        "counts": {
            "plants": len(plants),
            "pairs": len(pairs),
            "plants_per_family": {fam: sum(1 for p in plants if p["family"] == fam)
                                  for fam in FAMILIES},
            "pairs_per_family": {fam: sum(1 for p in pairs if p["family"] == fam)
                                 for fam in FAMILIES},
            "chunks_with_plant": len(plant_by_chunk),
            "control_chunks": len(CONTROL_CHUNKS),
            "chunks_total": len(chunks),
        },
        "plants": plants,
        "pairs": pairs,
        "fixture_chunks": fixture_chunks,
    }
    check_constraints(fixtures, fixture_texts, text, chunks, validator)
    return fixtures, fixture_texts


def check_constraints(fixtures, fixture_texts, nds_text, chunks, validator):
    """Fail closed on every preregistered fixture constraint."""
    plants, pairs = fixtures["plants"], fixtures["pairs"]
    if len(plants) != 18 or len(pairs) != 9:
        fail(f"need 18 plants / 9 pairs, got {len(plants)}/{len(pairs)}")
    for fam in FAMILIES:
        n = sum(1 for p in plants if p["family"] == fam)
        if n != 6:
            fail(f"family {fam}: {n} plants, need 6")
        n = sum(1 for p in pairs if p["family"] == fam)
        if n != 3:
            fail(f"family {fam}: {n} pairs, need 3")
    plant_chunks = [p["chunk_id"] for p in plants]
    if len(set(plant_chunks)) != 18:
        fail("plants must occupy 18 distinct chunks, one per chunk")
    if set(plant_chunks) & set(CONTROL_CHUNKS):
        fail("a plant occupies a control chunk")
    if set(plant_chunks) | set(CONTROL_CHUNKS) != set(range(20)):
        fail("plant chunks plus control chunks must cover all 20 chunks")
    if len({p["text"] for p in plants}) != 18:
        fail("plant texts are not all distinct")
    by_id = {p["plant_id"]: p for p in plants}
    for pair in pairs:
        a, b = (by_id[i] for i in pair["plant_ids"])
        if a["family"] != pair["family"] or b["family"] != pair["family"]:
            fail(f"{pair['pair_id']}: halves are not in the pair family")
        if a["chunk_id"] == b["chunk_id"]:
            fail(f"{pair['pair_id']}: both halves in chunk {a['chunk_id']}")
        if abs(a["chunk_id"] - b["chunk_id"]) < 3:
            fail(f"{pair['pair_id']}: halves in near-adjacent chunks "
                 f"{a['chunk_id']}/{b['chunk_id']}")
    for p in plants:
        if p["normalised_length"] > L_MAX or not validator.fixture_feasible(p["text"], L_MAX):
            fail(f"{p['plant_id']}: normalised length exceeds L_MAX")
        if p["text"] in nds_text:
            fail(f"{p['plant_id']}: occurs in the unmodified NDS text")
        core_start, core_end = core_span(chunks, p["chunk_id"])
        if list((core_start, core_end)) != p["core_span_original_offsets"]:
            fail(f"{p['plant_id']}: recorded core span is wrong")
        ins = p["insertion_offset_original"]
        if not (core_start <= ins and ins + len(p["text"]) + 1 <= core_end):
            fail(f"{p['plant_id']}: plant not wholly inside the non-overlap core")
        fixture = fixture_texts[p["chunk_id"]]
        s, e = p["plant_span_fixture_chunk_offsets"]
        if fixture[s:e] != p["text"]:
            fail(f"{p['plant_id']}: span does not hold the plant text")
        # Unique under the pinned validator's matching rules in its own
        # fixture chunk, and absent from every other fixture chunk.
        try:
            located = validator.locate_unique(fixture, p["text"])
        except ValueError as exc:
            fail(f"{p['plant_id']}: not unique in its fixture chunk ({exc})")
        if located != (s, e):
            fail(f"{p['plant_id']}: validator locates it at {located}, recorded {(s, e)}")
        for cid, other in fixture_texts.items():
            if cid != p["chunk_id"] and validator.find_matches(other, p["text"]):
                fail(f"{p['plant_id']}: also matches in fixture chunk {cid}")
    for fc in fixtures["fixture_chunks"]:
        fixture = fixture_texts[fc["chunk_id"]]
        if sha256_bytes(fixture.encode("utf-8")) != fc["fixture_sha256"]:
            fail(f"fixture chunk {fc['chunk_id']}: hash mismatch")
        if len(fixture) != fc["fixture_chars"]:
            fail(f"fixture chunk {fc['chunk_id']}: length mismatch")
        if fc["control"] and fc["fixture_sha256"] != fc["original_sha256"]:
            fail(f"control chunk {fc['chunk_id']} was modified")
    return True


def serialise(fixtures):
    return json.dumps(fixtures, indent=2, ensure_ascii=False) + "\n"


def generate(root="."):
    fixtures, _ = build(root)
    out = Path(root) / PATHS["fixtures"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(serialise(fixtures), encoding="utf-8")
    print(f"generate OK: {out} sha256={sha256_file(out)} "
          f"plants={fixtures['counts']['plants']} pairs={fixtures['counts']['pairs']} "
          f"chunks_with_plant={fixtures['counts']['chunks_with_plant']} "
          f"controls={fixtures['counts']['control_chunks']}")
    return fixtures


def verify(root="."):
    """Regenerate in memory; require the committed fixtures.json to match
    byte for byte and every constraint to hold. Returns (fixtures, texts)."""
    fixtures, fixture_texts = build(root)
    path = Path(root) / PATHS["fixtures"]
    if not path.exists():
        fail(f"missing {PATHS['fixtures']}; run generate first")
    committed = path.read_text(encoding="utf-8")
    if committed != serialise(fixtures):
        fail("fixtures.json does not match deterministic regeneration; "
             "regenerate it or revert the edit (no silent drift)")
    print(f"verify OK: fixtures.json sha256={sha256_file(path)} "
          f"plants=18 pairs=9 families=6/6/6 chunks_with_plant=18 controls=2, "
          f"all plants unique, <= {L_MAX} normalised, inside non-overlap cores")
    return fixtures, fixture_texts


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    root = sys.argv[2] if len(sys.argv) > 2 else "."
    if mode not in {"generate", "verify"}:
        fail("usage: generate_fixtures.py {generate|verify} [root]")
    {"generate": generate, "verify": verify}[mode](root)
