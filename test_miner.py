"""Tests for the deterministic candidate miner + evidence hard gate.

Validates the v4 Stage-1 candidate generator:
  1. Finds near-identical numeric-mutation pairs (the v2 FN pattern).
  2. Does NOT emit trajectory / supports pairs as contradiction candidates.
  3. Produces InsightCards whose evidence passes _structural_evidence_valid.
  4. apply_final_gates' evidence hard gate drops contradiction cards w/o evidence.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import json
import pytest

from deterministic_miner import (
    mine_numeric_candidates,
    candidate_to_insight_card,
    _split_sentences,
    _extract_numbers_from_sentence,
    _parse_numeric_value,
)
from contradiction_logic import _structural_evidence_valid
from gates import apply_final_gates


class TestNumericParsing:
    def test_currencies_and_scales(self):
        cases = {
            '900 million': 900_000_000,
            '500m': 500_000_000,
            '2bn': 2_000_000_000,
            '7.5%': 7.5,
            '50,000': 50_000,
            '£15.83 billion': 15_830_000_000,
        }
        for raw, expected in cases.items():
            assert _parse_numeric_value(raw) == expected, raw

    def test_does_not_consume_following_word(self):
        sent = 'target of 90% by 2040'
        nums = _extract_numbers_from_sentence(sent)
        vals = [n['value'] for n in nums]
        assert 90.0 in vals, f"90% lost: {vals}"


class TestSentenceSplitter:
    def test_keeps_decimals_intact(self):
        doc = '$15.83 billion has been committed\n$9.75 billion are loans'
        sents = _split_sentences(doc)
        # Both lines become sentences
        assert len(sents) >= 2
        # No sentence should contain a broken decimal like "15." alone
        for s, _ in sents:
            assert not s.endswith('15.') and not s.startswith('83 billion')


class TestMineNumericCandidates:
    def test_finds_numeric_mutation(self):
        doc = ('The programme will provide 900 million in funding.\n'
               'The programme will provide 500 million in funding.')
        cands = mine_numeric_candidates(doc)
        assert len(cands) == 1
        assert cands[0]['value_a'] == 900_000_000
        assert cands[0]['value_b'] == 500_000_000

    def test_no_pair_for_single_sentence(self):
        assert mine_numeric_candidates('The government will spend 500m.') == []

    def test_no_pair_for_unrelated_subjects(self):
        doc = 'The school received 50 computers.\nThe hospital hired 200 staff.'
        assert mine_numeric_candidates(doc) == []

    def test_trajectory_guard_rejects_rising_years(self):
        # 60% in 2023 -> 95% in 2030 is a staged build-up, not a contradiction
        doc = ('Clean sources produced 60% of electricity in 2023.\n'
               'Clean sources will produce 95% of electricity in 2030.')
        assert mine_numeric_candidates(doc) == []


class TestCardEvidencePasses:
    def test_miner_card_has_valid_structural_evidence(self):
        doc = ('The programme will provide 900 million in funding.\n'
               'The programme will provide 500 million in funding.')
        cands = mine_numeric_candidates(doc)
        assert cands, 'expected a candidate'
        card = candidate_to_insight_card(cands[0])
        assert _structural_evidence_valid(card._evidence_excerpt, card), \
            'miner card evidence must pass structural validation'


class TestEvidenceHardGate:
    def test_contradiction_card_without_evidence_is_dropped(self):
        card = pytest.importorskip('gates')
        from contradiction_logic import InsightCard
        c = InsightCard(title='X', description='A ₤900m vs ₤500m funding split',
                        real_world_anchor='', why_dangerous='gap',
                        signal_type='validation_mismatch', source_chunk='')
        c._confidence_score = 70.0
        c.finding_class = 'contradiction'
        c._evidence_excerpt = ''
        out = apply_final_gates([c])
        assert c not in out, 'contradiction card without evidence must be dropped'

    def test_delivery_risk_without_evidence_is_capped_not_dropped(self):
        from contradiction_logic import InsightCard
        c = InsightCard(title='X', description='funding shortfall',
                        real_world_anchor='', why_dangerous='insufficient',
                        signal_type='orphan_artifact', source_chunk='')
        c._confidence_score = 70.0
        c.finding_class = 'delivery_risk'
        c._evidence_excerpt = ''
        out = apply_final_gates([c])
        assert c in out, 'delivery_risk keeps the soft cap, is not dropped'

    def test_contradiction_with_evidence_is_kept(self):
        from contradiction_logic import InsightCard
        c = InsightCard(title='X', description='A ₤900m vs ₤500m',
                        real_world_anchor='', why_dangerous='gap',
                        signal_type='validation_mismatch', source_chunk='')
        c._confidence_score = 70.0
        c.finding_class = 'contradiction'
        c._evidence_excerpt = 'CLAIM A: funding is 900m CLAIM B: funding is 500m'
        out = apply_final_gates([c])
        assert c in out
