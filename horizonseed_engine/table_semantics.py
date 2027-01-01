"""Conservative table-local comparability. Missing meaning stays unknown."""


def assess_cells(actual, planned):
    """Assess typed cell attributes before computing any difference."""
    blockers = []
    for key in ("table_id", "row_id", "metric", "year", "unit"):
        if actual.get(key) in (None, "") or actual.get(key) != planned.get(key):
            blockers.append("missing_or_different_" + key)
    if actual.get("role") != "actual" or planned.get("role") not in ("estimate", "target", "forecast"):
        blockers.append("unsupported_roles")
    for key in ("institution", "definition", "denominator", "basis"):
        a, b = actual.get(key), planned.get(key)
        if a in (None, "") or b in (None, ""):
            blockers.append("missing_" + key)
        elif a != b:
            blockers.append("different_" + key)
    if (actual.get("footnotes") or planned.get("footnotes") or actual.get("footnote_marker")
            or planned.get("footnote_marker")):
        blockers.append("footnote_review_required")
    if actual.get("qualifiers") or planned.get("qualifiers"):
        blockers.append("qualifier_review_required")
    if any(c.get("geometry_required") and not c.get("geometry_matched") for c in (actual, planned)):
        blockers.append("unresolved_pdf_geometry")
    unknown = [k for k in ("institution", "definition", "denominator", "basis")
               if actual.get(k) is None or planned.get(k) is None]
    return {"status": "INDETERMINATE" if blockers else "TABLE_LOCAL_VARIANCE",
            "blockers": blockers, "unknown_fields": unknown,
            "discrepancy_eligible": False}
