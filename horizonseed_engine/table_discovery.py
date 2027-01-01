"""Discover conservative comparisons in layout-preserving text tables.

Only aligned, explicit fiscal-year and actual/estimate/target columns are
recognized. Differences between plans and actuals are variance candidates.
"""
from fractions import Fraction
from hashlib import sha256
import re
from .table_semantics import assess_cells
from .table_geometry import align_row

VERSION = "layout-table-discovery/2"
YEAR = re.compile(r"\bFY\s+(\d{4})\b", re.I)
ROLE = re.compile(r"\b(actual|estimate|target|forecast)\b", re.I)
CELL = re.compile(r"(?P<currency>\$)?(?P<number>[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?P<percent>%)?$")
GAP = re.compile(r"[ \t]{2,}")
SUPERSCRIPTS = "¹²³⁴⁵⁶⁷⁸⁹"
MODIFIER = re.compile(r"\b(?:revised|restated|rebased|excluding|except|provisional)\b", re.I)


def _ref(doc, start, end):
    quote = doc.text[start:end]
    return {"doc_id": doc.doc_id, "page": doc.page_of(start), "start": start,
            "end": end, "quote": quote, "quote_sha256": sha256(quote.encode()).hexdigest()}


def _cells(line):
    return [part.strip() for part in GAP.split(line.strip())]


def _cell(raw):
    raw = raw.rstrip(SUPERSCRIPTS)
    negative = raw.startswith("(") and raw.endswith(")")
    match = CELL.fullmatch(raw[1:-1] if negative else raw)
    if not match or (negative and match["number"].startswith(("+", "-"))):
        return None
    value = Fraction(match["number"].replace(",", ""))
    return (-value if negative else value, "$" if match["currency"] else "%" if match["percent"] else None)


def _context(doc, lines, index):
    fields = dict.fromkeys(("institution", "definition", "denominator", "basis"))
    overrides, refs = {}, []
    for start, line in reversed(lines[max(0, index - 10):index]):
        if doc.page_of(start) != doc.page_of(lines[index][0]):
            break
        if not line.strip():
            continue
        match = re.match(r"\s*(?:(Actual|Estimate|Target|Forecast)\s+)?"
                         r"(Institution|Definition|Denominator|Basis):\s*(\S.+)", line, re.I)
        if not match:
            break
        role, field, value = match[1], match[2].lower(), match[3].strip()
        target = overrides.setdefault(role.lower(), {}) if role else fields
        target[field] = value
        refs.append(_ref(doc, start, start + len(line)))
    return fields, overrides, refs


def _notes(doc, lines):
    notes = {}
    for start, line in lines:
        match = re.match(r"\s*([1-9¹²³⁴⁵⁶⁷⁸⁹])(?:[.)]|\s+|(?=[A-Z]))\s*(\S.+)", line)
        if match:
            marker = match[1].translate(str.maketrans(SUPERSCRIPTS, "123456789"))
            notes.setdefault((doc.page_of(start), marker), []).append(_ref(doc, start, start + len(line)))
    return notes


def discover_tables(doc):
    """Return observations and abstentions without inferring missing columns."""
    lines, offset = [], 0
    for raw in doc.text.splitlines(keepends=True):
        lines.append((offset, raw.rstrip("\r\n\f")))
        offset += len(raw)
    notes = _notes(doc, lines)
    observations, abstentions, comparisons, evaluated = [], [], [], []
    i = 0
    while i + 1 < len(lines):
        hstart, years_line = lines[i]
        year_matches = list(YEAR.finditer(years_line))
        years = [m[1] for m in year_matches]
        rstart, roles_line = lines[i + 1]
        role_matches = list(ROLE.finditer(roles_line))
        roles = [m[1].lower() for m in role_matches]
        if (len(years) < 2 or len(roles) != len(years)
                or doc.page_of(hstart) != doc.page_of(rstart)
                or any(abs((y.start() + y.end()) - (r.start() + r.end())) > 10
                       for y, r in zip(year_matches, role_matches))):
            i += 1
            continue
        header = _ref(doc, hstart, rstart + len(roles_line))
        table_id = f"table:{doc.doc_id}:{hstart}"
        context, overrides, context_refs = _context(doc, lines, i)
        i += 2
        while i < len(lines):
            start, line = lines[i]
            if not line.strip() or YEAR.search(line) or doc.page_of(start) != doc.page_of(hstart):
                break
            cells = _cells(line)
            if len(cells) != len(years) + 1:
                i += 1
                continue
            label, raw_values = cells[0], cells[1:]
            line_label = label
            if not label or not all(_cell(v) or v.upper() in ("NA", "N/A", "—", "-")
                                    for v in raw_values):
                i += 1
                continue
            row_start = start
            # Layout extraction can wrap a row label onto the preceding line.
            # Reattach only an adjacent long label at the same indentation.
            if i > 0:
                previous_start, previous = lines[i - 1]
                prior = previous.strip()
                if (len(prior) > 15 and len(_cells(previous)) == 1
                        and len(previous) - len(previous.lstrip()) == len(line) - len(line.lstrip())
                        and doc.page_of(previous_start) == doc.page_of(start)):
                    label = prior + " " + label
                    row_start = previous_start
            row = _ref(doc, row_start, start + len(line))
            mark = re.search(r"[A-Za-z]([1-9¹²³⁴⁵⁶⁷⁸⁹])$", label)
            marked = bool(mark)
            row_marker = mark[1].translate(str.maketrans(SUPERSCRIPTS, "123456789")) if mark else None
            row_id = f"{table_id}:row:{row_start}"
            row_obs = []
            pdf_geometry = doc.extraction_method == "pdftotext_layout"
            boxes = (align_row(doc.page_words.get(doc.page_of(start), []), label, raw_values, years, roles)
                     if pdf_geometry else None)
            cursor = line.find(line_label) + len(line_label)
            for col, (year, role, raw) in enumerate(zip(years, roles, raw_values)):
                pos = line.find(raw, cursor)
                cursor = pos + len(raw)
                parsed = _cell(raw)
                if not parsed:
                    continue
                value, unit = parsed
                oid = f"{row_id}:column:{col}"
                markers = [m for m in (row_marker, raw[-1].translate(str.maketrans(SUPERSCRIPTS, "123456789"))
                                       if raw[-1] in SUPERSCRIPTS else None) if m]
                note_refs = [ref for m in markers for ref in notes.get((doc.page_of(start), m), [])]
                header_cell = [_ref(doc, hstart + year_matches[col].start(), hstart + year_matches[col].end()),
                               _ref(doc, rstart + role_matches[col].start(), rstart + role_matches[col].end())]
                modifiers = sorted(set(MODIFIER.findall(label + " " + roles_line)))
                obs = {"id": oid, "metric": label, "year": int(year), "role": role,
                       "table_id": table_id, "row_id": row_id, "column_id": f"{table_id}:column:{col}",
                       "column_index": col, **context, **overrides.get(role, {}),
                       "value": str(value), "unit": unit, "footnote_marker": bool(markers),
                       "footnotes": note_refs, "footnote_markers": markers,
                       "qualifiers": modifiers, "context_evidence": context_refs, "column_header_evidence": header_cell,
                       "geometry_required": pdf_geometry, "geometry_matched": boxes is not None,
                       "geometry": ({"page": doc.page_of(start), "coordinate_system": "poppler_points_top_left",
                                     **boxes[col]} if boxes else None),
                       "row_evidence": row, "header_evidence": header,
                       "value_evidence": _ref(doc, start + pos, start + cursor)}
                observations.append(obs)
                row_obs.append(obs)
            for a in row_obs:
                plans = [b for b in row_obs if b["role"] in ("estimate", "target", "forecast")]
                if a["role"] == "actual" and plans and not any(b["year"] == a["year"] for b in plans):
                    abstentions.append({"observation_ids": [a["id"]], "metric": label,
                                        "year": a["year"], "reason": "no matching period",
                                        "evidence": [row, header]})
                for b in row_obs:
                    if a["role"] != "actual" or b["role"] not in ("estimate", "target", "forecast") or a["year"] != b["year"]:
                        continue
                    semantic = assess_cells(a, b)
                    pair = {"observation_ids": [a["id"], b["id"]], "metric": label,
                            "year": a["year"], "evidence": [row, header],
                            "cell_evidence": [a["value_evidence"], b["value_evidence"]],
                            "header_cell_evidence": [a["column_header_evidence"], b["column_header_evidence"]],
                            "cell_geometry": [a["geometry"], b["geometry"]],
                            "context_evidence": context_refs,
                            "semantic_assessment": semantic}
                    if semantic["blockers"]:
                        reason = ("footnote review required" if "footnote_review_required" in semantic["blockers"]
                                  else "unit not explicit" if "missing_or_different_unit" in semantic["blockers"]
                                  else ", ".join(semantic["blockers"]))
                        abstentions.append({**pair, "reason": reason})
                        continue
                    # Equal values are not a variance and must not enter the
                    # comparison graph or adversarial queue.
                    if a["value"] == b["value"]:
                        continue
                    evaluated.append(pair)
                    comparisons.append({**pair, "status": "CANDIDATE", "kind": "plan_actual_variance",
                            "actual": a["value"], "planned": b["value"], "unit": a["unit"],
                            "difference": str(Fraction(a["value"]) - Fraction(b["value"])),
                            "compatibility": "INDETERMINATE", "mechanism": None,
                            "consequence": None, "counterevidence": [
                                "An estimate or target can differ from an actual without contradiction."],
                            "assumptions": ["Columns and row share the same measure definition."],
                            "ceiling": "candidate_only"})
            i += 1
        i += 1
    return {"version": VERSION, "observations": observations, "comparisons": comparisons,
            "abstentions": abstentions, "evaluated_pairs": evaluated}
