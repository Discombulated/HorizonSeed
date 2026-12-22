"""Reasoning kernel (Progress 31): compose the structural policy graph
with logical / temporal / constraint / causal / resource / graph checks
into one report whose every finding carries its own assumptions.

The kernel adds no inference of its own beyond cross-checks that are
explicitly derived from graph attributes (documented per check); each
facet can also be used standalone. Nothing is wired into the extraction
pipeline, and no model is called.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Iterable, Optional

from .causal import CausalGraph
from .constraints import LinearConstraint, check_feasibility
from .graph import (EdgeKind, NodeKind, PolicyGraph, conflict_findings,
                    structural_gaps)
from .graph_analysis import (feedback_findings, reachable,
                             single_points_of_failure)
from .logical import Assertion, check_consistency
from .resources import Capacity, Demand, check_cumulative
from .temporal import TemporalNetwork
from .types import Finding, Verdict, content_hash, frac


@dataclass(frozen=True)
class KernelReport:
    graph_hash: str
    findings: tuple[Finding, ...]

    @property
    def summary(self) -> dict[str, int]:
        counts = {v.value: 0 for v in Verdict}
        for f in self.findings:
            counts[f.verdict.value] += 1
        return counts

    @property
    def assumptions(self) -> tuple[str, ...]:
        return tuple(sorted({a for f in self.findings for a in f.assumptions}))

    def by_verdict(self, verdict) -> tuple[Finding, ...]:
        verdict = Verdict(verdict)
        return tuple(f for f in self.findings if f.verdict is verdict)

    def to_dict(self):
        payload = {"graph_hash": self.graph_hash, "summary": self.summary,
                   "assumptions": list(self.assumptions),
                   "findings": [f.to_dict() for f in self.findings]}
        payload["report_hash"] = content_hash(payload)
        return payload


def objective_reachability(graph: PolicyGraph) -> list[Finding]:
    """Each objective must be reachable from some instrument/mechanism
    through machinery edges; each outcome from some objective's machinery.
    Unreachable in the recorded graph is UNKNOWN (open world), never a
    claim the objective cannot be met."""
    findings = []
    machinery = (EdgeKind.ENABLES, EdgeKind.CAUSES, EdgeKind.PRODUCES,
                 EdgeKind.USES, EdgeKind.SUPPORTS)
    sources = [n.id for n in graph.nodes
               if n.kind in (NodeKind.INSTRUMENT, NodeKind.MECHANISM)]
    reached: set[str] = set()
    for s in sources:
        reached |= reachable(graph, s, kinds=machinery)
    for obj in graph.nodes_of_kind(NodeKind.OBJECTIVE):
        if obj.id in reached:
            findings.append(Finding(
                "kernel.objective_reachable", Verdict.SATISFIED, (obj.id,),
                f"objective {obj.id!r} is reachable from recorded "
                "instrument/mechanism machinery",
                assumptions=("reachability in recorded graph only",)))
        else:
            findings.append(Finding(
                "kernel.objective_reachable", Verdict.UNKNOWN, (obj.id,),
                f"no recorded machinery path reaches objective {obj.id!r}; "
                "machinery may exist unrecorded (open world)",
                assumptions=("open world: absence in graph is not absence in world",)))
    return findings


def requirement_cycles(graph: PolicyGraph) -> list[Finding]:
    """Cycles through requires/depends_on edges: mutual prerequisites
    with no entry point. A cycle where every edge is REQUIRED is
    VIOLATED (nothing in the cycle can start first); if any edge's
    modality is optional/unstated, UNKNOWN."""
    from .graph import Modality
    from .graph_analysis import cycles
    findings = []
    kinds = (EdgeKind.REQUIRES, EdgeKind.DEPENDS_ON)
    for nodes, _sign in cycles(graph, kinds=kinds):
        ring = set(zip(nodes, nodes[1:] + nodes[:1]))
        ring_edges = [e for e in graph.edges
                      if e.kind in kinds and (e.source, e.target) in ring]
        # A parallel optional edge does not mask a required cycle:
        # deadlock holds iff every ring step has a REQUIRED edge.
        all_required = bool(ring) and all(
            any(e.modality is Modality.REQUIRED for e in ring_edges
                if (e.source, e.target) == step) for step in ring)
        findings.append(Finding(
            "kernel.requirement_cycle",
            Verdict.VIOLATED if all_required else Verdict.UNKNOWN,
            nodes,
            f"requirement cycle {' -> '.join(nodes)} -> {nodes[0]}"
            + ("; every edge is required, so nothing in the cycle can "
               "be satisfied first" if all_required else
               "; modality of at least one edge is optional/unstated, "
               "so deadlock is undecidable"),
            assumptions=("recorded modalities taken at face value",),
            core=tuple(sorted(e.id for e in ring_edges))))
    return findings


def graph_resource_demands(graph: PolicyGraph):
    """Derive demands/capacities from graph attributes, explicitly:
    - CONSUMES edge with numeric attrs amount/start/end -> Demand on the
      target resource node.
    - RESOURCE node with numeric attr capacity -> Capacity (window from
      attrs capacity_start/capacity_end if present).
    A CONSUMES edge missing any of amount/start/end yields an UNKNOWN
    finding naming the missing attributes; values are never defaulted.
    """
    demands, capacities, findings = [], [], []
    for node in graph.nodes_of_kind(NodeKind.RESOURCE):
        cap = node.attr("capacity")
        if cap is not None and node.attr("capacity_ambiguous"):
            findings.append(Finding(
                "kernel.resource_capacity_ambiguous", Verdict.UNKNOWN,
                (node.id,),
                "multiple capacity records for this resource "
                "(tranche-vs-restatement ambiguous); no cap imposed",
                core=(node.id,),
                evidence_ids=tuple(e.evidence_id for e in node.evidence)))
        elif cap is not None and ((node.attr("capacity_start") is None)
                                != (node.attr("capacity_end") is None)):
            findings.append(Finding(
                "kernel.resource_capacity_incomplete", Verdict.UNKNOWN,
                (node.id,),
                "resource capacity window is half-stated; an unbounded "
                "side is not invented",
                core=(node.id,),
                evidence_ids=tuple(e.evidence_id for e in node.evidence)))
        elif cap is not None:
            capacities.append(Capacity(
                node.id, frac(cap),
                None if node.attr("capacity_start") is None
                else frac(node.attr("capacity_start")),
                None if node.attr("capacity_end") is None
                else frac(node.attr("capacity_end"))))
    for edge in graph.edges:
        if edge.kind is not EdgeKind.CONSUMES:
            continue
        missing = [k for k in ("amount", "start", "end")
                   if edge.attr(k) is None]
        if missing:
            findings.append(Finding(
                "kernel.resource_demand_incomplete", Verdict.UNKNOWN,
                (edge.source, edge.target),
                f"consumes edge {edge.id!r} lacks {missing}; its demand "
                "cannot be checked and is not defaulted",
                core=(edge.id,),
                evidence_ids=tuple(e.evidence_id for e in edge.evidence)))
            continue
        demands.append(Demand(
            edge.id, edge.target, frac(edge.attr("amount")),
            frac(edge.attr("start")), frac(edge.attr("end")),
            tuple(e.evidence_id for e in edge.evidence)))
    return demands, capacities, findings


class ReasoningKernel:
    """Compose facet checks over one graph. All inputs optional; a facet
    with no inputs contributes no finding (silence), except structural
    checks which always run on the graph itself."""

    def __init__(self, graph: PolicyGraph, *,
                 assertions: Iterable[Assertion] = (),
                 temporal: Optional[TemporalNetwork] = None,
                 linear_constraints: Iterable[LinearConstraint] = (),
                 demands: Iterable[Demand] = (),
                 capacities: Iterable[Capacity] = (),
                 closed_world: bool = False,
                 derive_resources_from_graph: bool = True):
        self.graph = graph
        self.assertions = tuple(assertions)
        self.temporal = temporal
        self.linear_constraints = tuple(linear_constraints)
        self.demands = tuple(demands)
        self.capacities = tuple(capacities)
        self.closed_world = closed_world
        self.derive_resources_from_graph = derive_resources_from_graph

    def run(self) -> KernelReport:
        g = self.graph
        findings: list[Finding] = []
        findings += structural_gaps(g, closed_world=self.closed_world)
        findings += conflict_findings(g)
        findings += objective_reachability(g)
        findings += requirement_cycles(g)
        findings += feedback_findings(g, kinds=(EdgeKind.CAUSES,))
        from .table_comparisons import check_table_comparisons
        findings += check_table_comparisons(g)

        causal = CausalGraph.from_policy_graph(g)
        if causal.edges:
            findings.append(causal.check_acyclic())

        if self.assertions:
            findings.append(check_consistency(self.assertions))
        if self.temporal is not None:
            findings.append(self.temporal.check())
        if self.linear_constraints:
            findings.append(check_feasibility(self.linear_constraints))

        demands, capacities = list(self.demands), list(self.capacities)
        if self.derive_resources_from_graph:
            derived_d, derived_c, incomplete = graph_resource_demands(g)
            demands += derived_d
            capacities += derived_c
            findings += incomplete
        if demands:
            findings += check_cumulative(demands, capacities)

        # Single points of failure between machinery and objectives.
        sources = [n.id for n in g.nodes
                   if n.kind in (NodeKind.INSTRUMENT, NodeKind.MECHANISM)]
        targets = [n.id for n in g.nodes_of_kind(NodeKind.OBJECTIVE)]
        if sources and targets:
            spofs = single_points_of_failure(
                g, sources, targets,
                kinds=(EdgeKind.ENABLES, EdgeKind.CAUSES, EdgeKind.PRODUCES,
                       EdgeKind.USES, EdgeKind.SUPPORTS))
            if spofs:
                findings.append(Finding(
                    "kernel.single_point_of_failure", Verdict.UNKNOWN,
                    spofs,
                    "removing any one of these nodes disconnects all "
                    "recorded machinery from every objective; whether "
                    "that fragility is acceptable is a policy judgement, "
                    "not decided here",
                    assumptions=("recorded graph only",),
                    detail={"spof_nodes": spofs}))
        findings.sort(key=lambda f: (f.rule_id, f.subject_ids, f.verdict.value))
        return KernelReport(g.content_hash(), tuple(findings))
