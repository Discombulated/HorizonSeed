"""Kernel checks for typed table-cell comparisons. Variance is not contradiction."""
from fractions import Fraction

from ..table_semantics import assess_cells
from .graph import EdgeKind, NodeKind
from .types import Finding, Verdict


def check_table_comparisons(graph):
    findings = []
    for edge in graph.edges:
        if edge.kind != EdgeKind.COMPARES_WITH:
            continue
        a, b = graph.node(edge.source), graph.node(edge.target)
        aa, bb = dict(a.attributes), dict(b.attributes)
        assessment = assess_cells(aa, bb)
        if a.kind != NodeKind.TABLE_CELL or b.kind != NodeKind.TABLE_CELL:
            assessment["blockers"].append("not_table_cells")
            assessment["status"] = "INDETERMINATE"
        refs = tuple(sorted({e.evidence_id for n in (a, b) for e in n.evidence}))
        detail = {"comparison_id": edge.id, "actual_cell": a.id, "planned_cell": b.id,
                  "assessment": assessment["status"], "blockers": assessment["blockers"],
                  "unknown_fields": assessment["unknown_fields"]}
        derivation = ()
        if not assessment["blockers"]:
            try:
                actual, planned = Fraction(aa["value"]), Fraction(bb["value"])
                detail.update(actual=str(actual), planned=str(planned), difference=str(actual - planned),
                              unit=aa["unit"], comparison_kind="plan_actual_variance")
                derivation = (f"{actual} - {planned} = {actual - planned} {aa['unit']}",)
            except (KeyError, ValueError, TypeError, ZeroDivisionError):
                detail["blockers"] = ["invalid_numeric_value"]
        findings.append(Finding("table.plan_actual_variance", Verdict.UNKNOWN, (a.id, b.id),
                                "Plan and actual have different roles; variance alone cannot establish inconsistency.",
                                ("Table-local associations require source review.",), refs,
                                derivation=derivation, detail=detail))
    return findings
