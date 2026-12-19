"""Real-doc precision/recall defect classes (eval_realdoc, in-sample).

Each test pins a general heuristic class found on the analyst-labelled
NDS development corpus, using reworded examples where possible so the
rule -- not the labelled quote -- is what is pinned. No model calls.
"""
import pytest

from horizonseed_engine.claims import (
    classify, dependency_remedy_pair, scope_tension_strength)
from horizonseed_engine.extraction import extract_offline


# --- extraction: cue matched but scored zero ------------------------------
@pytest.mark.parametrize("sentence", [
    "The department is laser-focused on restoring readiness.",
    "The strategy directs the agency to maintain a favourable balance.",
    "This approach does not require regime change.",
    "We do not demand their submission.",
    "This includes taking the lead in supporting the partner's defence.",
    "Readiness is directly linked to the industrial base's ability to "
    "produce munitions.",
    "It is only prudent for the alliance to be prepared for the "
    "possibility of simultaneous aggression.",
    "We will not retreat.",
])
def test_claim_cues_actually_select(sentence):
    assert sentence in extract_offline(sentence)


@pytest.mark.parametrize("sentence", [
    # noun morphology is not a speech act
    "Our political establishment reaped the credit while taxpayers "
    "paid the bill.",
    "The ministry neglected the estate for decades.",
    "A rival has already spent vast amounts in recent years, often at "
    "the expense of domestic priorities.",
    "Alliances have an essential role to play, but not as the "
    "dependencies of the last generation.",
    "The partner also has the will to do so, given the threat it faces.",
    # historical-only / caption material
    "This is right after decades of the treasury subsidizing their "
    "defence.",
    "The minister and the chief render honors during a Memorial Day "
    "Wreath-Laying Ceremony at the national cemetery.",
    # adjective "direct" / participle "required" are not cues
    "The adversary poses a direct military threat to the ally.",
    "It has shown the resolve required to sustain a protracted war.",
])
def test_non_claim_sentences_not_selected(sentence):
    assert sentence not in extract_offline(sentence)


# --- classification precedence ---------------------------------------------
@pytest.mark.parametrize("quote,expected", [
    # adverb between will and the stative verb
    ("Securing peace will therefore require leadership from allies.",
     "assumption"),
    ("It is the approach that will set the conditions for lasting peace.",
     "assumption"),
    ("Our allies will do so out of their own interests.", "assumption"),
    # main-clause speaker pledge overrides stative subordinate clause
    ("Although we will remain engaged abroad, we must—and will—"
     "prioritize homeland defence.", "commitment"),
    # explicit pledge beats the instrument it mentions
    ("Allies have committed to raise spending, with funds invested in "
     "hard capabilities.", "commitment"),
    # purpose clause + mechanism list is an instrument
    ("To achieve this, we will reinvest in production, building out "
     "capacity; empowering innovators; and adopting new technology.",
     "instrument"),
    ("building out capacity; empowering innovators; adopting new "
     "technology; and clearing outdated rules.", "instrument"),
    # abstract establish / nation-build are not instruments
    ("This is how we will establish a position of strength from which "
     "to negotiate.", "commitment"),
    ("They sent troops to topple regimes and nation-build halfway "
     "around the world.", "context"),
    # subordinate desire to achieve is not the speech act
    ("We will use engagements to communicate our sincere desire to "
     "achieve a peaceful future.", "commitment"),
    ("The strategy will achieve energy independence by 2030.", "target"),
    # present-tense stance cues
    ("We have an opportunity now to further empower the ally to defend "
     "itself.", "commitment"),
    ("The department prioritizes the gravest threats.", "commitment"),
    # impersonal principle / historical attribution / fragment
    ("It must practically correlate ends, ways, and means.", "context"),
    ("As early as the 19th century, our predecessors recognized that "
     "the state must take a more powerful role.", "context"),
    ("partners to take primary responsibility for their own defence "
     "with limited support.", "context"),
])
def test_classification_precedence(quote, expected):
    assert classify(quote) == expected


# --- typed scope strength ---------------------------------------------------
def test_scope_strength_typed_complements():
    coverage = ("Together we will field forces in every key region, "
                "even under simultaneous aggression.")
    limited = ("Allies elsewhere will take primary responsibility with "
               "critical but more limited support.")
    refusal = ("Nor will we make up for allied security shortfalls "
               "from their leaders' choices.")
    fallback = ("If partners cannot do their part, we will be prepared "
                "to act decisively on our own.")
    prioritise = "The department will prioritize the most dangerous threats."
    simultaneous = "We will simultaneously leverage allied production."
    assert scope_tension_strength(coverage, limited) == 3
    assert scope_tension_strength(refusal, fallback) == 3
    assert scope_tension_strength(coverage, refusal) == 2
    # prioritisation x simultaneity alone is weak, not a link
    assert scope_tension_strength(prioritise, simultaneous) <= 1


def test_dependency_remedy_is_complementary_not_tension():
    dep = ("Our fighting force depends on the industrial base to "
           "produce critical munitions.")
    remedy = ("We will bolster sustainment capabilities and grow "
              "industrial vendors.")
    ambition = ("We must return to being the premier arsenal, producing "
                "for ourselves and allies at scale, rapidly, at the "
                "highest levels of quality.")
    assert dependency_remedy_pair(dep, remedy)
    assert not dependency_remedy_pair(dep, ambition)
