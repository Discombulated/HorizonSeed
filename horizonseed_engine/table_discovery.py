"""Discover conservative comparisons in layout-preserving text tables.

Only aligned, explicit fiscal-year and actual/estimate/target columns are
recognized. Differences between plans and actuals are variance candidates.
"""
from fractions import Fraction
from hashlib import sha256
import re

VERSION = "layout-table-discovery/1"
YEAR = re.compile(r"\bFY\s+(\d{4})\b", re.I)
ROLE = re.compile(r"\b(actual|estimate|target|forecast)\b", re.I)
CELL = re.compile(r"(?P<currency>\$)?(?P<number>[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?P<percent>%)?$")
GAP = re.compile(r"[ \t]{2,}")


def _ref(doc, start, end):
    quote = doc.text[start:end]
    return {"doc_id": doc.doc_id, "page": doc.page_of(start), "start": start,
            "end": end, "quote": quote, "quote_sha256": sha256(quote.encode()).hexdigest()}


def _cells(line):
    return [part.strip() for part in GAP.split(line.strip())]


def _cell(raw):
    negative = raw.startswith("(") and raw.endswith(")")
    match = CELL.fullmatch(raw[1:-1] if negative else raw)
    if not match or (negative and match["number"].startswith(("+", "-"))):
        return None
    value = Fraction(match["number"].replace(",", ""))
    return (-value if negative else value, "$" if match["currency"] else "%" if match["percent"] else None)


def discover_tables(doc):
    """Return observations and abstentions without inferring missing columns."""
    lines, offset = [], 0
    for raw in doc.text.splitlines(keepends=True):
        lines.append((offset, raw.rstrip("\r\n\f")))
        offset += len(raw)
    observations, abstentions, comparisons = [], [], []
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
            marked = bool(re.search(r"[A-Za-z][0-9¹²³⁴⁵⁶⁷⁸⁹]+$", label))
            row_obs = []
            cursor = line.find(line_label) + len(line_label)
            for year, role, raw in zip(years, roles, raw_values):
                pos = line.find(raw, cursor)
                cursor = pos + len(raw)
                parsed = _cell(raw)
                if not parsed:
                    continue
                value, unit = parsed
                oid = f"table:{doc.doc_id}:{start}:{len(row_obs)}"
                obs = {"id": oid, "metric": label, "year": int(year), "role": role,
                       "value": str(value), "unit": unit, "footnote_marker": marked,
                       "row_evidence": row, "header_evidence": header,
                       "value_evidence": _ref(doc, start + pos, start + cursor)}
                observations.append(obs)
                row_obs.append(obs)
            for a in row_obs:
                for b in row_obs:
                    if a["role"] != "actual" or b["role"] not in ("estimate", "target", "forecast") or a["year"] != b["year"]:
                        continue
                    reason = ("footnote review required" if marked else "unit not explicit" if not a["unit"]
                              or a["unit"] != b["unit"] else None)
                    pair = {"observation_ids": [a["id"], b["id"]], "metric": label,
                            "year": a["year"], "evidence": [row, header]}
                    if reason:
                        abstentions.append({**pair, "reason": reason})
                    elif a["value"] != b["value"]:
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
            "abstentions": abstentions}
