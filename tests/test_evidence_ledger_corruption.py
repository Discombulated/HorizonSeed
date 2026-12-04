"""Corrupt evidence ledgers must never be silently reset and overwritten."""
import pytest

from evidence_ledger import EvidenceLedger


def test_malformed_ledger_is_preserved_and_refused(tmp_path):
    path = tmp_path / "evidence.json"
    original = b'{"not": "a list"}'
    path.write_bytes(original)

    with pytest.raises(ValueError, match="refusing to overwrite"):
        EvidenceLedger(str(path))

    assert path.read_bytes() == original


def test_malformed_record_is_preserved_and_refused(tmp_path):
    path = tmp_path / "evidence.json"
    original = b'[{"evidence_id": "only-an-id"}]'
    path.write_bytes(original)

    with pytest.raises(ValueError, match="refusing to overwrite"):
        EvidenceLedger(str(path))

    assert path.read_bytes() == original


def test_missing_ledger_starts_empty(tmp_path):
    path = tmp_path / "new-evidence.json"
    ledger = EvidenceLedger(str(path))
    assert ledger.records == {}
    assert not path.exists()
