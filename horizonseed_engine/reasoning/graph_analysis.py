"""Graph reasoning over the structural policy graph: reachability,
strongly connected components, bounded cycle enumeration with loop sign,
shortest paths, max-flow/min-cut, centrality, articulation, and
single-point-of-failure (removal) analysis.

Every traversal is deterministic (sorted neighbours) and every
enumeration that could explode is capped with ReasoningLimitError.
Reachability is reachability *in the recorded graph*; it is not evidence
that the real mechanism works.
"""
from __future__ import annotations

from collections import deque
from fractions import Fraction
from heapq import heappop, heappush
from typing import Iterable, Optional

from .graph import EdgeKind, PolicyGraph
from .types import Finding, ReasoningLimitError, Verdict, frac

MAX_CYCLES = 1000


def _adjacency(graph: PolicyGraph, kinds=None, reverse=False):
    adj: dict[str, list[tuple[str, object]]] = {n.id: [] for n in graph.nodes}
    _kinds = {EdgeKind(k) for k in kinds} if kinds is not None else None
    for e in graph.edges:
        if _kinds is not None and e.kind not in _kinds:
            continue
        src, dst = (e.target, e.source) if reverse else (e.source, e.target)
        adj[src].append((dst, e))
    for lst in adj.values():
        lst.sort(key=lambda pair: (pair[0], pair[1].id))
    return adj


def reachable(graph, start: str, *, kinds=None, reverse=False) -> frozenset:
    """Nodes reachable from ``start`` (excluding start unless a cycle
    returns to it)."""
    if start not in graph:
        raise KeyError(start)
    adj = _adjacency(graph, kinds, reverse)
    seen, stack = set(), [start]
    while stack:
        node = stack.pop()
        for nxt, _ in adj[node]:
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return frozenset(seen)


def shortest_path(graph, start: str, goal: str, *, kinds=None):
    """Unweighted shortest directed path as node tuple, or None."""
    if start not in graph or goal not in graph:
        raise KeyError(start if start not in graph else goal)
    if start == goal:
        return (start,)
    adj = _adjacency(graph, kinds)
    prev: dict[str, Optional[str]] = {start: None}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        for nxt, _ in adj[node]:
            if nxt not in prev:
                prev[nxt] = node
                if nxt == goal:
                    path, cur = [], goal
                    while cur is not None:
                        path.append(cur)
                        cur = prev[cur]
                    return tuple(reversed(path))
                queue.append(nxt)
    return None


def all_paths(graph, start: str, goal: str, *, kinds=None,
              max_paths: int = 256, max_length: int = 12) -> list[tuple[str, ...]]:
    """Simple paths, capped. Hitting a cap raises rather than truncating
    silently (a truncated path set would corrupt sign/confounder logic)."""
    adj = _adjacency(graph, kinds)
    paths: list[tuple[str, ...]] = []

    def dfs(node, path, seen):
        if len(paths) > max_paths:
            raise ReasoningLimitError(f"path enumeration cap {max_paths}")
        if node == goal and len(path) > 1:
            paths.append(tuple(path))
            return
        if len(path) >= max_length:
            return
        for nxt, _ in adj[node]:
            if nxt not in seen:
                seen.add(nxt)
                path.append(nxt)
                dfs(nxt, path, seen)
                path.pop()
                seen.discard(nxt)

    dfs(start, [start], {start})
    if len(paths) > max_paths:
        raise ReasoningLimitError(f"path enumeration cap {max_paths}")
    return paths


def strongly_connected_components(graph, *, kinds=None) -> list[frozenset]:
    """Tarjan SCCs, sorted by smallest member for determinism."""
    adj = _adjacency(graph, kinds)
    index_counter = [0]
    index, low, on_stack, stack, result = {}, {}, set(), [], []

    def strongconnect(v):
        index[v] = low[v] = index_counter[0]
        index_counter[0] += 1
        stack.append(v)
        on_stack.add(v)
        for w, _ in adj[v]:
            if w not in index:
                strongconnect(w)
                low[v] = min(low[v], low[w])
            elif w in on_stack:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = set()
            while True:
                w = stack.pop()
                on_stack.discard(w)
                comp.add(w)
                if w == v:
                    break
            result.append(frozenset(comp))

    for v in sorted(adj):
        if v not in index:
            strongconnect(v)
    return sorted(result, key=lambda c: sorted(c))


def cycles(graph, *, kinds=None, max_cycles: int = MAX_CYCLES):
    """Simple directed cycles as (node_tuple, sign) where sign is the
    product of edge polarities: +1 reinforcing, -1 balancing, 0 if any
    edge polarity is unstated (never assumed). Each cycle is reported
    once, rotated to start at its smallest node id."""
    adj = _adjacency(graph, kinds)
    found: dict[tuple, int] = {}

    def dfs(start, node, path, seen, sign):
        if len(found) > max_cycles:
            raise ReasoningLimitError(f"cycle enumeration cap {max_cycles}")
        for nxt, edge in adj[node]:
            edge_sign = sign * edge.polarity
            if nxt == start:
                key = tuple(path)
                if key not in found or found[key] == 0:
                    found[key] = edge_sign
            elif nxt not in seen and nxt > start:
                # only visit nodes > start so each cycle is found once,
                # from its smallest member
                seen.add(nxt)
                path.append(nxt)
                dfs(start, nxt, path, seen, edge_sign)
                path.pop()
                seen.discard(nxt)

    for start in sorted(adj):
        dfs(start, start, [start], {start}, 1)
    if len(found) > max_cycles:
        raise ReasoningLimitError(f"cycle enumeration cap {max_cycles}")
    return sorted(found.items())


def feedback_findings(graph, *, kinds=None) -> list[Finding]:
    findings = []
    for nodes, sign in cycles(graph, kinds=kinds):
        label = {1: "reinforcing", -1: "balancing",
                 0: "sign undecidable (an edge polarity is unstated)"}[sign]
        findings.append(Finding(
            "graph.feedback_loop",
            Verdict.UNKNOWN if sign == 0 else Verdict.SATISFIED,
            nodes, f"directed cycle {' -> '.join(nodes)} -> {nodes[0]} "
                   f"is {label} under recorded polarities",
            assumptions=("recorded edge polarities taken at face value",),
            detail={"loop_sign": sign}))
    return findings


def weighted_shortest_path(graph, start, goal, *, weight_attr="weight",
                           kinds=None):
    """Dijkstra over a numeric edge attribute. Edges missing the
    attribute are NOT given a default weight: they are excluded and
    reported, because an invented weight would invent the answer."""
    adj = _adjacency(graph, kinds)
    dist = {start: Fraction(0)}
    prev: dict[str, Optional[str]] = {start: None}
    heap = [(Fraction(0), start)]
    skipped = []
    while heap:
        d, node = heappop(heap)
        if d > dist.get(node, d):
            continue
        for nxt, edge in adj[node]:
            raw = edge.attr(weight_attr)
            if raw is None:
                skipped.append(edge.id)
                continue
            w = frac(raw)
            if w < 0:
                raise ValueError(f"edge {edge.id!r} has negative weight")
            nd = d + w
            if nxt not in dist or nd < dist[nxt]:
                dist[nxt] = nd
                prev[nxt] = node
                heappush(heap, (nd, nxt))
    if goal not in dist:
        return None, None, tuple(sorted(set(skipped)))
    path, cur = [], goal
    while cur is not None:
        path.append(cur)
        cur = prev[cur]
    return tuple(reversed(path)), dist[goal], tuple(sorted(set(skipped)))


class Dinic:
    """Exact max-flow over Fractions (capacities may be fractional)."""

    def __init__(self, node_ids: Iterable[str]):
        self.adj: dict[str, list[list]] = {n: [] for n in node_ids}

    def add_edge(self, src, dst, capacity):
        cap = frac(capacity)
        if cap < 0:
            raise ValueError("negative capacity")
        fwd = [dst, cap, None]          # to, residual, reverse-edge ref
        rev = [src, Fraction(0), fwd]
        fwd[2] = rev
        self.adj.setdefault(src, []).append(fwd)
        self.adj.setdefault(dst, []).append(rev)
        return fwd

    def max_flow(self, source, sink) -> Fraction:
        total = Fraction(0)
        while True:
            level = {source: 0}
            queue = deque([source])
            while queue:
                node = queue.popleft()
                for to, cap, _ in self.adj.get(node, []):
                    if cap > 0 and to not in level:
                        level[to] = level[node] + 1
                        queue.append(to)
            if sink not in level:
                return total
            it = {n: 0 for n in self.adj}

            def dfs(node, flow):
                if node == sink:
                    return flow
                edges = self.adj.get(node, [])
                while it[node] < len(edges):
                    edge = edges[it[node]]
                    to, cap, rev = edge
                    if cap > 0 and level.get(to) == level[node] + 1:
                        pushed = dfs(to, min(flow, cap))
                        if pushed > 0:
                            edge[1] -= pushed
                            rev[1] += pushed
                            return pushed
                    it[node] += 1
                return Fraction(0)

            while True:
                pushed = dfs(source, Fraction(10) ** 18)
                if pushed == 0:
                    break
                total += pushed

    def reachable_from(self, source) -> frozenset:
        """Residual-reachable set; after max_flow this gives a min cut."""
        seen, stack = {source}, [source]
        while stack:
            node = stack.pop()
            for to, cap, _ in self.adj.get(node, []):
                if cap > 0 and to not in seen:
                    seen.add(to)
                    stack.append(to)
        return frozenset(seen)


def min_cut(graph, source, sink, *, capacity_attr="capacity", kinds=None):
    """(value, cut_edge_ids, source_side). Edges without a stated
    capacity are excluded and their ids returned in place of a silent
    infinite/zero default -- see detail in caller findings."""
    if source == sink:
        raise ValueError("min_cut source and sink must differ")
    node_ids = {n.id for n in graph.nodes}
    if source not in node_ids or sink not in node_ids:
        raise ValueError("min_cut source/sink not in graph")
    flow = Dinic([n.id for n in graph.nodes])
    skipped, usable = [], []
    for e in graph.edges:
        if kinds is not None and e.kind not in {EdgeKind(k) for k in kinds}:
            continue
        raw = e.attr(capacity_attr)
        if raw is None:
            skipped.append(e.id)
            continue
        flow.add_edge(e.source, e.target, raw)
        usable.append(e)
    value = flow.max_flow(source, sink)
    side = flow.reachable_from(source)
    cut = tuple(sorted(e.id for e in usable
                       if e.source in side and e.target not in side))
    return value, cut, side, tuple(sorted(skipped))


def betweenness_centrality(graph, *, kinds=None) -> dict[str, Fraction]:
    """Brandes' algorithm, directed, unweighted, exact fractions."""
    adj = _adjacency(graph, kinds)
    nodes = sorted(adj)
    centrality = {v: Fraction(0) for v in nodes}
    for s in nodes:
        stack, pred = [], {v: [] for v in nodes}
        sigma = {v: Fraction(0) for v in nodes}
        sigma[s] = Fraction(1)
        dist = {v: -1 for v in nodes}
        dist[s] = 0
        queue = deque([s])
        while queue:
            v = queue.popleft()
            stack.append(v)
            for w, _ in adj[v]:
                if dist[w] < 0:
                    dist[w] = dist[v] + 1
                    queue.append(w)
                if dist[w] == dist[v] + 1:
                    sigma[w] += sigma[v]
                    pred[w].append(v)
        delta = {v: Fraction(0) for v in nodes}
        while stack:
            w = stack.pop()
            for v in pred[w]:
                if sigma[w]:
                    delta[v] += (sigma[v] / sigma[w]) * (1 + delta[w])
            if w != s:
                centrality[w] += delta[w]
    return centrality


def articulation_points(graph, *, kinds=None) -> frozenset:
    """Nodes whose removal disconnects the underlying undirected graph."""
    undirected: dict[str, set] = {n.id: set() for n in graph.nodes}
    for e in graph.edges:
        if kinds is not None and e.kind not in {EdgeKind(k) for k in kinds}:
            continue
        if e.source != e.target:
            undirected[e.source].add(e.target)
            undirected[e.target].add(e.source)
    disc, low, parent, points = {}, {}, {}, set()
    timer = [0]

    def dfs(u):
        timer[0] += 1
        disc[u] = low[u] = timer[0]
        children = 0
        for v in sorted(undirected[u]):
            if v not in disc:
                parent[v] = u
                children += 1
                dfs(v)
                low[u] = min(low[u], low[v])
                if parent.get(u) is None and children > 1:
                    points.add(u)
                if parent.get(u) is not None and low[v] >= disc[u]:
                    points.add(u)
            elif v != parent.get(u):
                low[u] = min(low[u], disc[v])

    for n in sorted(undirected):
        if n not in disc:
            parent[n] = None
            dfs(n)
    return frozenset(points)


def single_points_of_failure(graph, sources, targets, *, kinds=None):
    """Nodes (not themselves source/target) whose individual removal
    destroys every source->target path. Exact removal test per node."""
    sources, targets = set(sources), set(targets)
    adj = _adjacency(graph, kinds)
    radj = _adjacency(graph, kinds, reverse=True)
    node_ids = {n.id for n in graph.nodes}

    def _reach(starts, adjacency, banned=None):
        seen, stack = set(), [s for s in starts
                              if s in node_ids and s != banned]
        while stack:
            node = stack.pop()
            if node in seen or node == banned:
                continue
            seen.add(node)
            stack.extend(nxt for nxt, _ in adjacency.get(node, [])
                         if nxt != banned)
        return seen

    forward = _reach(sources, adj)
    if not (forward & targets):
        return None    # already disconnected; SPOF question is moot
    backward = _reach(targets, radj)
    # Only nodes on some source->target path can be SPOFs.
    on_path = forward & backward
    spofs = []
    for node in graph.nodes:
        if node.id in sources or node.id in targets:
            continue
        if node.id not in on_path:
            continue
        if not (_reach(sources, adj, banned=node.id) & targets):
            spofs.append(node.id)
    return tuple(spofs)
