"""Structural policy graph (Progress 30).

A typed, scoped, evidence-carrying graph of what a policy *says its
machinery is*: actors pursue objectives, instruments enable mechanisms,
mechanisms consume resources and cause outcomes, constraints bound the
whole thing, exceptions carve pieces out. The graph records structure
supplied by the caller; it extracts nothing from text and infers no
missing node, edge, scope, or quantity.

Scope semantics: a scope field left ``None``/empty means *unstated*, not
"applies everywhere". Two scopes overlap only on fields both state and
agree on (or where one is unstated -> overlap is UNKNOWN, not assumed).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Any, Iterable, Mapping, Optional

from .types import Finding, Verdict, content_hash, freeze_attrs, thaw_attrs


class NodeKind(str, Enum):
    ACTOR = "actor"; OBJECTIVE = "objective"; INSTRUMENT = "instrument"
    MECHANISM = "mechanism"; CONSTRAINT = "constraint"; RESOURCE = "resource"
    OUTCOME = "outcome"; ASSUMPTION = "assumption"; EVENT = "event"
    STATE = "state"; CLAIM = "claim"; EXCEPTION = "exception"
    TABLE_CELL = "table_cell"


class EdgeKind(str, Enum):
    PURSUES = "pursues"; USES = "uses"; ENABLES = "enables"
    REQUIRES = "requires"; BLOCKS = "blocks"; CONSTRAINS = "constrains"
    CONSUMES = "consumes"; PRODUCES = "produces"; CAUSES = "causes"
    PRECEDES = "precedes"; DEPENDS_ON = "depends_on"
    CONFLICTS_WITH = "conflicts_with"; EXEMPTS = "exempts"
    OWNS = "owns"; GOVERNS = "governs"; SUPPORTS = "supports"
    NEGATES = "negates"
    COMPARES_WITH = "compares_with"


class Modality(str, Enum):
    REQUIRED = "required"; OPTIONAL = "optional"; UNKNOWN = "unknown"


def _parse_day(value: Any) -> Optional[int]:
    """ISO date string or int day-number -> ordinal; None stays None."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise TypeError("bool is not a day")
    if isinstance(value, int):
        return value
    if isinstance(value, date):
        return value.toordinal()
    return date.fromisoformat(str(value)).toordinal()


@dataclass(frozen=True)
class EvidenceRef:
    evidence_id: str
    source_id: str
    locator: str = ""          # page/offset/span description, caller-supplied
    quote_hash: str = ""       # hash of verbatim quote, if one was verified

    def __post_init__(self):
        if not self.evidence_id or not self.source_id:
            raise ValueError("evidence needs evidence_id and source_id")

    def to_dict(self):
        return {"evidence_id": self.evidence_id, "source_id": self.source_id,
                "locator": self.locator, "quote_hash": self.quote_hash}

    @classmethod
    def from_dict(cls, d):
        return cls(d["evidence_id"], d["source_id"], d.get("locator", ""),
                   d.get("quote_hash", ""))


@dataclass(frozen=True)
class Scope:
    actor_id: Optional[str] = None
    jurisdiction: Optional[str] = None
    population: Optional[str] = None
    valid_from: Optional[int] = None   # ordinal day, inclusive
    valid_to: Optional[int] = None     # ordinal day, inclusive
    tags: frozenset = frozenset()

    def __post_init__(self):
        object.__setattr__(self, "valid_from", _parse_day(self.valid_from))
        object.__setattr__(self, "valid_to", _parse_day(self.valid_to))
        object.__setattr__(self, "tags", frozenset(self.tags))
        if (self.valid_from is not None and self.valid_to is not None
                and self.valid_from > self.valid_to):
            raise ValueError("scope valid_from after valid_to")

    def overlap(self, other: "Scope") -> Verdict:
        """SATISFIED = provably overlap; VIOLATED = provably disjoint;
        UNKNOWN = at least one deciding field unstated on either side."""
        unknown = False
        for name in ("actor_id", "jurisdiction", "population"):
            a, b = getattr(self, name), getattr(other, name)
            if a is not None and b is not None:
                if a != b:
                    return Verdict.VIOLATED
            else:
                # Unstated on one or both sides: overlap of this field
                # is not provable (both-unstated is not agreement).
                unknown = True
        # time: disjoint only if both bounding days are stated
        if (self.valid_to is not None and other.valid_from is not None
                and self.valid_to < other.valid_from):
            return Verdict.VIOLATED
        if (other.valid_to is not None and self.valid_from is not None
                and other.valid_to < self.valid_from):
            return Verdict.VIOLATED
        if None in (self.valid_from, self.valid_to,
                    other.valid_from, other.valid_to):
            unknown = True
        # Tags are labels, not a declared partition: disjoint tag
        # sets do not prove disjoint scopes, and unstated tags on
        # either side leave tag overlap undecided.
        if not (self.tags & other.tags):
            unknown = True
        return Verdict.UNKNOWN if unknown else Verdict.SATISFIED

    def to_dict(self):
        return {"actor_id": self.actor_id, "jurisdiction": self.jurisdiction,
                "population": self.population, "valid_from": self.valid_from,
                "valid_to": self.valid_to, "tags": sorted(self.tags)}

    @classmethod
    def from_dict(cls, d):
        if not d:
            return cls()
        return cls(d.get("actor_id"), d.get("jurisdiction"), d.get("population"),
                   d.get("valid_from"), d.get("valid_to"),
                   frozenset(d.get("tags", ())))


@dataclass(frozen=True)
class Node:
    id: str
    kind: NodeKind
    label: str = ""
    scope: Scope = field(default_factory=Scope)
    evidence: tuple[EvidenceRef, ...] = ()
    attributes: tuple[tuple[str, Any], ...] = ()

    def __post_init__(self):
        if not self.id:
            raise ValueError("node needs an id")
        object.__setattr__(self, "kind", NodeKind(self.kind))
        object.__setattr__(self, "evidence", tuple(self.evidence))
        if isinstance(self.attributes, Mapping):
            object.__setattr__(self, "attributes", freeze_attrs(self.attributes))

    def attr(self, key, default=None):
        return dict(self.attributes).get(key, default)

    def to_dict(self):
        return {"id": self.id, "kind": self.kind.value, "label": self.label,
                "scope": self.scope.to_dict(),
                "evidence": [e.to_dict() for e in self.evidence],
                "attributes": thaw_attrs(self.attributes)}

    @classmethod
    def from_dict(cls, d):
        return cls(d["id"], NodeKind(d["kind"]), d.get("label", ""),
                   Scope.from_dict(d.get("scope")),
                   tuple(EvidenceRef.from_dict(e) for e in d.get("evidence", ())),
                   freeze_attrs(d.get("attributes")))


@dataclass(frozen=True)
class Edge:
    id: str
    source: str
    target: str
    kind: EdgeKind
    polarity: int = 0                    # +1 / -1 / 0 = unstated, never assumed
    modality: Modality = Modality.UNKNOWN
    scope: Scope = field(default_factory=Scope)
    evidence: tuple[EvidenceRef, ...] = ()
    attributes: tuple[tuple[str, Any], ...] = ()

    def __post_init__(self):
        if not self.id or not self.source or not self.target:
            raise ValueError("edge needs id, source, target")
        object.__setattr__(self, "kind", EdgeKind(self.kind))
        object.__setattr__(self, "modality", Modality(self.modality))
        if self.polarity not in (-1, 0, 1):
            raise ValueError("polarity must be -1, 0 (unstated) or +1")
        object.__setattr__(self, "evidence", tuple(self.evidence))
        if isinstance(self.attributes, Mapping):
            object.__setattr__(self, "attributes", freeze_attrs(self.attributes))

    def attr(self, key, default=None):
        return dict(self.attributes).get(key, default)

    def to_dict(self):
        return {"id": self.id, "source": self.source, "target": self.target,
                "kind": self.kind.value, "polarity": self.polarity,
                "modality": self.modality.value, "scope": self.scope.to_dict(),
                "evidence": [e.to_dict() for e in self.evidence],
                "attributes": thaw_attrs(self.attributes)}

    @classmethod
    def from_dict(cls, d):
        return cls(d["id"], d["source"], d["target"], EdgeKind(d["kind"]),
                   d.get("polarity", 0), Modality(d.get("modality", "unknown")),
                   Scope.from_dict(d.get("scope")),
                   tuple(EvidenceRef.from_dict(e) for e in d.get("evidence", ())),
                   freeze_attrs(d.get("attributes")))


class PolicyGraph:
    """Immutable typed multigraph. ``with_*`` return new graphs; the
    original (and its hash) never changes under a counterfactual."""
    __slots__ = ("_nodes", "_edges", "_out", "_in")

    def __init__(self, nodes: Iterable[Node] = (), edges: Iterable[Edge] = ()):
        node_map: dict[str, Node] = {}
        for n in nodes:
            if n.id in node_map:
                raise ValueError(f"duplicate node id {n.id!r}")
            node_map[n.id] = n
        edge_map: dict[str, Edge] = {}
        for e in edges:
            if e.id in edge_map:
                raise ValueError(f"duplicate edge id {e.id!r}")
            for endpoint in (e.source, e.target):
                if endpoint not in node_map:
                    raise ValueError(f"edge {e.id!r} dangling endpoint {endpoint!r}")
            edge_map[e.id] = e
        self._nodes, self._edges = node_map, edge_map
        self._out = {nid: [] for nid in node_map}
        self._in = {nid: [] for nid in node_map}
        for e in edge_map.values():
            self._out[e.source].append(e)
            self._in[e.target].append(e)

    # -- access ----------------------------------------------------------
    @property
    def nodes(self) -> tuple[Node, ...]:
        return tuple(self._nodes[k] for k in sorted(self._nodes))

    @property
    def edges(self) -> tuple[Edge, ...]:
        return tuple(self._edges[k] for k in sorted(self._edges))

    def __contains__(self, node_id): return node_id in self._nodes
    def __len__(self): return len(self._nodes)

    def node(self, node_id: str) -> Node:
        return self._nodes[node_id]

    def edge(self, edge_id: str) -> Edge:
        return self._edges[edge_id]

    def nodes_of_kind(self, kind) -> tuple[Node, ...]:
        kind = NodeKind(kind)
        return tuple(n for n in self.nodes if n.kind is kind)

    def out_edges(self, node_id, kinds=None) -> tuple[Edge, ...]:
        es = self._out.get(node_id, [])
        if kinds is not None:
            kinds = {EdgeKind(k) for k in kinds}
            es = [e for e in es if e.kind in kinds]
        return tuple(sorted(es, key=lambda e: e.id))

    def in_edges(self, node_id, kinds=None) -> tuple[Edge, ...]:
        es = self._in.get(node_id, [])
        if kinds is not None:
            kinds = {EdgeKind(k) for k in kinds}
            es = [e for e in es if e.kind in kinds]
        return tuple(sorted(es, key=lambda e: e.id))

    def evidence_ids(self) -> tuple[str, ...]:
        ids = {e.evidence_id for n in self.nodes for e in n.evidence}
        ids |= {e.evidence_id for e in self.edges for e in e.evidence}
        return tuple(sorted(ids))

    # -- derivation ------------------------------------------------------
    def with_node(self, node: Node) -> "PolicyGraph":
        return PolicyGraph([*self.nodes, node], self.edges)

    def with_edge(self, edge: Edge) -> "PolicyGraph":
        return PolicyGraph(self.nodes, [*self.edges, edge])

    def without_node(self, node_id: str) -> "PolicyGraph":
        return PolicyGraph(
            [n for n in self.nodes if n.id != node_id],
            [e for e in self.edges if node_id not in (e.source, e.target)])

    def without_edge(self, edge_id: str) -> "PolicyGraph":
        return PolicyGraph(self.nodes,
                           [e for e in self.edges if e.id != edge_id])

    def subgraph(self, node_ids: Iterable[str]) -> "PolicyGraph":
        keep = set(node_ids)
        return PolicyGraph([n for n in self.nodes if n.id in keep],
                           [e for e in self.edges
                            if e.source in keep and e.target in keep])

    # -- serialisation ---------------------------------------------------
    def to_dict(self):
        return {"nodes": [n.to_dict() for n in self.nodes],
                "edges": [e.to_dict() for e in self.edges]}

    @classmethod
    def from_dict(cls, d):
        return cls([Node.from_dict(n) for n in d.get("nodes", ())],
                   [Edge.from_dict(e) for e in d.get("edges", ())])

    def content_hash(self) -> str:
        return content_hash(self.to_dict())


# Edge kinds that count as "machinery reaching an objective/outcome".
MACHINERY_EDGES = (EdgeKind.ENABLES, EdgeKind.CAUSES, EdgeKind.PRODUCES,
                   EdgeKind.USES, EdgeKind.SUPPORTS)


def structural_gaps(graph: PolicyGraph, *, closed_world: bool = False) -> list[Finding]:
    """Missing-machinery checks. Open world (default): a gap is UNKNOWN --
    the graph may simply not record the machinery. Closed world (caller
    asserts the graph is complete): the same gap is VIOLATED. The verdict
    difference is the caller's assumption, recorded on every finding."""
    verdict = Verdict.VIOLATED if closed_world else Verdict.UNKNOWN
    assumption = ("closed world: graph asserted complete" if closed_world
                  else "open world: absence in graph is not absence in world")
    findings: list[Finding] = []

    def gap(rule, node, what):
        findings.append(Finding(
            rule, verdict, (node.id,),
            f"{node.kind.value} {node.id!r} has no {what} recorded",
            assumptions=(assumption,),
            evidence_ids=tuple(e.evidence_id for e in node.evidence)))

    for obj in graph.nodes_of_kind(NodeKind.OBJECTIVE):
        incoming = graph.in_edges(obj.id, MACHINERY_EDGES)
        pursuers = graph.in_edges(obj.id, (EdgeKind.PURSUES,))
        if not incoming:
            gap("gap.objective_without_machinery", obj,
                "incoming enables/causes/produces/uses/supports edge")
        if not pursuers:
            gap("gap.objective_without_actor", obj, "pursuing actor")
    for inst in graph.nodes_of_kind(NodeKind.INSTRUMENT):
        if not graph.in_edges(inst.id, (EdgeKind.OWNS, EdgeKind.USES,
                                        EdgeKind.GOVERNS)):
            gap("gap.instrument_without_owner", inst, "owning/using actor")
        if not graph.out_edges(inst.id, MACHINERY_EDGES):
            gap("gap.instrument_without_effect", inst, "outgoing machinery edge")
    for mech in graph.nodes_of_kind(NodeKind.MECHANISM):
        if not graph.out_edges(mech.id, (EdgeKind.CONSUMES,)):
            gap("gap.mechanism_without_resource", mech, "consumed resource")
        if not graph.out_edges(mech.id, MACHINERY_EDGES):
            gap("gap.mechanism_without_output", mech, "produced/enabled output")
    for con in graph.nodes_of_kind(NodeKind.CONSTRAINT):
        if not graph.out_edges(con.id, (EdgeKind.CONSTRAINS, EdgeKind.BLOCKS)):
            gap("gap.constraint_without_target", con, "constrained target")
    for exc in graph.nodes_of_kind(NodeKind.EXCEPTION):
        if not graph.out_edges(exc.id, (EdgeKind.EXEMPTS,)):
            gap("gap.exception_without_target", exc, "exempted target")
    for node in graph.nodes:
        if not graph.out_edges(node.id) and not graph.in_edges(node.id):
            gap("gap.orphan_node", node, "any edge")
        if not node.evidence:
            findings.append(Finding(
                "gap.node_without_evidence", Verdict.UNKNOWN, (node.id,),
                f"{node.kind.value} {node.id!r} carries no evidence reference; "
                "its presence in the graph is ungrounded",
                assumptions=(assumption,)))
    return findings


def conflict_findings(graph: PolicyGraph) -> list[Finding]:
    """Explicit conflicts_with edges, adjudicated by scope + exceptions.

    - scopes provably disjoint      -> SATISFIED (no live conflict)
    - scopes provably overlap and no exempting exception -> VIOLATED
      *relative to the graph's own assertions*
    - scope overlap undecidable, or an exception exists whose scope cannot
      be tied to the conflict -> UNKNOWN. Never upgraded by silence.
    """
    findings = []
    for e in graph.edges:
        if e.kind is not EdgeKind.CONFLICTS_WITH:
            continue
        a, b = graph.node(e.source), graph.node(e.target)
        overlap = a.scope.overlap(b.scope)
        # An exception exempting either party, with overlapping scope.
        exempting, undecidable = [], []
        for party in (a, b):
            for ex_edge in graph.in_edges(party.id, (EdgeKind.EXEMPTS,)):
                exc = graph.node(ex_edge.source)
                ov = exc.scope.overlap(party.scope)
                (exempting if ov is Verdict.SATISFIED else
                 undecidable if ov is Verdict.UNKNOWN else []).append(exc.id)
        ev = tuple(x.evidence_id for x in e.evidence)
        if overlap is Verdict.VIOLATED:
            verdict, why = Verdict.SATISFIED, "scopes provably disjoint"
        elif exempting:
            verdict, why = Verdict.SATISFIED, f"exempted by {sorted(exempting)}"
        elif overlap is Verdict.SATISFIED and not undecidable:
            verdict, why = Verdict.VIOLATED, \
                "scopes provably overlap and no exception recorded"
        else:
            verdict, why = Verdict.UNKNOWN, \
                "scope overlap or exception applicability undecidable from stated scope"
        findings.append(Finding(
            "conflict.explicit", verdict, (a.id, b.id),
            f"conflicts_with {a.id!r} vs {b.id!r}: {why}",
            assumptions=("graph assertions taken at face value",),
            evidence_ids=ev, core=(e.id,),
            detail={"scope_overlap": overlap.value,
                    "exempting": tuple(sorted(exempting)),
                    "undecidable_exceptions": tuple(sorted(undecidable))}))
    return findings
