"""Temporal reasoning: simple temporal networks (difference constraints),
Allen interval relations, and precedence/deadline (critical-path) checks.

All arithmetic is exact (Fraction). Strict inequalities are handled at a
declared granularity: ``x < y`` becomes ``x - y <= -granularity``. The
granularity is an explicit caller assumption, recorded on findings --
with granularity 1 (days), "before" means at least one day before.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Iterable, Optional

from .types import Finding, ReasoningLimitError, Verdict, frac

MAX_POINTS = 256
ZERO = "$zero"   # reference epoch point, fixed at 0


@dataclass(frozen=True)
class DifferenceConstraint:
    """``later - earlier <= bound`` (bound may be negative)."""
    id: str
    earlier: str
    later: str
    bound: Fraction
    evidence_ids: tuple[str, ...] = ()

    def __post_init__(self):
        if not self.id or not self.earlier or not self.later:
            raise ValueError("temporal constraint needs id, earlier, later")
        object.__setattr__(self, "bound", frac(self.bound))
        object.__setattr__(self, "evidence_ids", tuple(self.evidence_ids))


class TemporalNetwork:
    """STN consistency via Bellman-Ford negative-cycle detection;
    tightest pairwise bounds via Floyd-Warshall on the constraint graph."""

    def __init__(self, constraints: Iterable[DifferenceConstraint] = ()):
        self.constraints = tuple(constraints)
        ids = [c.id for c in self.constraints]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate temporal constraint id")
        self.points = tuple(sorted(
            {ZERO} | {c.earlier for c in self.constraints}
            | {c.later for c in self.constraints}))
        if len(self.points) > MAX_POINTS:
            raise ReasoningLimitError(f"temporal points cap {MAX_POINTS}")
        self._index = {p: i for i, p in enumerate(self.points)}

    # edge earlier -> later with weight bound means later <= earlier+bound
    def _edges(self, constraints):
        return [(self._index[c.earlier], self._index[c.later], c.bound, c.id)
                for c in constraints]

    def _negative_cycle(self, constraints):
        """Return list of constraint ids on a negative cycle, or None."""
        n = len(self.points)
        dist = [Fraction(0)] * n          # virtual source: detects any cycle
        pred: list[Optional[tuple[int, str]]] = [None] * n
        edges = self._edges(constraints)
        touched = None
        for i in range(n):
            touched = None
            for u, v, w, cid in edges:
                if dist[u] + w < dist[v]:
                    dist[v] = dist[u] + w
                    pred[v] = (u, cid)
                    touched = v
            if touched is None:
                return None
        # walk predecessors to land on the cycle, then collect it
        node = touched
        for _ in range(n):
            node = pred[node][0]
        cycle, seen = [], set()
        while node not in seen:
            seen.add(node)
            prev, cid = pred[node]
            cycle.append(cid)
            node = prev
        return cycle

    def is_consistent(self) -> bool:
        return self._negative_cycle(self.constraints) is None

    def _minimal_core(self) -> tuple[str, ...]:
        core = list(self.constraints)
        for cand in list(core):
            trial = [c for c in core if c is not cand]
            if self._negative_cycle(trial) is not None:
                core = trial
        return tuple(c.id for c in core)

    def tightest_bounds(self) -> dict[tuple[str, str], Fraction]:
        """All-pairs tightest ``later - earlier <= bound`` (consistent nets
        only). Missing pair = unbounded above, not zero."""
        if not self.is_consistent():
            raise ValueError("inconsistent network has no tightest bounds")
        n = len(self.points)
        inf = None
        d = [[inf] * n for _ in range(n)]
        for i in range(n):
            d[i][i] = Fraction(0)
        for u, v, w, _ in self._edges(self.constraints):
            if d[u][v] is None or w < d[u][v]:
                d[u][v] = w
        for k in range(n):
            for i in range(n):
                if d[i][k] is None:
                    continue
                dik = d[i][k]
                row_k, row_i = d[k], d[i]
                for j in range(n):
                    if row_k[j] is not None and (
                            row_i[j] is None or dik + row_k[j] < row_i[j]):
                        row_i[j] = dik + row_k[j]
        return {(self.points[i], self.points[j]): d[i][j]
                for i in range(n) for j in range(n)
                if d[i][j] is not None and i != j}

    def window(self, point: str):
        """(earliest, latest) relative to epoch; None side = unbounded."""
        bounds = self.tightest_bounds()
        latest = bounds.get((ZERO, point))
        neg_earliest = bounds.get((point, ZERO))
        earliest = -neg_earliest if neg_earliest is not None else None
        return earliest, latest

    def check(self) -> Finding:
        ev = tuple(sorted({e for c in self.constraints for e in c.evidence_ids}))
        if not self.constraints:
            return Finding("temporal.consistency", Verdict.UNKNOWN,
                           explanation="no temporal constraints supplied")
        cycle = self._negative_cycle(self.constraints)
        if cycle is None:
            windows = {}
            for p in self.points:
                if p == ZERO:
                    continue
                lo, hi = self.window(p)
                windows[p] = f"[{lo if lo is not None else '-inf'}, " \
                             f"{hi if hi is not None else '+inf'}]"
            return Finding(
                "temporal.consistency", Verdict.SATISFIED,
                tuple(c.id for c in self.constraints),
                "temporal network is consistent; windows are tightest "
                "bounds relative to the epoch point",
                evidence_ids=ev,
                detail={"windows": tuple(sorted(
                    f"{k}={v}" for k, v in windows.items()))})
        core = self._minimal_core()
        by_id = {c.id: c for c in self.constraints}
        return Finding(
            "temporal.consistency", Verdict.VIOLATED, core,
            "temporal constraints are jointly unsatisfiable (negative "
            "cycle); core is deletion-minimal",
            evidence_ids=ev, core=core,
            derivation=tuple(
                f"{i}: {by_id[i].later} - {by_id[i].earlier} <= {by_id[i].bound}"
                for i in core))


def at(point: str, when, *, cid: str) -> list[DifferenceConstraint]:
    """Pin a point to an exact time relative to epoch."""
    return [DifferenceConstraint(f"{cid}:le", ZERO, point, frac(when)),
            DifferenceConstraint(f"{cid}:ge", point, ZERO, -frac(when))]


def between(point: str, lo, hi, *, cid: str) -> list[DifferenceConstraint]:
    out = []
    if hi is not None:
        out.append(DifferenceConstraint(f"{cid}:le", ZERO, point, frac(hi)))
    if lo is not None:
        out.append(DifferenceConstraint(f"{cid}:ge", point, ZERO, -frac(lo)))
    return out


def duration(start: str, end: str, lo, hi, *, cid: str):
    out = []
    if hi is not None:
        out.append(DifferenceConstraint(f"{cid}:max", start, end, frac(hi)))
    if lo is not None:
        out.append(DifferenceConstraint(f"{cid}:min", end, start, -frac(lo)))
    return out


# --- Allen relations over named intervals --------------------------------
@dataclass(frozen=True)
class Interval:
    id: str
    start: str   # time-point names
    end: str


def allen(relation: str, a: Interval, b: Interval, *, cid: str,
          granularity=1) -> list[DifferenceConstraint]:
    """Translate an Allen relation to difference constraints. Each
    interval also gets start < end at the declared granularity.
    Supported: before, after, meets, met_by, overlaps, overlapped_by,
    during, contains, starts, started_by, finishes, finished_by, equals."""
    g = frac(granularity)
    if g <= 0:
        raise ValueError("granularity must be positive")
    cons: list[DifferenceConstraint] = []

    def lt(x, y, tag):   # x < y  <=>  x - y <= -g
        cons.append(DifferenceConstraint(f"{cid}:{tag}", y, x, -g))
    def le(x, y, tag):   # x <= y <=> x - y <= 0
        cons.append(DifferenceConstraint(f"{cid}:{tag}", y, x, Fraction(0)))
    def eq(x, y, tag):
        le(x, y, tag + "1"); le(y, x, tag + "2")

    lt(a.start, a.end, "a-proper")
    lt(b.start, b.end, "b-proper")
    r = relation.lower()
    if r == "before":
        lt(a.end, b.start, "before")
    elif r == "after":
        lt(b.end, a.start, "after")
    elif r == "meets":
        eq(a.end, b.start, "meets")
    elif r == "met_by":
        eq(b.end, a.start, "met_by")
    elif r == "overlaps":
        lt(a.start, b.start, "ov1"); lt(b.start, a.end, "ov2")
        lt(a.end, b.end, "ov3")
    elif r == "overlapped_by":
        lt(b.start, a.start, "ov1"); lt(a.start, b.end, "ov2")
        lt(b.end, a.end, "ov3")
    elif r == "during":
        lt(b.start, a.start, "du1"); lt(a.end, b.end, "du2")
    elif r == "contains":
        lt(a.start, b.start, "co1"); lt(b.end, a.end, "co2")
    elif r == "starts":
        eq(a.start, b.start, "st"); lt(a.end, b.end, "st2")
    elif r == "started_by":
        eq(a.start, b.start, "st"); lt(b.end, a.end, "st2")
    elif r == "finishes":
        eq(a.end, b.end, "fi"); lt(b.start, a.start, "fi2")
    elif r == "finished_by":
        eq(a.end, b.end, "fi"); lt(a.start, b.start, "fi2")
    elif r == "equals":
        eq(a.start, b.start, "eq1"); eq(a.end, b.end, "eq2")
    else:
        raise ValueError(f"unknown Allen relation {relation!r}")
    return cons


# --- precedence / deadline (critical path) --------------------------------
@dataclass(frozen=True)
class Task:
    id: str
    duration: Fraction
    release: Optional[Fraction] = None    # earliest start; None = unstated
    deadline: Optional[Fraction] = None   # latest finish; None = unstated
    after: tuple[str, ...] = ()           # predecessor task ids

    def __post_init__(self):
        object.__setattr__(self, "duration", frac(self.duration))
        if self.duration < 0:
            raise ValueError("task duration cannot be negative")
        for name in ("release", "deadline"):
            v = getattr(self, name)
            object.__setattr__(self, name, None if v is None else frac(v))
        object.__setattr__(self, "after", tuple(self.after))


def check_schedule(tasks: Iterable[Task]) -> Finding:
    """Earliest-start schedule over the precedence DAG. A task with no
    stated deadline cannot violate one (UNKNOWN is not manufactured into
    a pass for it); a precedence cycle is VIOLATED with the cycle named."""
    tasks = list(tasks)
    by_id = {t.id: t for t in tasks}
    if len(by_id) != len(tasks):
        raise ValueError("duplicate task id")
    for t in tasks:
        for p in t.after:
            if p not in by_id:
                raise ValueError(f"task {t.id!r} after unknown task {p!r}")
    # Kahn topological order; leftovers lie on/after a cycle
    indeg = {t.id: len(t.after) for t in tasks}
    succ: dict[str, list[str]] = {t.id: [] for t in tasks}
    for t in tasks:
        for p in t.after:
            succ[p].append(t.id)
    ready = sorted(t.id for t in tasks if indeg[t.id] == 0)
    order = []
    while ready:
        node = ready.pop(0)
        order.append(node)
        for s in sorted(succ[node]):
            indeg[s] -= 1
            if indeg[s] == 0:
                ready.append(s)
        ready.sort()
    if len(order) != len(tasks):
        stuck = tuple(sorted(set(by_id) - set(order)))
        return Finding("temporal.schedule", Verdict.VIOLATED, stuck,
                       "precedence cycle: these tasks can never all start",
                       core=stuck)
    start, finish, crit_pred = {}, {}, {}
    for tid in order:
        t = by_id[tid]
        est = t.release if t.release is not None else Fraction(0)
        pred = None
        for p in t.after:
            if finish[p] > est:
                est, pred = finish[p], p
        start[tid], finish[tid], crit_pred[tid] = est, est + t.duration, pred
    if not tasks:
        return Finding("temporal.schedule", Verdict.UNKNOWN,
                       explanation="no tasks supplied")
    # A breach is only proven when the earliest-start chain is fully
    # stated: an unstated release was defaulted to 0 for the schedule
    # arithmetic, so a breach depending on it is UNKNOWN, not proof.
    _release_memo = {}

    def _release_stated(tid):
        if tid not in _release_memo:
            t = by_id[tid]
            _release_memo[tid] = t.release is not None and all(
                _release_stated(p) for p in t.after)
        return _release_memo[tid]

    def _breach_proven(t):
        # Own stated release + own duration alone can prove breach,
        # regardless of ancestors.
        if t.deadline is None:
            return False
        if t.release is not None and t.release + t.duration > t.deadline:
            return True
        return finish[t.id] > t.deadline and _release_stated(t.id)
    breaches = tuple(t.id for t in tasks if _breach_proven(t))
    unproven_breaches = tuple(
        t.id for t in tasks
        if t.deadline is not None and finish[t.id] > t.deadline
        and not _release_stated(t.id))
    unstated = tuple(t.id for t in tasks if t.deadline is None)
    makespan = max(finish.values(), default=Fraction(0))
    # critical path to the makespan task
    path = []
    if finish:
        node = max(finish, key=lambda k: finish[k])
        while node is not None:
            path.append(node)
            node = crit_pred[node]
        path.reverse()
    detail = {"makespan": str(makespan),
              "critical_path": tuple(path),
              "earliest_finish": tuple(sorted(
                  f"{k}={v}" for k, v in finish.items())),
              "tasks_without_deadline": unstated,
              "breaches_unproven_unstated_release": unproven_breaches}
    if breaches:
        return Finding(
            "temporal.schedule", Verdict.VIOLATED, breaches,
            "earliest possible finish already breaches the stated "
            "deadline(s); no schedule can do better on this precedence DAG",
            core=breaches,
            derivation=tuple(
                f"{b}: earliest finish {finish[b]} > deadline "
                f"{by_id[b].deadline}" for b in breaches),
            detail=detail)
    unstated_release = tuple(
        t.id for t in tasks if t.deadline is not None
        and not _release_stated(t.id))
    if unstated_release and not breaches:
        return Finding(
            "temporal.schedule", Verdict.UNKNOWN, unstated_release,
            "release times are unstated for these deadline tasks; "
            "neither breach nor deadline feasibility is proven "
            "(unstated release is not release at time 0)",
            detail=detail)
    if unproven_breaches:
        return Finding(
            "temporal.schedule", Verdict.UNKNOWN, unproven_breaches,
            "the defaulted-release schedule breaches these deadlines, "
            "but release times are unstated, so breach is not proven "
            "(an earlier start may be possible)",
            detail=detail)
    if unstated and tasks:
        return Finding(
            "temporal.schedule", Verdict.UNKNOWN, unstated,
            "all stated deadlines are met by the earliest schedule, but "
            "these tasks state no deadline, so deadline feasibility for "
            "them is undecided (not a pass)",
            detail=detail)
    return Finding("temporal.schedule", Verdict.SATISFIED,
                   tuple(t.id for t in tasks),
                   "earliest schedule meets every stated deadline",
                   detail=detail)
