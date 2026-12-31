"""Bounded arithmetic on explicitly annotated text. Outputs are candidates only.

Annotations describe interpretation and are not independently verified here.
PDF and OCR output must not be relabelled as original text.
"""
from datetime import date
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re

VERSION = "numeric-review/1"
BASIS = ("subject", "metric", "definition", "scope", "period")


def _digest(data):
    return sha256(data).hexdigest()


def _fraction(value):
    if not isinstance(value, str) or not re.fullmatch(r"[+-]?\d+(?:\.\d+)?", value):
        raise ValueError("value must be a decimal string")
    if len(value) > 40:
        raise ValueError("numeric value too long")
    return Fraction(value)


def _render(value):
    return str(value.numerator) if value.denominator == 1 else str(value)


def _load_claim(claim, sources):
    if not isinstance(claim, dict):
        raise ValueError("invalid claim")
    for key in ("id", "unit", *BASIS):
        if not isinstance(claim.get(key), str) or not claim[key].strip():
            raise ValueError("missing " + key)
    if claim.get("qualifier_review") != "reviewed" or not isinstance(claim.get("qualifiers"), list):
        raise ValueError("qualifiers unresolved")
    if any(not isinstance(q, str) or not q.strip() for q in claim["qualifiers"]):
        raise ValueError("invalid qualifier")
    value = _fraction(claim.get("value"))
    evidence = claim.get("evidence")
    if not isinstance(evidence, dict):
        raise ValueError("missing evidence source")
    source_id = evidence.get("source_id")
    if not isinstance(source_id, str) or source_id not in sources:
        raise ValueError("missing evidence source")
    source = sources[source_id]
    start, end = evidence.get("start"), evidence.get("end")
    if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(source):
        raise ValueError("invalid evidence offsets")
    quote = evidence.get("quote")
    if quote != source[start:end]:
        raise ValueError("evidence quote mismatch")
    token, unit = re.escape(claim["value"]), re.escape(claim["unit"])
    if not re.search(r"(?<![\w.+-])" + token + r"\s*" + unit + r"(?![\w%])", quote):
        raise ValueError("value and unit not paired in evidence")
    return value


def _same(claims, fields):
    for field in fields:
        if any(c[field] != claims[0][field] for c in claims[1:]):
            raise ValueError("incomparable " + field)
    if any(c["qualifiers"] != claims[0]["qualifiers"] for c in claims[1:]):
        raise ValueError("incomparable qualifiers")


def _compare(spec, claims, values):
    if not isinstance(spec, dict):
        raise ValueError("invalid comparison record")
    kind = spec.get("kind")
    ids = spec.get("claim_ids")
    if (not isinstance(ids, list) or not ids
            or any(not isinstance(i, str) or not i for i in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("distinct claim_ids required")
    if any(i not in claims for i in ids):
        raise ValueError("unknown or unresolved claim")
    cs, vs = [claims[i] for i in ids], [values[i] for i in ids]
    if kind == "tie_out" and len(cs) == 2:
        _same(cs, (*BASIS, "unit"))
        return vs[0], vs[1], "first value compared with second"
    if kind == "sum" and len(cs) >= 3:
        _same(cs, (*BASIS, "unit"))
        parts = [c.get("component") for c in cs[1:]]
        partition = spec.get("partition_members")
        if (not spec.get("partition_id") or not isinstance(partition, list)
                or any(not isinstance(p, str) or not p for p in parts + partition)
                or len(set(parts)) != len(parts) or sorted(parts) != sorted(partition)
                or any(c.get("partition_id") != spec["partition_id"] for c in cs[1:])):
            raise ValueError("partition completeness unresolved")
        return sum(vs[1:], Fraction()), vs[0], "sum of declared components compared with total"
    if kind == "share" and len(cs) == 3:
        numerator, denominator, reported = cs
        _same(cs[:2], (*BASIS, "unit"))
        _same([denominator, reported], BASIS)
        if (reported["unit"] != "%" or not denominator.get("population")
                or numerator.get("subset_of") != denominator["population"]
                or reported.get("denominator_id") != denominator["id"]
                or vs[1] <= 0 or not 0 <= vs[0] <= vs[1]):
            raise ValueError("share basis unresolved")
        return 100 * vs[0] / vs[1], vs[2], "100 × numerator / denominator compared with reported percent"
    if kind == "pace" and len(cs) == 2:
        _same(cs, (*BASIS, "unit"))
        try:
            start, as_of, deadline = (date.fromisoformat(spec[k]) for k in ("start", "as_of", "deadline"))
        except (KeyError, TypeError, ValueError):
            raise ValueError("invalid pace dates") from None
        if (not start < as_of <= deadline or cs[1].get("as_of") != spec["as_of"]
                or any(v < 0 for v in vs)):
            raise ValueError("pace observation window unresolved")
        projected = vs[1] * Fraction((deadline - start).days, (as_of - start).days)
        return projected, vs[0], "constant daily pace projection compared with target"
    raise ValueError("unsupported comparison or operand count")


def review_file(path):
    """Read a local annotation manifest and its explicitly named original text files."""
    path = Path(path)
    raw = path.read_bytes()
    spec = json.loads(raw)
    if not isinstance(spec, dict) or spec.get("version") != VERSION:
        raise ValueError("unsupported numeric review manifest")
    sources, source_hashes, source_paths = {}, {}, {}
    source_entries = spec.get("sources", [])
    if not isinstance(source_entries, list):
        raise ValueError("sources must be a list")
    root = path.parent.resolve()
    for entry in source_entries:
        if not isinstance(entry, dict) or entry.get("kind") != "original_text":
            raise ValueError("only declared original text is accepted")
        sid, relative = entry.get("id"), entry.get("path")
        if not isinstance(sid, str) or not sid or sid in sources:
            raise ValueError("invalid or duplicate source id")
        if not isinstance(relative, str) or not relative:
            raise ValueError("source path must be a non-empty relative path")
        candidate = Path(relative)
        if candidate.is_absolute():
            raise ValueError("absolute source paths are not allowed")
        resolved = (root / candidate).resolve()
        if not resolved.is_relative_to(root):
            raise ValueError("source path escapes manifest directory")
        data = resolved.read_bytes()
        if _digest(data) != entry.get("sha256"):
            raise ValueError("source hash mismatch: " + sid)
        try:
            decoded = data.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("source is not valid UTF-8: " + sid) from None
        sources[sid], source_hashes[sid] = decoded, _digest(data)
        source_paths[sid] = relative
    claims, values, unresolved = {}, {}, []
    claim_entries = spec.get("claims", [])
    if not isinstance(claim_entries, list):
        raise ValueError("claims must be a list")
    seen = set()
    for claim in claim_entries:
        cid = claim.get("id") if isinstance(claim, dict) else None
        if not isinstance(cid, str) or not cid or cid in seen:
            raise ValueError("invalid or duplicate claim id")
        seen.add(cid)
        try:
            values[cid] = _load_claim(claim, sources)
            claims[cid] = claim
        except ValueError as exc:
            unresolved.append({"claim_id": cid, "reason": str(exc)})
    findings = []
    comparison_entries = spec.get("comparisons", [])
    if not isinstance(comparison_entries, list):
        raise ValueError("comparisons must be a list")
    for comparison in comparison_entries:
        comparison_id = comparison.get("id") if isinstance(comparison, dict) else None
        try:
            left, right, basis = _compare(comparison, claims, values)
            findings.append({"id": comparison_id, "comparison": comparison,
                             "status": "CANDIDATE" if left != right else "REJECTED",
                             "left": _render(left), "right": _render(right), "basis": basis})
        except (ValueError, TypeError) as exc:
            findings.append({"id": comparison_id, "comparison": comparison,
                             "status": "INDETERMINATE", "reason": str(exc)})
    return {"version": VERSION, "manifest_sha256": _digest(raw), "source_sha256": source_hashes,
            "source_paths": source_paths,
            "limitations": ["Interpretations and source kinds are supplied annotations, not independently verified.",
                            "No finding establishes a contradiction or proof.",
                            "Sum partitions and constant pace are declared assumptions."],
            "claims": list(claims.values()), "unresolved_claims": unresolved, "findings": findings}
