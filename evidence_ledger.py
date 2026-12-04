"""Auditable evidence ledger for HorizonSeed.

The ledger separates *what the model said* from *what the source actually says*.
It is append-only at the logical level and serializable to JSON for a small
single-machine deployment. A database adapter can replace the store later.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import hashlib
import json
import os
import threading


@dataclass(frozen=True)
class EvidenceRecord:
    evidence_id: str
    document_id: str
    source_type: str                 # document | web | database | human
    locator: str                     # page/offset/url/etc.
    quote: str
    retrieved_at: str
    content_hash: str
    supports_claim_ids: List[str] = field(default_factory=list)
    contradicts_claim_ids: List[str] = field(default_factory=list)
    verification_method: str = "unverified"
    verifier: str = ""
    notes: str = ""


def make_document_evidence(document_id: str, quote: str, start: int = -1, end: int = -1, method: str = "verbatim") -> EvidenceRecord:
    digest = hashlib.sha256(quote.encode("utf-8")).hexdigest()
    evidence_id = hashlib.sha256(f"{document_id}|{start}|{end}|{digest}".encode()).hexdigest()[:24]
    return EvidenceRecord(
        evidence_id=evidence_id,
        document_id=document_id,
        source_type="document",
        locator=f"offset:{start}-{end}",
        quote=quote,
        retrieved_at=datetime.now(timezone.utc).isoformat(),
        content_hash=digest,
        verification_method=method,
    )


class EvidenceLedger:
    # Streamlit can run several sessions in one process. Serialize the
    # read-modify-write transaction so two sessions cannot erase each other's
    # appended evidence records.
    _write_lock = threading.RLock()

    def __init__(self, path: Optional[str] = None):
        self.path = path
        self.records: Dict[str, EvidenceRecord] = {}
        if path:
            self._load()

    def _load(self) -> None:
        if not os.path.exists(self.path):
            self.records = {}
            return
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            if not isinstance(raw, list):
                raise ValueError("ledger root must be a JSON list")
            loaded: Dict[str, EvidenceRecord] = {}
            for index, item in enumerate(raw):
                if not isinstance(item, dict):
                    raise ValueError(f"ledger record {index} must be a JSON object")
                rec = EvidenceRecord(**item)
                if not rec.evidence_id:
                    raise ValueError(f"ledger record {index} has no evidence_id")
                loaded[rec.evidence_id] = rec
            self.records = loaded
        except Exception as exc:
            # Never turn corruption into an empty ledger. A later add/save
            # would otherwise overwrite the only surviving copy of prior data.
            raise ValueError(
                f"Cannot load evidence ledger at {self.path}; refusing to overwrite it"
            ) from exc

    def add(self, record: EvidenceRecord) -> EvidenceRecord:
        with self._write_lock:
            # Reload while holding the transaction lock; the instance may have
            # been created before another Streamlit session appended a record.
            self._load()
            self.records[record.evidence_id] = record
            self.save()
        return record

    def save(self) -> None:
        if not self.path:
            return
        with self._write_lock:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump([asdict(r) for r in self.records.values()], fh, indent=2, ensure_ascii=False)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.path)

    def link_claim(self, evidence_id: str, claim_id: str, relation: str) -> None:
        with self._write_lock:
            self._load()
            rec = self.records[evidence_id]
            supports = list(rec.supports_claim_ids)
            contradicts = list(rec.contradicts_claim_ids)
            if relation == "supports" and claim_id not in supports:
                supports.append(claim_id)
            elif relation == "contradicts" and claim_id not in contradicts:
                contradicts.append(claim_id)
            self.records[evidence_id] = EvidenceRecord(**{**asdict(rec), "supports_claim_ids": supports, "contradicts_claim_ids": contradicts})
            self.save()
