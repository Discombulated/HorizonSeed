from pathlib import Path

from tools.verify_fidelity_run import verify


def test_saved_holdout_replay_bindings():
    root = Path(__file__).resolve().parents[1] / 'docs' / 'recovery-gate0-1'
    assert verify(root / 'holdout-replay-run.json', root / 'holdout-replay-selection.json',
                  root / 'holdout-replay-results.json', root / 'heldout-results.json') == []
