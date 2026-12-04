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



def test_concurrent_ledger_instances_do_not_lose_appends(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from evidence_ledger import make_document_evidence

    path = tmp_path / "shared-evidence.json"

    def append(index):
        ledger = EvidenceLedger(str(path))
        ledger.add(make_document_evidence("doc", f"source quote {index}"))

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(append, range(8)))

    final = EvidenceLedger(str(path))
    assert len(final.records) == 8
