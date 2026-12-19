"""Unified proof eligibility (Progress 282, v236).

One authoritative contract for every proof-producing entrypoint
(run_bridge, run_discovery, build_analyst_queue, aggregate findings):

  A finding may carry a PROVEN label only if the Document Fidelity
  Gate passes for every document its evidence comes from. A missing
  gate is a failed gate (default-deny). The gate can only demote:
  proven_violated -> potential_violation, queue PROVEN -> POTENTIAL,
  PROVEN_INFEASIBILITY -> CONDITIONAL_INCOMPATIBILITY. It never
  promotes, and demotion is recorded on the finding itself so no
  downstream layer can silently re-upgrade it.
"""

ELIGIBILITY_VERSION = "proof-eligibility/1.0.0-progress282-v236"


def _gate_ok(gate):
    return isinstance(gate, dict) and gate.get("gate_pass") is True


def eligibility(gates_by_doc, doc_ids):
    """(eligible, failed_doc_ids). Missing gate == failed gate."""
    gates = gates_by_doc if isinstance(gates_by_doc, dict) else {}
    docs = [d for d in dict.fromkeys(doc_ids or []) if isinstance(d, str)]
    if not docs:
        return False, []
    failed = [d for d in docs if not _gate_ok(gates.get(d))]
    return not failed, failed


def _proof_doc_ids(proof):
    docs = []
    for ref in proof.get("evidence_refs") or []:
        if isinstance(ref, dict) and isinstance(ref.get("doc_id"), str):
            docs.append(ref["doc_id"])
    return docs


def apply_to_proofs(proofs, gates_by_doc):
    """Demote proven proofs whose evidence docs fail the gate.
    Mutates copies' verdict fields in place (callers own the list);
    returns audit dict."""
    audit = {"version": ELIGIBILITY_VERSION, "demoted_proofs": []}
    for proof in proofs or []:
        if not isinstance(proof, dict) or proof.get("verdict") != "proven_violated":
            continue
        ok, failed = eligibility(gates_by_doc, _proof_doc_ids(proof))
        proof["fidelity_eligibility"] = {
            "eligible": ok, "failed_doc_ids": failed,
            "version": ELIGIBILITY_VERSION}
        if not ok:
            proof["verdict"] = "potential_violation"
            proof["unresolved_obligations"] = list(
                proof.get("unresolved_obligations") or []) + [
                "fidelity_gate_failed"]
            proof["downgrade_evidence"] = list(
                proof.get("downgrade_evidence") or []) + [{
                "obligation": "fidelity_gate_failed",
                "basis": "document fidelity gate did not pass for: "
                         + (", ".join(failed) or "unknown evidence docs")}]
            audit["demoted_proofs"].append(proof.get("verdict_id"))
    return audit


def apply_to_queue(queue, gates_by_doc):
    audit = {"version": ELIGIBILITY_VERSION, "demoted_queue_items": []}
    for item in queue or []:
        if not isinstance(item, dict) or item.get("classification") != "PROVEN":
            continue
        docs = [e.get("doc_id") for e in item.get("evidence") or []
                if isinstance(e, dict)]
        ok, failed = eligibility(gates_by_doc, docs)
        item["fidelity_eligibility"] = {
            "eligible": ok, "failed_doc_ids": failed,
            "version": ELIGIBILITY_VERSION}
        if not ok:
            item["classification"] = "POTENTIAL"
            item["tier"] = "P2"
            arith = item.setdefault("arithmetic", {})
            if isinstance(arith, dict):
                arith.setdefault("demotion_flags", []).append(
                    "fidelity_gate_failed")
            audit["demoted_queue_items"].append(item.get("queue_id"))
    return audit


def apply_to_aggregate(findings, gates_by_doc, doc_of_proposition=None):
    """PROVEN_INFEASIBILITY demotes to CONDITIONAL when any evidence
    document fails. Conditional findings are annotated, not removed."""
    audit = {"version": ELIGIBILITY_VERSION, "demoted_aggregate": []}
    for finding in findings or []:
        if not isinstance(finding, dict):
            continue
        docs = []
        if callable(doc_of_proposition):
            props = list(finding.get("demand_propositions") or []) + [
                finding.get("capacity_proposition")]
            docs = [doc_of_proposition(p) for p in props if p]
        ok, failed = eligibility(gates_by_doc, docs)
        finding["fidelity_eligibility"] = {
            "eligible": ok, "failed_doc_ids": failed,
            "version": ELIGIBILITY_VERSION}
        if not ok and finding.get("classification") == "PROVEN_INFEASIBILITY":
            finding["classification"] = "CONDITIONAL_INCOMPATIBILITY"
            finding.setdefault("assumptions", []).append(
                "document fidelity gate did not pass; proven label demoted")
            audit["demoted_aggregate"].append(finding.get("finding_id"))
    return audit
