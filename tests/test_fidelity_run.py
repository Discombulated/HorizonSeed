from pathlib import Path
import hashlib
import json
import pytest

from tools.verify_fidelity_run import verify
from tools.compare_fidelity_replays import compare


def test_saved_holdout_replay_bindings():
    root = Path(__file__).resolve().parents[1] / 'docs' / 'recovery-gate0-1'
    assert verify(root / 'holdout-replay-run.json', root / 'holdout-replay-selection.json',
                  root / 'holdout-replay-results.json', root / 'heldout-results.json') == []


@pytest.fixture
def replay(tmp_path):
    root = Path(__file__).resolve().parents[1] / 'docs' / 'recovery-gate0-1'
    names = ['holdout-replay-run.json', 'holdout-replay-selection.json',
             'holdout-replay-results.json', 'heldout-results.json']
    paths = [tmp_path / n for n in names]
    for p in paths:
        p.write_bytes((root / p.name).read_bytes())
    return paths


def change(path, mutate):
    data = json.loads(path.read_bytes())
    mutate(data)
    path.write_bytes(json.dumps(data).encode())


def rebind(replay, key, index):
    change(replay[0], lambda r: r.update({key: hashlib.sha256(replay[index].read_bytes()).hexdigest()}))


def test_tampered_file_and_missing_prior_fail(replay):
    replay[1].write_bytes(replay[1].read_bytes() + b' ')
    assert 'selection_sha256' in verify(*replay)
    assert 'prior_required' in verify(*replay[:3])


@pytest.mark.parametrize('mutation', [
    lambda r: r['cases'].pop(),
    lambda r: r['cases'].reverse(),
    lambda r: r['cases'][1].update(index=r['cases'][0]['index']),
    lambda r: r['cases'][0].update(pdf_sha256='0'*64),
    lambda r: r['cases'][0].pop('extracted_text_sha256'),
    lambda r: r.pop('python'),
])
def test_inconsistent_record_fails(replay, mutation):
    change(replay[0], mutation)
    assert verify(*replay)


def test_rebound_but_wrong_totals_fail(replay):
    change(replay[2], lambda r: r['totals'].update(character_edits=1))
    rebind(replay, 'results_sha256', 2)
    assert 'total_character_edits' in verify(*replay)


def test_rebound_but_wrong_case_order_fails(replay):
    change(replay[2], lambda r: r['cases'].reverse())
    rebind(replay, 'results_sha256', 2)
    assert 'case_order_or_indices' in verify(*replay)


def test_malformed_and_duplicate_json_keys_fail(replay):
    replay[0].write_bytes(b'{"version": "a", "version": "b"}')
    assert 'malformed_or_unavailable_record' in verify(*replay)


def test_saved_replays_have_matching_outputs():
    root = Path(__file__).resolve().parents[1] / 'docs' / 'recovery-gate0-1'
    assert compare(root / 'holdout-replay-run.json', root / 'holdout-second-replay-run.json')['pass']


def test_changed_extraction_hash_does_not_match(replay):
    change(replay[0], lambda r: r['cases'][0].update(extracted_text_sha256='0'*64))
    root = Path(__file__).resolve().parents[1] / 'docs' / 'recovery-gate0-1'
    assert not compare(root / 'holdout-replay-run.json', replay[0])['pass']
    replay[0].unlink()
    assert 'malformed_or_unavailable_record' in verify(*replay)
