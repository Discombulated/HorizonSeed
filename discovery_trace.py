"""Passive, ordered diagnostics for raw-document discovery."""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping
import hashlib
import json
import threading
import itertools

SCHEMA_VERSION = 2
_CARD_SEQUENCE = itertools.count(1)


def trace_call(trace, method, *args, **kwargs):
    """Call an optional recorder; diagnostic failures never affect processing."""
    try:
        if trace is not None:
            return getattr(trace, method)(*args, **kwargs)
    except Exception:
        pass
    return None


def card_trace_id(card):
    """Assign identity once, before mutable presentation fields can change."""
    try:
        existing = getattr(card, "_discovery_trace_id", None)
        if existing:
            return existing
        item_id = stable_item_id(
            "card", getattr(card, "title", ""), getattr(card, "description", ""),
            getattr(card, "candidate_origin", ""), getattr(card, "source_chunk", ""),
            getattr(card, "source_document_id", ""),
            getattr(card, "source_quote_a", ""), getattr(card, "source_quote_b", ""),
            getattr(card, "agent_id", ""), next(_CARD_SEQUENCE),
        )
        setattr(card, "_discovery_trace_id", item_id)
        return item_id
    except Exception:
        return None


def trace_card(trace, stage, card, *, status="observed", reason="", extra=None):
    """Return the recorder's case-scoped stable card ID, or None on failure."""
    return trace_call(trace, "record_card", stage, card,
                      status=status, reason=reason, extra=extra)


def trace_proposal_ranks(trace, stage, proposals, *, cap, raw=False):
    """Observe every sorted proposal before an existing slice; never select."""
    try:
        selected_count = len(proposals[:cap])
        for rank, proposal in enumerate(proposals, 1):
            kept = rank <= selected_count
            trace_call(trace, "record_proposal", stage, proposal,
                       status="observed" if raw else ("kept" if kept else "dropped"),
                       reason="" if kept else "cap",
                       extra={"rank": rank, "cap_rank": rank, "cap": cap,
                              "selected": kept, "survivor_id": proposal.proposal_id if kept else None,
                              "dropped_id": None if kept else proposal.proposal_id})
    except Exception:
        pass


def stable_item_id(prefix: str, *parts: Any) -> str:
    raw = "|".join(str(part or "") for part in parts)
    return f"{prefix}:{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:20]}"


def _jsonable(value: Any) -> Any:
    if is_dataclass(value):
        return _jsonable(asdict(value))
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


class DiscoveryTrace:
    """Append-only, case-scoped stage recorder."""

    def __init__(self, path: str | Path, *, case_id: str, document_id: str = "",
                 document_text: str = "", source_path: str = "") -> None:
        self.path = Path(path)
        self.case_id = str(case_id)
        self.document_id = str(document_id or "")
        self.document_text = str(document_text or "")
        self.source_path = str(source_path or "")
        self._sequence = 0
        self._lock = threading.Lock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(self.document_text.encode()).hexdigest()
        self.record("document", status="entered", item_id=stable_item_id("document", self.document_id, digest), data={
            "document_id": self.document_id, "source_path": self.source_path,
            "char_count": len(self.document_text), "sha256": digest,
        })

    def record(self, stage: str, *, status: str = "observed", item_id: str = "",
               data: Mapping[str, Any] | None = None) -> None:
        with self._lock:
            self._sequence += 1
            event = {"schema_version": SCHEMA_VERSION, "case_id": self.case_id,
                     "document_id": self.document_id, "sequence": self._sequence,
                     "stage": str(stage), "status": str(status),
                     "item_id": str(item_id or ""), "data": _jsonable(dict(data or {}))}
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
                handle.flush()

    def record_document_spans(self, spans: Iterable[Mapping[str, Any]]) -> int:
        count = 0
        for span in spans:
            text = str(span.get("text") or "")
            start = span.get("start")
            end = span.get("end")
            exact = (isinstance(start, int) and isinstance(end, int)
                     and 0 <= start < end <= len(self.document_text)
                     and self.document_text[start:end] == text)
            self.record("extracted_spans", item_id=stable_item_id("span", self.document_id, start, end, text), data={"start": start, "end": end, "text": text, "exact_source_match": exact})
            count += 1
        return count

    def record_pass1_extraction(self, elements, *, chunk_id="", source_start=None,
                                source_end=None, source_text="", raw_content="", attempt=0) -> int:
        """Retain the entire parsed response and supplied (never invented) refs.

        None means the response did not parse. Matches are literal occurrences;
        document offsets exist only when the chunk's location is evidenced.
        """
        located = (isinstance(source_start, int) and isinstance(source_end, int)
                   and 0 <= source_start < source_end <= len(self.document_text)
                   and self.document_text[source_start:source_end] == source_text)
        refs = {"chunk_id": chunk_id, "source_start": source_start,
                "source_end": source_end, "source_text": source_text,
                "attempt": attempt, "exact_source_match": located}
        self.record("pass1_response", status="parsed" if elements is not None else "unparsed",
                    data={**refs, "parsed": elements, "raw_content": raw_content})
        count = 0
        for category, values in (elements.items() if isinstance(elements, Mapping) else ()):
            if not isinstance(values, list):
                continue
            for index, value in enumerate(values):
                if isinstance(value, Mapping):
                    text = value.get("name") or value.get("description") or json.dumps(value, sort_keys=True)
                else:
                    text = value
                matches = []
                fields = value if isinstance(value, Mapping) else {"text": value}
                for field, quote in fields.items():
                    if not isinstance(quote, str) or not quote:
                        continue
                    cursor = 0
                    while source_text and (offset := source_text.find(quote, cursor)) >= 0:
                        match = {"field": field, "text": quote, "chunk_start": offset,
                                 "chunk_end": offset + len(quote)}
                        if located:
                            match.update(source_start=source_start + offset,
                                         source_end=source_start + offset + len(quote))
                        matches.append(match)
                        cursor = offset + len(quote)
                self.record("pass1_extraction", item_id=stable_item_id("extraction", self.case_id, self.document_id, chunk_id, attempt, category, index, text), data={
                    **refs, "category": str(category), "index": index, "text": str(text),
                    "element": value, "name": fields.get("name"),
                    "description": fields.get("description"), "source_matches": matches})
                count += 1
        self.record("pass1_extraction", status="completed", data={**refs, "count": count})
        return count

    def record_proposal(self, stage: str, proposal: Any, *, status: str = "observed", reason: str = "", extra: Mapping[str, Any] | None = None) -> str:
        item_id = str(getattr(proposal, "proposal_id", "") or stable_item_id("proposal", getattr(proposal, "claim_a_text", ""), getattr(proposal, "claim_b_text", "")))
        data: Dict[str, Any] = {"proposal_id": item_id, "source_document_id": getattr(proposal, "source_document_id", ""), "proposer": getattr(proposal, "proposer", ""), "proposal_score": getattr(proposal, "proposal_score", 0.0), "claim_a_span": list(getattr(proposal, "claim_a_span", ())), "claim_b_span": list(getattr(proposal, "claim_b_span", ())), "claim_a_text": getattr(proposal, "claim_a_text", ""), "claim_b_text": getattr(proposal, "claim_b_text", ""), "features": getattr(proposal, "features", {})}
        if reason:
            data["reason"] = reason
        if extra:
            data.update(dict(extra))
        self.record(stage, status=status, item_id=item_id, data=data)
        return item_id

    def record_claim(self, stage: str, claim: Any, *, status: str = "observed", reason: str = "", extra: Mapping[str, Any] | None = None) -> str:
        item_id = str(getattr(claim, "id", "") or stable_item_id("claim", getattr(claim, "source_document_id", ""), getattr(claim, "source_start", ""), getattr(claim, "source_end", ""), getattr(claim, "source_quote", "")))
        data: Dict[str, Any] = {"claim_id": item_id, "source_document_id": getattr(claim, "source_document_id", ""), "subject": getattr(claim, "subject", ""), "predicate": getattr(claim, "predicate", ""), "value": getattr(claim, "value", ""), "unit": getattr(claim, "unit", ""), "modality": getattr(claim, "modality", ""), "source_start": getattr(claim, "source_start", -1), "source_end": getattr(claim, "source_end", -1), "source_quote": getattr(claim, "source_quote", ""), "scope": getattr(claim, "scope", None), "temporal_scope": getattr(claim, "temporal_scope", None)}
        for field in ("numeric_role", "comparable", "numeric_tokens", "category_scope", "selected_raw", "original_value"):
            if hasattr(claim, field):
                data[field] = getattr(claim, field)
        if reason:
            data["reason"] = reason
        if extra:
            data.update(dict(extra))
        self.record(stage, status=status, item_id=item_id, data=data)
        return item_id

    def record_card(self, stage: str, card: Any, *, status: str = "observed", reason: str = "", extra: Mapping[str, Any] | None = None) -> str:
        title = str(getattr(card, "title", "") or "")
        description = str(getattr(card, "description", "") or "")
        identity = card_trace_id(card)
        if identity is None:
            return None
        item_id = stable_item_id("card", self.case_id, identity)
        data: Dict[str, Any] = {"origin": getattr(card, "candidate_origin", ""), "finding_class": getattr(card, "finding_class", ""), "claim_relation": getattr(card, "claim_relation", ""), "title": title, "description": description, "evidence_excerpt": getattr(card, "_evidence_excerpt", ""), "proposal_ids": list(getattr(card, "proposal_ids", []) or []), "agent_id": getattr(card, "agent_id", ""), "source_quote_a": getattr(card, "source_quote_a", ""), "source_quote_b": getattr(card, "source_quote_b", ""), "structural_claim_a": getattr(card, "_structural_claim_a", {}), "structural_claim_b": getattr(card, "_structural_claim_b", {})}
        data.update(card_trace_id=identity,
                    normalized_relation=getattr(card, "normalized_relation", None))
        if reason:
            data["reason"] = reason
        if extra:
            data.update(dict(extra))
        self.record(stage, status=status, item_id=item_id, data=data)
        return item_id

    def finish(self, *, status: str, final_count: int, reason: str = "") -> None:
        self.record("final", status=status, data={"count": int(final_count), "kept": int(final_count), "reason": reason})


__all__ = ["DiscoveryTrace", "SCHEMA_VERSION", "stable_item_id", "trace_call",
           "trace_card", "card_trace_id", "trace_proposal_ranks"]
