"""Document Fidelity Gate (v233 pivot).

Ingestion-fidelity assessment before any finding is ranked:
  geometry      page/block/heading/table structure preserved
  completeness  sentence completeness, merged/truncated assertions,
                preserved non-claim blocks, coverage flag
  numeric_table numeric claims bound (value+unit+role); table totals
  invariant     a finding is admissible only if gate components pass;
                ranking demotes inadmissible findings, never upgrades
  decomposition extraction / structural / reasoning subscores reported
                separately, never collapsed into one accuracy number
The gate is conservative: it can only demote or abstain.
"""
import re

FIDELITY_GATE_VERSION = "fidelity-gate/2.0.0-progress282-v236"

def assess_document(text, bridge_result):
    import hashlib, math
    if not isinstance(text, str) or not isinstance(bridge_result, dict):
        return {"version": FIDELITY_GATE_VERSION, "gate_pass": False,
                "admissible_rank": "potential_only", "malformed": True,
                "geometry": {}, "completeness": {}, "numeric_table": {},
                "decomposition": {"extraction": 0.0, "structural": 0.0, "reasoning": None}}
    diag = bridge_result.get("diagnostics", {}) or {}
    if not isinstance(diag, dict) or not isinstance(bridge_result.get("claims", []), list):
        return {"version": FIDELITY_GATE_VERSION, "gate_pass": False,
                "admissible_rank": "potential_only", "malformed": True,
                "geometry": {}, "completeness": {}, "numeric_table": {},
                "decomposition": {"extraction": 0.0, "structural": 0.0, "reasoning": None}}
    claims = bridge_result.get("claims", []) or []
    preserved = diag.get("preserved_non_claim_blocks", []) or []
    blocks = diag.get("blocks", 0) or 0
    geometry = {
        "blocks": blocks, "headings": diag.get("headings", 0),
        "table_rows": diag.get("table_rows", 0),
        "preserved_blocks": len(preserved),
        "preserved_ratio": (len(preserved) / blocks) if blocks else 0.0,
        "truncated": bool(diag.get("truncated_at_max_claims")),
    }
    sentences = [c.get("quote", "") for c in claims]
    # Completeness is judged on assertion-bearing claims; a benign
    # heading fragment is not a broken assertion (v236). Fragments
    # carrying numbers/assertion verbs still count.
    _assert = [c for c in claims if c.get("numeric") or re.search(
        r"\b(?:requires?|capped at|limited to|must|shall)\b",
        c.get("quote", ""), re.I)]
    _denom = _assert or claims
    complete = [c.get("quote", "") for c in _denom
                if re.search(r"[.!?]\s*$", c.get("quote", "").strip())]
    sentences = [c.get("quote", "") for c in _denom]
    merged = [s for s in sentences if len(re.findall(r"\b(?:requires?|needs?|capped at|limited to)\b", s, re.I)) >= 2]
    completeness = {
        "claims": len(claims),
        "sentence_complete_ratio": (len(complete) / len(sentences)) if sentences else 0.0,
        "merged_assertion_claims": len(merged),
        "coverage_complete": diag.get("extraction_coverage_complete") is True,
        "quoted_assertion": bool(diag.get("quoted_assertion_present")),
        "heading_assertion": bool(diag.get("heading_assertion_present")),
        "preserved_assertion_blocks": diag.get("preserved_assertion_blocks", 0),
    }
    numeric_claims = [c for c in claims if c.get("numeric")]
    bound = 0; total_num = 0
    for c in numeric_claims:
        for n in c.get("numeric") or []:
            total_num += 1
            _v = n.get("value_normalised") if isinstance(n, dict) else None
            if isinstance(_v, (int, float)) and _v == _v and abs(_v) != float("inf") and (isinstance(n.get("unit"), str) or isinstance(n.get("currency"), str)) and n.get("role") in ("demand", "capacity"):
                bound += 1
    tables = diag.get("table_records", []) or []
    numeric_table = {
        "numeric_records": total_num,
        "bound_ratio": (bound / total_num) if total_num else 1.0,
        "table_records": len(tables),
    }
    extraction = round(0.5 * completeness["sentence_complete_ratio"] + 0.5 * numeric_table["bound_ratio"], 4)
    structural = 1.0 if (any(t.get("predicate") == "demand" for t in bridge_result.get("typed_propositions", []))
                         and any(t.get("predicate") == "capacity" for t in bridge_result.get("typed_propositions", []))) else 0.0
    _t = text
    _headings = [h.strip().lower() for h in re.findall(
        r"(?m)^#{1,6}\s+(.+)$", _t)]
    defects = {
        "broken_numeric_line": bool(re.search(
            r"\d\s*\n\s*(?:MW|GW|kW|MWh|GWh|tonnes?|kg|hectares?|%|per cent)\b", _t)),
        "footnote_qualification": bool(re.search(
            r"(?:[*†‡]\s*\n|\n\s*[*†‡]\s|\bfootnote\b)[^\n]*"
            r"\b(?:exempt|illustrative|does not|do not|unless|subject to|superseded|withdrawn)\b",
            _t, re.I)) or bool(re.search(r"[.!?][*†‡](?:\s|$)", _t)),
        "dangling_incomplete_assertion": bool(re.search(
            r"\b(?:requires?|capped at)\b[^.!?]*\b(?:in|is|are|the|a|an|unless|if|when|to|of|for)\s*[.!?](?:\s|$)",
            _t, re.I)),
        "duplicate_headings": len(_headings) != len(set(_headings)),
        "truncated_qualification_tail": bool(
            not re.search(r"[.!?]\s*$", _t.strip())
            and re.search(r"\b(?:exempt|qualification|unless|superseded|"
                          r"withdrawn|exception|subject to)\b[^.!?]*$",
                          _t.strip(), re.I)),
        "column_reference_unresolved": bool(re.search(
            r"\b(?:adjoining|adjacent|opposite|next) column\b", _t, re.I)),
    }
    completeness["defects"] = defects
    gate_pass = (not any(defects.values())
                 and completeness["coverage_complete"] and not geometry["truncated"]
                 and completeness["merged_assertion_claims"] == 0
                 and completeness["preserved_assertion_blocks"] == 0
                 and not completeness["quoted_assertion"]
                 and not completeness["heading_assertion"]
                 and completeness["sentence_complete_ratio"] >= 0.9
                 and numeric_table["numeric_records"] > 0
                 and numeric_table["bound_ratio"] >= 0.9
                 and len(claims) > 0)
    text_sha256 = hashlib.sha256(text.encode()).hexdigest()
    return {
        "version": FIDELITY_GATE_VERSION,
        "geometry": geometry, "completeness": completeness,
        "numeric_table": numeric_table,
        "decomposition": {"extraction": extraction, "structural": structural,
                          "reasoning": None},  # reasoning scored vs labels, not self-assessed
        "gate_pass": gate_pass, "text_sha256": text_sha256,
        "admissible_rank": "proven_or_conditional" if gate_pass else "potential_only",
    }

def gate_findings(discovery_result, gate):
    """Invariant ranking: gate failure demotes, never upgrades."""
    proven = [p for p in discovery_result.get("proof_objects", []) if p.get("verdict") == "proven_violated"]
    cond = [f for f in discovery_result.get("aggregate_findings", []) if f.get("classification") == "CONDITIONAL_INCOMPATIBILITY"]
    if isinstance(gate, dict) and gate.get("gate_pass") is True:
        return {"proven_admissible": len(proven), "conditional_admissible": len(cond), "demoted": 0}
    return {"proven_admissible": 0, "conditional_admissible": 0, "demoted": len(proven) + len(cond)}
