"""Progress 36: first integrated intelligence pipeline.

One reproducible path through components that were previously isolated:

  ingestion -> offline extraction -> verbatim/evidence validation
  -> claim typing -> policy graph (provenance on every node/edge)
  -> structural reasoning (kernel: logical/temporal/resource/set-level
     linear constraints, requirement cycles, objective reachability)
  -> indirect discovery (multi-hop dependency paths + hypothesis
     generation with competing compatible readings)
  -> adversarial verification (downgrade-only; no independent evidence
     exists inside one run, so nothing can be upgraded)
  -> evidence-linked output with rejected/abstained records preserved.

Honesty boundaries (do not soften):
- Controlled-fixture integration proof, NOT real-document validation.
  Extraction/typing are the existing heuristics; numeric/temporal
  structure is parsed only from explicit stated patterns below, and a
  quantity that is not stated is never defaulted.
- A kernel VIOLATED verdict means the *recorded* constraints cannot
  jointly hold under the stated assumptions; it is not a claim that a
  real policy is contradictory. Hypotheses stay candidate-only.
- No model call, no network, no historical-document tuning. The three
  Decision D / historical documents are not read here.
- Every graph element and relationship carries evidence refs back to a
  validated quote (doc, offsets, page-or-None, quote hash); elements
  without evidence are not created.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import asdict
from pathlib import Path

from .adversarial_verification import self_challenge
from .claims import structure, subject_terms
from .extraction import extract_offline
from .hypothesis_generation import EvidenceItem, content_tokens
from .ingestion import chunk_document, document_from_text
from .reasoning.constraints import LinearConstraint
from .reasoning.graph import (Edge, EdgeKind, EvidenceRef, Modality, Node,
                              NodeKind, PolicyGraph, Scope)
from .reasoning.graph_analysis import reachable
from .reasoning.kernel import ReasoningKernel
from .reasoning.temporal import DifferenceConstraint, TemporalNetwork, ZERO
from .validator import prepare_chunk, validate_occurrence
from .table_discovery import discover_tables

LIMITATIONS = [
    "Experimental integrated discovery. Development examples do not establish "
    "independent real-document validation or production readiness.",
    "Extraction and claim typing are existing heuristics; numeric and "
    "temporal structure is parsed only from explicit stated patterns. "
    "Unstated quantities/times remain UNKNOWN, never defaulted.",
    "Kernel verdicts are relative to recorded structure and stated "
    "assumptions. Hypotheses are candidate-only; adversarial "
    "verification is downgrade-only and, with no independent evidence "
    "inside one run, cannot confirm anything.",
    "No model call, no network, no tuning on historical documents.",
]

_KIND_NODE = {
    "target": NodeKind.OBJECTIVE, "commitment": NodeKind.OBJECTIVE,
    "instrument": NodeKind.INSTRUMENT, "constraint": NodeKind.CONSTRAINT,
    "assumption": NodeKind.ASSUMPTION,
}
# Explicit numeric resource statements only. "40 units of grid capacity
# in 2030"; capacity when the sentence states a limit/capacity, demand
# when it states a requirement/consumption/allocation verb.
_NUMERIC = re.compile(
    r"(-?(?:\d[\d,]*(?:\.\d+)?|\.\d+))\s*(thousand|million|billion)?\s+units?\s+of\s+"
    r"([a-z][a-z\- ]{1,40}?)"
    r"(?:\s+(?:in|by)\s+(\d{4}))?"
    r"(?:\s+(?:to|for)\s+(?:(?!\s+and\s+)[^.,;])*?)?"
    r"(?:\s+(?:in|by)\s+(\d{4}))?(?=[.,;]|\s+and\s+|$)", re.I)
_SCALE = {"thousand": 1000, "million": 1000000, "billion": 1000000000}
_NEGATED_NUMERIC = re.compile(
    r"\b(?:not|never|n't)\b[^.,;]{0,40}?\b(?:limited|capped|requires?|"
    r"allocat\w*)\b|\bno\s+(?:limit|cap|shortage)\b", re.I)
_CONDITIONAL = re.compile(
    r"^\s*(?:if|subject to|provided that)\b|\bif\b[^.]*\.?$|"
    r"\bconditional on\b", re.I)
_CAPACITY_CUE = re.compile(
    r"\b(limited to|capped at|capacity (?:is|of)|maximum of|ceiling of|"
    r"no more than)\b", re.I)
_DEMAND_CUE = re.compile(
    r"\b(requires?|consumes?|uses?|allocat\w*|delivers?|provides?|"
    r"needs?|draws?)\b", re.I)
_DEADLINE = re.compile(r"\bby\s+(\d{4})\b", re.I)
_UNAVAILABLE = re.compile(
    r"\b(?:not available|unavailable|delayed|not ready|not operational)"
    r"\s+until\s+(\d{4})\b", re.I)
_DEPENDS = re.compile(
    r"\b(?:depends? on|dependent on|requires|relies on)\s+"
    r"(?:the\s+|a\s+|an\s+)?([a-z][a-z0-9\- ]{2,80}?)(?=[.,;]|$)", re.I)


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


def _evidence(claim):
    return EvidenceRef(
        evidence_id=claim.claim_id, source_id=claim.doc_id,
        locator=f"chars {claim.start}-{claim.end}"
                + (f", page {claim.page}" if claim.page else
                   ", page unknown (no page markers)"),
        quote_hash=hashlib.sha256(claim.quote.encode()).hexdigest())


def _extract_claims(docs, l_max):
    """Ingestion already done by caller; chunk/extract/validate/type."""
    claims, validations, chunks = [], [], []
    for doc in docs:
        for chunk in chunk_document(doc):
            chunks.append(chunk)
            text = doc.text[chunk["start"]:chunk["end"]]
            prepared = prepare_chunk(text)
            for quote in extract_offline(text, l_max=l_max):
                v = validate_occurrence(text, quote, l_max=l_max,
                                        chunk_start=chunk["start"],
                                        prepared=prepared)
                validations.append({"doc_id": doc.doc_id,
                                    "chunk_id": chunk["id"],
                                    **v.to_dict()})
                if v.evidence_valid:
                    claims.append(structure(
                        f"C{len(claims)+1:04d}", doc, chunk, v))
    # Dedup overlap copies exactly as the demo pipeline does.
    seen, deduped = set(), []
    for c in sorted(claims, key=lambda c: -(c.end - c.start)):
        key = (c.doc_id, c.start, c.end)
        if key in seen:
            continue
        span = max(1, c.end - c.start)
        if any(k.doc_id == c.doc_id and
               max(0, min(k.end, c.end) - max(k.start, c.start)) >= 0.7 * span
               for k in deduped):
            continue
        seen.add(key)
        deduped.append(c)
    claims = sorted(deduped, key=lambda c: (c.doc_id, c.start))
    for i, c in enumerate(claims, 1):  # stable ids after dedup
        c.claim_id = f"C{i:04d}"
    return claims, validations, chunks


def _parse_numeric(claims):
    """Explicit demand/capacity statements; unstated parts stay absent.

    Per-number classification: the cue must be in the same clause as
    the number (a capacity cue elsewhere in the sentence does not
    reclassify a demand), and negated/conditional statements are
    recorded unparsed rather than counted at face value."""
    demands, capacities, unparsed = [], [], []
    for c in claims:
        for m in _NUMERIC.finditer(c.quote):
            raw_grouped = m.group(1)
            if "," in raw_grouped and not re.fullmatch(
                    r"-?\d{1,3}(,\d{3})+(\.\d+)?", raw_grouped):
                record_bad = {"claim_id": c.claim_id,
                              "amount": raw_grouped,
                              "resource": _slug(m.group(3)),
                              "year": None,
                              "evidence_ids": [c.claim_id],
                              "reason": "invalid thousands grouping; "
                                        "amount not parsed"}
                unparsed.append(record_bad)
                continue
            raw_amount = raw_grouped.replace(",", "")
            scale = _SCALE.get((m.group(2) or "").lower(), 1)
            from fractions import Fraction
            amount = str(Fraction(raw_amount) * scale)
            if "." in amount:
                amount = amount.rstrip("0").rstrip(".")
            year = m.group(4) or m.group(5)
            resource = _slug(re.split(r"\s+(?:to|for|and)\s+",
                                      m.group(3))[0])
            record = {"claim_id": c.claim_id, "amount": amount,
                      "resource": resource,
                      "year": int(year) if year else None,
                      "scope": list(c.scope), "qualifiers": list(_qualifiers_of(c.quote)),
                      "evidence_ids": [c.claim_id]}
            # Clause containing this number: text between , ; boundaries.
            starts = [c.quote.rfind(sep, 0, m.start())
                      for sep in (",", ";", " and ")]
            clause_start = max(starts) + (5 if max(starts) >= 0 and
                c.quote[max(starts):max(starts) + 5] == " and " else 1) \
                if max(starts) >= 0 else 0
            clause_end = len(c.quote)
            for sep in (",", ";", " and "):
                idx = c.quote.find(sep, m.end())
                if idx != -1:
                    clause_end = min(clause_end, idx)
            clause = c.quote[clause_start:clause_end]
            if re.search(r"\d\s*-\s*$", c.quote[:m.start()]):
                unparsed.append({**record, "reason":
                                 "numeric range; endpoints not counted "
                                 "as a single amount"})
            elif amount.startswith("-"):
                unparsed.append({**record, "reason":
                                 "negative numeric statement; "
                                 "not counted as demand/capacity"})
            elif _CONDITIONAL.search(c.quote) or _NEGATED_NUMERIC.search(clause):
                unparsed.append({**record, "reason":
                                 "negated or conditional numeric statement; "
                                 "not counted at face value"})
            elif _CAPACITY_CUE.search(clause):
                capacities.append(record)
            elif _DEMAND_CUE.search(clause):
                if amount == "0":
                    unparsed.append({**record, "reason":
                                     "zero demand; not counted"})
                else:
                    demands.append(record)
            else:
                unparsed.append({**record, "reason":
                                 "numeric statement with neither capacity "
                                 "nor demand cue in its clause; "
                                 "not classified"})
    return demands, capacities, unparsed


def _build_graph(claims, demands, capacities, linear_demand_keys=frozenset()):
    nodes, edges = {}, {}

    def add_node(node):
        nodes.setdefault(node.id, node)

    def add_edge(edge):
        edges.setdefault(edge.id, edge)

    for c in claims:
        ev = (_evidence(c),)
        node_id = f"claim:{c.claim_id}"
        add_node(Node(node_id, _KIND_NODE.get(c.kind, NodeKind.CLAIM),
                      label=c.quote[:120], evidence=ev,
                      attributes={"claim_kind": c.kind, "doc_id": c.doc_id,
                                  "typing_basis": c.typing_basis,
                                  "topics": tuple(c.topics)}))
        if c.actor:
            actor_id = f"actor:{_slug(c.actor)}"
            add_node(Node(actor_id, NodeKind.ACTOR, label=c.actor,
                          evidence=ev))
            kind = (EdgeKind.PURSUES if c.kind in ("target", "commitment")
                    else EdgeKind.GOVERNS)
            add_edge(Edge(f"e:{actor_id}->{node_id}:{kind.value}",
                          actor_id, node_id, kind, evidence=ev))
        for m in _DEPENDS.finditer(c.quote):
            dep_label = re.split(r"\s+and\s+", m.group(1).strip())[0]
            dep_id = f"dependency:{_slug(dep_label)}"
            add_node(Node(dep_id, NodeKind.MECHANISM,
                          label=dep_label, evidence=ev))
            # Subject resolution: a claim whose sentence subject is a
            # previously named dependency ("Imported grid transformers
            # depend on ...") attaches its dependency edge to that
            # mechanism node, so multi-hop paths exist in the graph.
            # Evidence remains the claim itself.
            source_id = node_id
            for other in claims:
                for om in _DEPENDS.finditer(other.quote):
                    olabel = re.split(r"\s+and\s+",
                                      om.group(1).strip())[0]
                    if c.quote.lower().startswith(olabel.lower()):
                        source_id = f"dependency:{_slug(olabel)}"
                        add_node(Node(source_id, NodeKind.MECHANISM,
                                      label=olabel, evidence=ev))
            add_edge(Edge(f"e:{source_id}->{dep_id}:depends_on", source_id,
                          dep_id, EdgeKind.DEPENDS_ON,
                          modality=Modality.REQUIRED, evidence=ev))
    caps_by_resource = {}
    for cap in capacities:
        caps_by_resource.setdefault(cap["resource"], []).append(cap)
    for resource, caps in caps_by_resource.items():
        rid = f"resource:{resource}"
        first = caps[0]
        attrs = {"capacity": first["amount"]}
        if first["year"]:
            attrs.update(capacity_start=first["year"],
                         capacity_end=first["year"] + 1)
        if len(caps) > 1:
            # Conflicting/tranche capacities are recorded, not hidden
            # behind first-writer-wins.
            attrs["capacity_records"] = tuple(
                f"{c['claim_id']}={c['amount']}@{c['year']}" for c in caps)
            attrs["capacity_ambiguous"] = "true"
        add_node(Node(rid, NodeKind.RESOURCE, label=resource,
                      evidence=tuple(_evidence(_claim(claims, i))
                                     for c in caps
                                     for i in c["evidence_ids"]),
                      attributes=attrs))
    for dem_index, dem in enumerate(demands):
        rid = f"resource:{dem['resource']}"
        if rid not in nodes:  # demand with no stated capacity: node only
            add_node(Node(rid, NodeKind.RESOURCE, label=dem["resource"],
                          evidence=tuple(_evidence(_claim(claims, i))
                                         for i in dem["evidence_ids"])))
        attrs = {"amount": dem["amount"]}
        if dem["year"]:
            attrs.update(start=dem["year"], end=dem["year"] + 1)
        if (dem["resource"], dem["year"]) in linear_demand_keys:
            continue  # encoded in linear constraints; no double-count
        add_edge(Edge(f"e:claim:{dem['claim_id']}:{dem_index}->{rid}:consumes",
                      f"claim:{dem['claim_id']}", rid, EdgeKind.CONSUMES,
                      evidence=tuple(_evidence(_claim(claims, i))
                                     for i in dem["evidence_ids"]),
                      attributes=attrs))
    return PolicyGraph(nodes.values(), edges.values())


def _claim(claims, claim_id):
    return next(c for c in claims if c.claim_id == claim_id)


def _linear_constraints(demands, capacities):
    """Set-level feasibility grouped by (resource, year).

    One variable per demand *record* (two statements in one claim are
    two demands, not one variable equated to both amounts). Multiple
    capacity records for one group are ambiguous -- tranches vs
    restatement cannot be distinguished -- so the group abstains
    instead of imposing each record as a separate cap."""
    constraints, groups = [], {}
    keys = sorted({(c["resource"], c["year"]) for c in capacities},
                  key=lambda k: (k[0], k[1] is None, k[1]))
    for key in keys:
        caps = [c for c in capacities
                if (c["resource"], c["year"]) == key]
        group_demands = [d for d in demands
                         if (d["resource"], d["year"]) == key]
        if not group_demands:
            continue
        gkey = f"{key[0]}@{key[1]}"
        involved = caps + group_demands
        if (key[1] is None or any(r.get("qualifiers") for r in involved)
                or any(r.get("scope") != involved[0].get("scope") for r in involved[1:])):
            groups[gkey] = {"capacity_claims": [c["claim_id"] for c in caps],
                            "demand_claims": [d["claim_id"] for d in group_demands],
                            "abstention": "period, scope or qualification unresolved"}
            continue
        if len(caps) > 1:
            groups[gkey] = {
                "capacity_claims": [c["claim_id"] for c in caps],
                "demand_claims": [d["claim_id"] for d in group_demands],
                "abstention": "multiple capacity records for one "
                              "resource/year; tranche-vs-restatement "
                              "ambiguous, no cap imposed"}
            continue
        cap = caps[0]
        groups[gkey] = {
            "capacity_claim": cap["claim_id"],
            "demand_claims": [d["claim_id"] for d in group_demands]}
        variables = []
        for i, d in enumerate(group_demands):
            dup = sum(1 for x in group_demands
                      if x["claim_id"] == d["claim_id"]) > 1
            var = f"x_{d['claim_id']}_{i}" if dup else f"x_{d['claim_id']}"
            cid = f"demand:{d['claim_id']}:{i}" if dup \
                else f"demand:{d['claim_id']}"
            variables.append(var)
            constraints.append(LinearConstraint(
                cid, {var: 1},
                "==", d["amount"], evidence_ids=tuple(d["evidence_ids"]),
                assumptions=("stated demand taken at face value",)))
        constraints.append(LinearConstraint(
            f"capacity:{cap['claim_id']}",
            {v: 1 for v in variables},
            "<=", cap["amount"], evidence_ids=tuple(cap["evidence_ids"]),
            assumptions=("demands on the same resource/year are additive",
                         "stated capacity taken at face value")))
    return constraints, groups


def _temporal_network(claims):
    """Deadline vs availability on a shared subject: delivery point must
    be <= deadline year and >= availability year."""
    constraints, links = [], []
    deadlines = [(c, int(m.group(1))) for c in claims
                 for m in [_DEADLINE.search(c.quote)]
                 if m and c.kind in ("target", "commitment")]
    unavailable = [(c, int(m.group(1))) for c in claims
                   for m in [_UNAVAILABLE.search(c.quote)] if m]
    for dc, dyear in deadlines:
        for uc, uyear in unavailable:
            shared = (content_tokens(dc.quote)
                      & content_tokens(uc.quote)) - {
                          "will", "cannot", "unavailable", "available",
                          "until", "deliver", "complete"}
            if len(shared) < 2:
                continue  # one shared stem is lexical coincidence
            point = f"delivery:{dc.claim_id}:{uc.claim_id}"
            constraints.append(DifferenceConstraint(
                f"deadline:{dc.claim_id}:{uc.claim_id}", ZERO, point, dyear,
                evidence_ids=(dc.claim_id,)))
            constraints.append(DifferenceConstraint(
                f"availability:{uc.claim_id}:{dc.claim_id}", point, ZERO,
                -uyear, evidence_ids=(uc.claim_id,)))
            links.append({"deadline_claim": dc.claim_id,
                          "availability_claim": uc.claim_id,
                          "shared_subject_terms": sorted(shared)})
    return (TemporalNetwork(constraints) if constraints else None), links


def _indirect_discoveries(graph):
    """Multi-hop dependency paths not encoded as candidate pairs:
    A depends_on B, B depends_on C  =>  A indirectly depends on C,
    with the full path and its evidence preserved."""
    discoveries = []
    dep_edges = [e for e in graph.edges if e.kind is EdgeKind.DEPENDS_ON]
    direct = {(e.source, e.target) for e in dep_edges}
    for e1 in dep_edges:
        for e2 in dep_edges:
            if e1.target != e2.source or e1.source == e2.target:
                continue
            if (e1.source, e2.target) in direct:
                continue
            discoveries.append({
                "kind": "indirect_dependency",
                "path": [e1.source, e1.target, e2.target],
                "edge_ids": [e1.id, e2.id],
                "evidence_ids": sorted(
                    {ev.evidence_id for e in (e1, e2) for ev in e.evidence}),
                "statement": (
                    f"{e1.source} indirectly depends on {e2.target} via "
                    f"{e1.target}; this relationship was not stated as a "
                    "direct pair and is a candidate for review, not a "
                    "demonstrated vulnerability."),
                "ceiling": "candidate_only_not_a_finding"})
    # Single points of failure over the dependency graph, if any.
    try:
        from .reasoning.graph_analysis import single_points_of_failure
        sources = {e.source for e in dep_edges}
        targets = {e.target for e in dep_edges} - sources
        for node_id in (single_points_of_failure(
                graph, sources, targets,
                kinds=(EdgeKind.DEPENDS_ON,)) or []):
            node = graph.node(node_id)
            discoveries.append({
                "kind": "single_point_of_failure_candidate",
                "path": [node_id], "edge_ids": [],
                "evidence_ids": sorted(
                    {ev.evidence_id for ev in node.evidence}),
                "statement": (
                    f"{node_id} is a cut vertex in the recorded "
                    "dependency graph; candidate only."),
                "ceiling": "candidate_only_not_a_finding"})
    except Exception as exc:  # recorded, never silently swallowed
        discoveries.append({
            "kind": "single_point_of_failure_check_failed",
            "path": [], "edge_ids": [], "evidence_ids": [],
            "statement": f"SPOF check failed: {type(exc).__name__}: {exc}",
            "ceiling": "candidate_only_not_a_finding"})
    return discoveries


_QUALIFIER_PATTERNS = (
    ("exception", re.compile(
        r"\b(?:except|exception|exempt\w*|other than)\b", re.I)),
    ("sequencing", re.compile(
        r"\b(?:phased|phase \d|sequenc\w*|in stages|gradually|"
        r"over time|transition)\b", re.I)),
    ("resolved", re.compile(
        r"\b(?:has been lifted|cap (?:has been )?(?:lifted|removed)|"
        r"no longer (?:limited|capped|unavailable)|resolved)\b", re.I)),
    ("conditional", re.compile(
        r"^\s*(?:if|subject to|provided that)\b|\bconditional on\b",
        re.I)),
)


def _qualifiers_of(quote):
    return tuple(name for name, pat in _QUALIFIER_PATTERNS
                 if pat.search(quote))


def _period_of(claim, years):
    ts = claim.time_scope or {}
    lo = ts.get("start_year") or ts.get("deadline_year") or ts.get("year")
    hi = ts.get("end_year") or ts.get("lift_year") or lo
    if lo:
        return (int(lo), int(hi or lo))
    return (min(years), max(years)) if years else None


def _evidence_pool(claims):
    pool = []
    for c in claims:
        years = c.years or []
        pool.append(EvidenceItem(
            evidence_id=c.claim_id, quote=c.quote, source_id=c.doc_id,
            kind=c.kind if c.kind in (
                "commitment", "target", "constraint", "instrument",
                "observation", "explanation", "assumption") else "unknown",
            actor=c.actor, scopes=tuple(c.scope),
            period=_period_of(c, years),
            topics=tuple(c.topics),
            qualifiers=_qualifiers_of(c.quote),
            polarity=(-1 if c.polarity == "negative"
                      else 1 if c.polarity == "positive" else 0),
            verified=True, span=(c.start, c.end)))
    return pool


def _table_graph(graph, table):
    def ref(e):
        eid = f"span:{e['doc_id']}:{e['start']}:{e['end']}"
        return EvidenceRef(eid, e["doc_id"], f"chars {e['start']}-{e['end']}"
                           + (f", page {e['page']}" if e["page"] else ""), e["quote_sha256"])

    nodes, edges = list(graph.nodes), list(graph.edges)
    linked = {oid for pair in table["evaluated_pairs"] for oid in pair["observation_ids"]}
    for o in table["observations"]:
        if o["id"] not in linked:
            continue  # Retain unpaired observations in the table ledger.
        evidence = [o["row_evidence"], o["header_evidence"], o["value_evidence"],
                    *o["column_header_evidence"], *o["context_evidence"], *o["footnotes"]]
        refs = {ref(e).evidence_id: ref(e) for e in evidence}
        attrs = {k: o[k] for k in ("value", "unit", "year", "role", "table_id", "row_id", "column_id",
                                    "metric", "institution", "definition", "denominator", "basis",
                                    "qualifiers", "footnote_marker", "geometry_required", "geometry_matched")}
        nodes.append(Node(o["id"], NodeKind.TABLE_CELL, label=o["metric"],
                          evidence=tuple(refs.values()), attributes=attrs))
    for i, pair in enumerate(table["evaluated_pairs"]):
        a, b = pair["observation_ids"]
        edges.append(Edge(f"table-comparison:{i}", a, b, EdgeKind.COMPARES_WITH,
                          evidence=tuple(ref(e) for e in pair["evidence"]),
                          attributes={"status": "candidate", "kind": "plan_actual_variance"}))
    return PolicyGraph(nodes, edges)


def _finding_records(claims, kernel, discoveries, hypotheses, challenges, table, table_challenges):
    by_id = {c.claim_id: c for c in claims}
    challenge_by_id = {r["hypothesis_id"]: r for r in challenges}

    def evidence(ids):
        return [{"claim_id": c.claim_id, "doc_id": c.doc_id, "page": c.page,
                 "start": c.start, "end": c.end, "quote": c.quote,
                 "quote_sha256": hashlib.sha256(c.quote.encode()).hexdigest()}
                for cid in ids if (c := by_id.get(cid)) is not None]

    out = []
    for f in kernel["findings"]:
        if f["verdict"] != "violated":
            continue
        refs = evidence(f["evidence_ids"])
        if not refs or len(refs) != len(set(f["evidence_ids"])):
            continue
        evidence_claims = [by_id[cid] for cid in f["evidence_ids"]]
        scope_known = (all(c.scope for c in evidence_claims)
                       and len({tuple(c.scope) for c in evidence_claims}) == 1
                       and len({c.doc_id for c in evidence_claims}) == 1)
        conditional_scope = f["rule_id"] == "constraint.feasibility" and not scope_known
        opposing = sorted({cid for h in hypotheses
                           if set(h["supporting_ids"]) & set(f["evidence_ids"])
                           for cid in h["opposing_ids"] if cid not in f["evidence_ids"]})
        consequence = ("At least one recorded allocation would exceed the available "
                       "capacity if the demands are simultaneous and additive."
                       if f["rule_id"] == "constraint.feasibility" else None)
        out.append({"kind": f["rule_id"], "status": "INDETERMINATE" if conditional_scope else "CANDIDATE",
                    "discovery": f["explanation"], "evidence": refs,
                    "interpretation": "Recorded constraints under the listed assumptions",
                    "compatibility": "INDETERMINATE" if conditional_scope else "incompatible_under_assumptions",
                    "mechanism": f["derivation"], "consequence": consequence,
                    "assumptions": f["assumptions"] + (["Common scope is not established."] if conditional_scope else []),
                    "counterevidence": ["Unrecorded exceptions or non-additive demands may change the result."],
                    "counterevidence_refs": evidence(opposing),
                    "ceiling": "candidate_only"})
    for d in discoveries:
        refs = evidence(d.get("evidence_ids", []))
        if d.get("kind") == "indirect_dependency" and refs:
            out.append({"kind": d["kind"], "status": "CANDIDATE", "discovery": d["statement"],
                        "evidence": refs, "interpretation": "Recorded dependency path",
                        "compatibility": "INDETERMINATE", "mechanism": d["path"],
                        "consequence": None, "assumptions": ["Dependency labels refer to the same entity."],
                        "counterevidence": ["Alternative dependencies or exceptions may break the path."],
                        "ceiling": "candidate_only"})
    for h in hypotheses:
        if h["status"] != "candidate":
            continue
        refs = evidence(h["supporting_ids"] + h["opposing_ids"])
        challenge = challenge_by_id.get(h["hypothesis_id"], {})
        out.append({"kind": h["kind"], "status": "INDETERMINATE",
                    "discovery": h["statement"], "evidence": refs,
                    "interpretation": h["link_basis"], "compatibility": "INDETERMINATE",
                    "mechanism": None, "consequence": None, "assumptions": h["uncertainty"],
                    "counterevidence": challenge.get("challenges", []), "ceiling": "candidate_only"})
    table_checks = {f["detail"]["comparison_id"]: f for f in kernel["findings"]
                    if f["rule_id"] == "table.plan_actual_variance"}
    checked = {c["hypothesis_id"]: c for c in table_challenges}
    for pair in table["comparisons"]:
        f = next((v for v in table_checks.values()
                  if v["subject_ids"] == pair["observation_ids"]), None)
        if not f:
            continue
        cid = f["detail"]["comparison_id"]
        challenge = checked.get(cid, {})
        detail = f["detail"]
        status = "REJECTED" if challenge.get("verdict") == "refuted_as_stated" else "CANDIDATE"
        out.append({"kind": pair["kind"], "status": status, "discovery": pair["metric"],
                    "evidence": pair["evidence"], "cell_evidence": pair["cell_evidence"],
                    "header_cell_evidence": pair["header_cell_evidence"],
                    "cell_geometry": pair["cell_geometry"],
                    "context_evidence": pair["context_evidence"],
                    "comparison_id": cid, "interpretation": "Actual versus plan for one fiscal year",
                    "compatibility": "INDETERMINATE", "mechanism": None, "consequence": None,
                    "calculation": {k: detail[k] for k in ("actual", "planned", "difference", "unit") if k in detail},
                    "semantic_assessment": pair["semantic_assessment"],
                    "discrepancy": False, "challenge": challenge,
                    "assumptions": pair["assumptions"], "counterevidence": pair["counterevidence"],
                    "ceiling": "candidate_only"})
    return out


def run_integrated(documents, *, l_max=500):
    """documents: iterable of (name, text) pairs or ingested Documents.

    Returns a JSON-serialisable dict; every stage's records, including
    rejected validations and abstentions, are preserved.
    """
    if isinstance(l_max, bool) or not isinstance(l_max, int) or l_max <= 0:
        raise ValueError("l_max must be a positive int")
    if isinstance(documents, (str, bytes)) or documents is None:
        raise ValueError("documents must be an iterable of (name, text) "
                         "pairs or Documents")
    taken, docs = set(), []
    for item in documents:
        if isinstance(item, (tuple, list)):
            if len(item) != 2 or not all(
                    isinstance(x, str) for x in item):
                raise ValueError("document pair must be (name: str, "
                                 "text: str)")
            docs.append(document_from_text(item[0], item[1], taken))
        elif hasattr(item, "text") and hasattr(item, "doc_id"):
            docs.append(item)
        else:
            raise ValueError(f"unsupported document item: {type(item)}")
    if len({d.doc_id for d in docs}) != len(docs):
        raise ValueError("duplicate document id")
    claims, validations, chunks = _extract_claims(docs, l_max)
    table = {"version": "layout-table-discovery/2", "observations": [],
             "comparisons": [], "abstentions": [], "evaluated_pairs": []}
    for doc in docs:
        found = discover_tables(doc)
        for key in ("observations", "comparisons", "abstentions", "evaluated_pairs"):
            table[key].extend(found[key])
    demands, capacities, unparsed_numeric = _parse_numeric(claims)
    linear, numeric_groups = _linear_constraints(demands, capacities)
    linear_keys = {(g.rsplit("@", 1)[0],
                    None if g.rsplit("@", 1)[1] == "None"
                    else int(g.rsplit("@", 1)[1]))
                   for g, rec in numeric_groups.items()
                   if "capacity_claim" in rec}
    graph = _build_graph(claims, demands, capacities,
                         linear_demand_keys=linear_keys)
    graph = _table_graph(graph, table)
    temporal, temporal_links = _temporal_network(claims)
    # CONSUMES edges exist only for demands not encoded linearly, so
    # graph derivation cannot double-count a linear group, and
    # ambiguous/mismatched groups still get their UNKNOWN finding.
    kernel_report = ReasoningKernel(
        graph, temporal=temporal, linear_constraints=linear,
        derive_resources_from_graph=False).run()
    discoveries = _indirect_discoveries(graph)
    pool = _evidence_pool(claims)
    challenged = self_challenge(pool)  # empty pool -> explicit abstention
    hypotheses = [h.to_dict() for h, _ in challenged]
    adversarial = [r.to_dict() for _, r in challenged]
    from .adversarial_verification import challenge_table_comparisons
    table_challenges = challenge_table_comparisons(graph, kernel_report.findings)
    intelligence = _finding_records(claims, kernel_report.to_dict(), discoveries,
                                    hypotheses, adversarial, table, table_challenges)
    rejected = [v for v in validations if not v["evidence_valid"]]
    abstentions = [h for h in hypotheses if h["status"] == "abstain"]
    return {
        "pipeline": "progress36_integrated_intelligence",
        "limitations": LIMITATIONS,
        "documents": [{**d.provenance(), "source_path": Path(d.source_path).name} for d in docs],
        "source_interpretation": {"status": "unreviewed", "release_eligible": False,
                                  "note": "Source layout, qualifiers and meaning require review."},
        "chunks": chunks,
        "validations": validations,
        "rejected_validations": rejected,
        "claims": [c.to_dict() for c in claims],
        "numeric": {"demands": demands, "capacities": capacities,
                    "unparsed": unparsed_numeric, "groups": numeric_groups},
        "table_discovery": table,
        "intelligence_findings": intelligence,
        "temporal_links": temporal_links,
        "graph": {**graph.to_dict(), "content_hash": graph.content_hash()},
        "kernel": kernel_report.to_dict(),
        "discoveries": discoveries,
        "hypotheses": hypotheses,
        "adversarial": adversarial,
        "table_adversarial": table_challenges,
        "abstentions": abstentions,
        "counts": {
            "documents": len(docs), "chunks": len(chunks),
            "validations": len(validations),
            "rejected_validations": len(rejected),
            "claims": len(claims),
            "graph_nodes": len(graph.nodes),
            "graph_edges": len(graph.edges),
            "kernel_findings": len(kernel_report.findings),
            "kernel_summary": kernel_report.summary,
            "discoveries": len(discoveries),
            "intelligence_findings": len(intelligence),
            "table_observations": len(table["observations"]),
            "hypotheses": len(hypotheses),
            "abstentions": len(abstentions),
        },
    }


__all__ = ["run_integrated", "LIMITATIONS"]
