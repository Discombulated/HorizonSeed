"""Causal reasoning over a declared causal DAG.

The graph is an assumption, not a discovery: nothing here learns causal
structure from data or claims identification in the real world. Results
are of the form "*if* this DAG is right, then ...", and the assumption is
recorded on every finding. d-separation uses ancestral moralisation
(exact); effect signs use sign algebra over directed paths, where
conflicting or unstated signs yield UNKNOWN rather than a vote.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

from .graph import EdgeKind, PolicyGraph
from .graph_analysis import all_paths, reachable, strongly_connected_components
from .types import Finding, Verdict

DAG_ASSUMPTION = "declared causal DAG taken as correct; no structure learned from data"


@dataclass(frozen=True)
class CausalEdge:
    cause: str
    effect: str
    sign: int = 0          # +1 / -1 / 0 unstated
    evidence_ids: tuple[str, ...] = ()

    def __post_init__(self):
        if self.sign not in (-1, 0, 1):
            raise ValueError("sign must be -1, 0 (unstated) or +1")
        object.__setattr__(self, "evidence_ids", tuple(self.evidence_ids))


class CausalGraph:
    def __init__(self, variables: Iterable[str], edges: Iterable[CausalEdge]):
        self.variables = tuple(sorted(set(variables)))
        self.edges = tuple(edges)
        known = set(self.variables)
        for e in self.edges:
            if e.cause not in known or e.effect not in known:
                raise ValueError(f"causal edge {e.cause}->{e.effect} "
                                 "mentions an undeclared variable")
            if e.cause == e.effect:
                raise ValueError("causal self-loop")
        self._parents = {v: set() for v in self.variables}
        self._children = {v: set() for v in self.variables}
        self._sign = {}
        for e in self.edges:
            self._parents[e.effect].add(e.cause)
            self._children[e.cause].add(e.effect)
            # parallel edges with conflicting signs -> unstated
            prev = self._sign.get((e.cause, e.effect))
            self._sign[(e.cause, e.effect)] = \
                e.sign if prev is None or prev == e.sign else 0

    @classmethod
    def from_policy_graph(cls, graph: PolicyGraph) -> "CausalGraph":
        edges = [CausalEdge(e.source, e.target, e.polarity,
                            tuple(x.evidence_id for x in e.evidence))
                 for e in graph.edges if e.kind is EdgeKind.CAUSES]
        return cls([n.id for n in graph.nodes], edges)

    def parents(self, v): return frozenset(self._parents[v])
    def children(self, v): return frozenset(self._children[v])

    def _walk(self, start, adjacency):
        seen, stack = set(), list(adjacency[start])
        while stack:
            node = stack.pop()
            if node not in seen:
                seen.add(node)
                stack.extend(adjacency[node])
        return frozenset(seen)

    def ancestors(self, v): return self._walk(v, self._parents)
    def descendants(self, v): return self._walk(v, self._children)

    def is_acyclic(self) -> bool:
        # Kahn
        indeg = {v: len(self._parents[v]) for v in self.variables}
        ready = [v for v in self.variables if indeg[v] == 0]
        seen = 0
        while ready:
            node = ready.pop()
            seen += 1
            for child in self._children[node]:
                indeg[child] -= 1
                if indeg[child] == 0:
                    ready.append(child)
        return seen == len(self.variables)

    def topological_order(self) -> Optional[tuple[str, ...]]:
        indeg = {v: len(self._parents[v]) for v in self.variables}
        ready = sorted(v for v in self.variables if indeg[v] == 0)
        order = []
        while ready:
            node = ready.pop(0)
            order.append(node)
            for child in sorted(self._children[node]):
                indeg[child] -= 1
                if indeg[child] == 0:
                    ready.append(child)
            ready.sort()
        return tuple(order) if len(order) == len(self.variables) else None

    def check_acyclic(self) -> Finding:
        if self.is_acyclic():
            return Finding("causal.acyclicity", Verdict.SATISFIED,
                           self.variables, "causal graph is acyclic",
                           assumptions=(DAG_ASSUMPTION,))
        # name a concrete cycle via SCC on an equivalent policy graph
        from .graph import Edge, Node, NodeKind
        pg = PolicyGraph(
            [Node(v, NodeKind.STATE) for v in self.variables],
            [Edge(f"c{i}", e.cause, e.effect, EdgeKind.CAUSES, e.sign)
             for i, e in enumerate(self.edges)])
        cyclic = [tuple(sorted(c)) for c in strongly_connected_components(pg)
                  if len(c) > 1]
        core = tuple(sorted({v for c in cyclic for v in c}))
        return Finding("causal.acyclicity", Verdict.VIOLATED, core,
                       "causal graph has a directed cycle; it is not a DAG "
                       "and d-separation/intervention results do not apply",
                       assumptions=(DAG_ASSUMPTION,), core=core,
                       detail={"cyclic_components": tuple(
                           ",".join(c) for c in cyclic)})

    def d_separated(self, x: str, y: str, given: Iterable[str] = ()) -> bool:
        """Exact d-separation by ancestral moralisation: restrict to
        ancestors of {x, y} u given, marry parents, drop directions, then
        x and y must be disconnected once ``given`` is removed."""
        unknown_vars = ({x, y} | set(given)) - set(self.variables)
        if unknown_vars:
            raise ValueError(f"undeclared variable(s): {sorted(unknown_vars)}")
        if not self.is_acyclic():
            raise ValueError("d-separation requires a DAG")
        given = set(given)
        if x in given or y in given:
            raise ValueError("conditioning set contains an endpoint")
        relevant = {x, y} | given
        for v in list(relevant):
            relevant |= self.ancestors(v)
        undirected: dict[str, set] = {v: set() for v in relevant}
        for e in self.edges:
            if e.cause in relevant and e.effect in relevant:
                undirected[e.cause].add(e.effect)
                undirected[e.effect].add(e.cause)
        for v in relevant:                      # marry parents
            ps = sorted(self._parents[v] & relevant)
            for i, p in enumerate(ps):
                for q in ps[i + 1:]:
                    undirected[p].add(q)
                    undirected[q].add(p)
        seen, stack = {x}, [x]
        while stack:
            node = stack.pop()
            if node == y:
                return False
            for nxt in undirected[node]:
                if nxt not in seen and nxt not in given:
                    seen.add(nxt)
                    stack.append(nxt)
        return y not in seen

    def check_d_separation(self, x, y, given=()) -> Finding:
        given = tuple(sorted(given))
        separated = self.d_separated(x, y, given)
        return Finding(
            "causal.d_separation",
            Verdict.SATISFIED if separated else Verdict.VIOLATED,
            (x, y),
            f"{x} and {y} are {'d-separated' if separated else 'd-connected'} "
            f"given {list(given) or 'nothing'} in the declared DAG",
            assumptions=(DAG_ASSUMPTION,),
            detail={"given": given})

    def intervene(self, *variables: str) -> "CausalGraph":
        """do(X): graph surgery -- remove all incoming edges to X. The
        original graph is unchanged."""
        targets = set(variables)
        return CausalGraph(self.variables,
                           [e for e in self.edges if e.effect not in targets])

    def directed_paths(self, cause: str, effect: str, **kw):
        from .graph import Edge, Node, NodeKind
        pg = PolicyGraph(
            [Node(v, NodeKind.STATE) for v in self.variables],
            [Edge(f"c{i}", e.cause, e.effect, EdgeKind.CAUSES, e.sign)
             for i, e in enumerate(self.edges)])
        return all_paths(pg, cause, effect, kinds=(EdgeKind.CAUSES,), **kw)

    def effect_sign(self, cause: str, effect: str) -> Finding:
        """Qualitative total-effect sign over directed paths. All paths
        agreeing on a stated sign -> that sign; any unstated edge sign or
        disagreeing paths -> UNKNOWN; no directed path -> no effect in
        this DAG (SATISFIED 'no path', which is a graph statement)."""
        unknown_vars = {cause, effect} - set(self.variables)
        if unknown_vars:
            return Finding("causal.effect_sign", Verdict.UNKNOWN,
                           (cause, effect),
                           f"undeclared variable(s) {sorted(unknown_vars)}; "
                           "effect sign is undecidable",
                           assumptions=(DAG_ASSUMPTION,))
        if not self.is_acyclic():
            return Finding("causal.effect_sign", Verdict.UNKNOWN,
                           (cause, effect),
                           "causal graph has a directed cycle; it is not "
                           "a DAG and path-sign algebra does not apply",
                           assumptions=(DAG_ASSUMPTION,))
        if cause == effect:
            return Finding("causal.effect_sign", Verdict.UNKNOWN,
                           (cause, effect),
                           "self-effect sign is not defined by path algebra",
                           assumptions=(DAG_ASSUMPTION,))
        paths = self.directed_paths(cause, effect)
        if not paths:
            return Finding("causal.effect_sign", Verdict.SATISFIED,
                           (cause, effect),
                           f"no directed path {cause} -> {effect} in the "
                           "declared DAG, so no causal effect through it",
                           assumptions=(DAG_ASSUMPTION,),
                           detail={"effect_sign": 0, "paths": ()})
        signs = []
        for path in paths:
            sign = 1
            for a, b in zip(path, path[1:]):
                sign *= self._sign.get((a, b), 0)
            signs.append(sign)
        rendered = tuple(" -> ".join(p) for p in paths)
        if 0 in signs:
            return Finding("causal.effect_sign", Verdict.UNKNOWN,
                           (cause, effect),
                           "a directed path contains an edge with unstated "
                           "sign; total effect sign is undecidable",
                           assumptions=(DAG_ASSUMPTION,),
                           detail={"paths": rendered,
                                   "path_signs": tuple(signs)})
        if len(set(signs)) > 1:
            return Finding("causal.effect_sign", Verdict.UNKNOWN,
                           (cause, effect),
                           "directed paths disagree in sign; qualitative "
                           "total effect is ambiguous without magnitudes",
                           assumptions=(DAG_ASSUMPTION,),
                           detail={"paths": rendered,
                                   "path_signs": tuple(signs)})
        return Finding("causal.effect_sign", Verdict.SATISFIED,
                       (cause, effect),
                       f"every directed path {cause} -> {effect} has sign "
                       f"{signs[0]:+d}; qualitative effect sign is {signs[0]:+d}",
                       assumptions=(DAG_ASSUMPTION,
                                     "sign algebra assumes monotone/linear "
                                     "effects with no magnitude cancellation"),
                       detail={"effect_sign": signs[0], "paths": rendered})

    def confounders(self, cause: str, effect: str) -> tuple[str, ...]:
        """Common ancestors of cause and effect (candidate confounders in
        the declared DAG; adjustment-set validity is a further question
        this does not claim to settle)."""
        common = self.ancestors(cause) & self.ancestors(effect)
        return tuple(sorted(common - {cause, effect}))

    def colliders_on_paths(self, x: str, y: str) -> tuple[str, ...]:
        """Variables that are colliders on some undirected x-y path --
        conditioning on them (or their descendants) can open bias paths."""
        undirected: dict[str, set] = {v: set() for v in self.variables}
        for e in self.edges:
            undirected[e.cause].add(e.effect)
            undirected[e.effect].add(e.cause)
        from .graph import Edge, Node, NodeKind
        pg = PolicyGraph(
            [Node(v, NodeKind.STATE) for v in self.variables],
            [Edge(f"u{i}", a, b, EdgeKind.DEPENDS_ON)
             for i, (a, b) in enumerate(
                 sorted({tuple(sorted((e.cause, e.effect)))
                         for e in self.edges}))] +
            [Edge(f"v{i}", b, a, EdgeKind.DEPENDS_ON)
             for i, (a, b) in enumerate(
                 sorted({tuple(sorted((e.cause, e.effect)))
                         for e in self.edges}))])
        colliders = set()
        for path in all_paths(pg, x, y):
            for prev_v, node, next_v in zip(path, path[1:], path[2:]):
                if prev_v in self._parents[node] and next_v in self._parents[node]:
                    colliders.add(node)
        return tuple(sorted(colliders))
