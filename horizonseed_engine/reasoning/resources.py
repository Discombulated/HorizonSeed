"""Resource reasoning: cumulative capacity over time, divisible-demand
allocation (exact max-flow over time slots), indivisible-demand
allocation (fixed-window), and stock dynamics.

Quantities are exact Fractions. A demand with no stated window or amount
is rejected at construction, never defaulted; capacity that is not
stated is not invented.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Iterable, Optional

from .graph_analysis import Dinic
from .types import Finding, ReasoningLimitError, Verdict, frac



@dataclass(frozen=True)
class Demand:
    id: str
    resource: str
    amount: Fraction          # rate (cumulative) or total (allocation)
    start: Fraction           # window start, inclusive
    end: Fraction             # window end, exclusive
    evidence_ids: tuple[str, ...] = ()

    def __post_init__(self):
        if not self.id or not self.resource:
            raise ValueError("demand needs id and resource")
        for name in ("amount", "start", "end"):
            object.__setattr__(self, name, frac(getattr(self, name)))
        if self.amount <= 0:
            raise ValueError("demand amount must be positive")
        if self.end <= self.start:
            raise ValueError("demand window must have positive length")
        object.__setattr__(self, "evidence_ids", tuple(self.evidence_ids))


@dataclass(frozen=True)
class Capacity:
    resource: str
    amount: Fraction
    start: Optional[Fraction] = None   # None = unbounded side, stated as such
    end: Optional[Fraction] = None

    def __post_init__(self):
        object.__setattr__(self, "amount", frac(self.amount))
        if self.amount < 0:
            raise ValueError("capacity cannot be negative")
        if not self.resource:
            raise ValueError("capacity needs resource")
        for name in ("start", "end"):
            v = getattr(self, name)
            object.__setattr__(self, name, None if v is None else frac(v))
        if (self.start is not None and self.end is not None
                and self.end <= self.start):
            raise ValueError("capacity window must have positive length")


def cumulative_profile(demands: Iterable[Demand], resource: str):
    """Sweep line: list of (start, end, total_rate, active_demand_ids)
    over maximal constant segments for one resource."""
    demands = [d for d in demands if d.resource == resource]
    points = sorted({d.start for d in demands} | {d.end for d in demands})
    segments = []
    for lo, hi in zip(points, points[1:]):
        active = [d for d in demands if d.start <= lo < d.end]
        if active:
            segments.append((lo, hi, sum((d.amount for d in active), Fraction(0)),
                             tuple(sorted(d.id for d in active))))
    return segments


def check_cumulative(demands, capacities) -> list[Finding]:
    """Rate demands vs capacity. Overload segments are VIOLATED with the
    contributing demands as core. A resource with demands but no stated
    capacity is UNKNOWN -- capacity is never assumed infinite."""
    demands, capacities = list(demands), list(capacities)
    findings = []
    resources = sorted({d.resource for d in demands})
    for resource in resources:
        caps = [c for c in capacities if c.resource == resource]
        ev = tuple(sorted({e for d in demands if d.resource == resource
                           for e in d.evidence_ids}))
        if not caps:
            findings.append(Finding(
                "resource.cumulative", Verdict.UNKNOWN, (resource,),
                f"demands on {resource!r} but no capacity stated; "
                "feasibility undecidable (capacity not assumed infinite)",
                evidence_ids=ev))
            continue
        overloads, uncovered = [], []
        # Split demand segments at capacity boundaries too: two
        # half-window capacities jointly covering a demand must count,
        # and a sub-segment no capacity window covers is UNKNOWN
        # (capacity unstated for that period), never invented as zero.
        cap_points = {pt for c in caps for pt in (c.start, c.end)
                      if pt is not None}
        for lo, hi, rate, active in cumulative_profile(demands, resource):
            cuts = sorted({lo, hi} | {pt for pt in cap_points
                                      if lo < pt < hi})
            for slo, shi in zip(cuts, cuts[1:]):
                covering = [c for c in caps
                            if (c.start is None or c.start <= slo)
                            and (c.end is None or c.end >= shi)]
                if not covering:
                    uncovered.append((slo, shi, rate, active))
                    continue
                available = sum((c.amount for c in covering), Fraction(0))
                if rate > available:
                    overloads.append((slo, shi, rate, available, active))
        if overloads:
            core = tuple(sorted({d for *_, active in overloads for d in active}))
            findings.append(Finding(
                "resource.cumulative", Verdict.VIOLATED, (resource,),
                f"demand rate exceeds stated capacity for {resource!r} "
                "on the listed segments",
                evidence_ids=ev, core=core,
                derivation=tuple(
                    f"[{lo}, {hi}): demand {rate} > capacity {avail} "
                    f"from {list(active)}"
                    for lo, hi, rate, avail, active in overloads)))
        elif uncovered:
            findings.append(Finding(
                "resource.cumulative", Verdict.UNKNOWN, (resource,),
                f"no capacity stated for {resource!r} on the listed "
                "segments; feasibility there is undecidable (capacity "
                "for another period is not zero capacity here)",
                evidence_ids=ev,
                derivation=tuple(
                    f"[{lo}, {hi}): demand {rate}, capacity unstated "
                    f"from {list(active)}"
                    for lo, hi, rate, active in uncovered)))
        else:
            findings.append(Finding(
                "resource.cumulative", Verdict.SATISFIED, (resource,),
                f"demand rate never exceeds stated capacity for {resource!r}",
                evidence_ids=ev))
    return findings


def allocate_divisible(demands, slot_capacity: dict) -> Finding:
    """Divisible demands, each needing ``amount`` total units of its
    resource across slots in [start, end). ``slot_capacity`` maps
    (resource, slot_start) -> capacity for unit slots [s, s+1); slot
    starts must be integers. Exact via max-flow; the allocation itself
    is returned in detail so it can be checked independently."""
    demands = list(demands)
    if not demands:
        return Finding("resource.allocation_divisible", Verdict.UNKNOWN,
                       explanation="no demands supplied")
    if len({d.id for d in demands}) != len(demands):
        raise ValueError("duplicate demand id in divisible allocation")
    missing_slots = tuple(sorted({
        f"{d.resource}:{slot}" for d in demands
        for slot in range(int(d.start), int(d.end))
        if d.start.denominator == 1 and d.end.denominator == 1
        and (d.resource, slot) not in slot_capacity}))
    if missing_slots:
        return Finding(
            "resource.allocation_divisible", Verdict.UNKNOWN,
            tuple(d.id for d in demands),
            "slot capacity unstated for some slots in the demand "
            "windows; unstated capacity is not zero capacity",
            detail={"missing_slots": missing_slots})
    for d in demands:
        if d.start.denominator != 1 or d.end.denominator != 1:
            raise ValueError("divisible allocation uses integer slots; "
                             f"demand {d.id!r} window is not integral")
    flow = Dinic(["$source", "$sink"])
    demand_edges = {}
    for d in demands:
        edge = flow.add_edge("$source", f"demand:{d.id}", d.amount)
        demand_edges[d.id] = (edge, d.amount)
        for slot in range(int(d.start), int(d.end)):
            key = (d.resource, slot)
            if key in slot_capacity:
                flow.add_edge(f"demand:{d.id}", f"slot:{d.resource}:{slot}",
                              d.amount)
    for (resource, slot), cap in slot_capacity.items():
        flow.add_edge(f"slot:{resource}:{slot}", "$sink", cap)
    total_demand = sum((d.amount for d in demands), Fraction(0))
    achieved = flow.max_flow("$source", "$sink")
    unmet = tuple(sorted(d.id for d in demands
                         if demand_edges[d.id][0][1] > 0))
    if achieved == total_demand:
        return Finding("resource.allocation_divisible", Verdict.SATISFIED,
                       tuple(d.id for d in demands),
                       "divisible demands are jointly allocatable within "
                       "stated slot capacities (max-flow witness)",
                       detail={"total_allocated": str(achieved)})
    return Finding("resource.allocation_divisible", Verdict.VIOLATED, unmet,
                   "divisible demands cannot all be met within stated "
                   "slot capacities, even splitting demands arbitrarily",
                   core=unmet,
                   detail={"total_demand": str(total_demand),
                           "max_allocatable": str(achieved),
                           "shortfall": str(total_demand - achieved)})


def allocate_indivisible(demands, capacity) -> Finding:
    """Fixed-window indivisible rate demands on one resource vs a constant
    capacity. Windows are fixed and scheduling is mandatory, so feasibility
    is exactly the cumulative check -- there is no placement freedom to
    branch over. Flexible placement (NP-hard) is not offered by this API."""
    demands = sorted(demands, key=lambda d: d.id)
    capacity = frac(capacity)
    if not demands:
        return Finding("resource.allocation_indivisible", Verdict.UNKNOWN,
                       explanation="no demands supplied")
    if len({d.resource for d in demands}) > 1:
        raise ValueError("indivisible allocation is per-resource")
    overloads = [(lo, hi, rate, active)
                 for lo, hi, rate, active in
                 cumulative_profile(demands, demands[0].resource)
                 if rate > capacity]
    if overloads:
        core = tuple(sorted({d for *_, active in overloads for d in active}))
        return Finding("resource.allocation_indivisible", Verdict.VIOLATED,
                       core, "fixed-window indivisible demands exceed "
                       "capacity on the listed segments",
                       core=core,
                       derivation=tuple(
                           f"[{lo}, {hi}): demand {rate} > capacity {capacity}"
                           for lo, hi, rate, active in overloads))
    return Finding("resource.allocation_indivisible", Verdict.SATISFIED,
                   tuple(d.id for d in demands),
                   "fixed-window indivisible demands fit within capacity "
                   "at every instant")


@dataclass(frozen=True)
class StockEvent:
    id: str
    time: Fraction
    delta: Fraction        # + production/inflow, - consumption/outflow

    def __post_init__(self):
        object.__setattr__(self, "time", frac(self.time))
        object.__setattr__(self, "delta", frac(self.delta))


def check_stock(initial, events, *, resource: str = "stock") -> Finding:
    """Inventory never negative. Events at the same time are netted
    (order within an instant is unstated, so netting is the only honest
    reading; stated as an assumption)."""
    if frac(initial) < 0:
        raise ValueError("initial stock cannot be negative")
    events = sorted(events, key=lambda e: (e.time, e.id))
    if not events:
        return Finding("resource.stock", Verdict.UNKNOWN, (resource,),
                       "no stock events supplied")
    level, min_level, min_time = frac(initial), frac(initial), None
    by_time: dict[Fraction, Fraction] = {}
    for e in events:
        by_time[e.time] = by_time.get(e.time, Fraction(0)) + e.delta
    trajectory = []
    for time in sorted(by_time):
        level += by_time[time]
        trajectory.append(f"t={time}: {level}")
        if level < min_level:
            min_level, min_time = level, time
    detail = {"trajectory": tuple(trajectory),
              "minimum_level": str(min_level),
              "final_level": str(level)}
    if min_level < 0:
        culprits = tuple(e.id for e in events if e.time <= min_time and e.delta < 0)
        return Finding("resource.stock", Verdict.VIOLATED, (resource,),
                       f"stock of {resource!r} goes negative "
                       f"({min_level} at t={min_time}) under stated flows",
                       assumptions=("same-instant events netted",),
                       core=culprits, detail=detail)
    return Finding("resource.stock", Verdict.SATISFIED, (resource,),
                   f"stock of {resource!r} never goes negative "
                   f"(minimum {min_level})",
                   assumptions=("same-instant events netted",), detail=detail)


def earliest_depletion(initial, production_rate, consumption_rate):
    """Closed-form depletion time for constant rates; None if the stock
    never depletes (production >= consumption), 0 if already empty and
    net-negative. Exact fraction, no simulation step error."""
    initial, prod, cons = frac(initial), frac(production_rate), frac(consumption_rate)
    if prod < 0 or cons < 0:
        raise ValueError("production/consumption rates cannot be negative")
    if initial < 0:
        raise ValueError("initial stock cannot be negative")
    net = cons - prod
    if net <= 0:
        return None
    return initial / net
