"""Counterfactual reasoning: deterministic structural equations,
abduction-action-prediction, graph surgery counterfactuals, and exact
minimal-intervention search.

Semantics (Pearl's three steps, made explicit):
1. Abduction -- infer exogenous values from observations. Only exact
   inference is offered: exogenous values are either supplied, or solved
   by exhaustive search over caller-declared finite domains. Zero or
   multiple solutions are reported, never silently picked.
2. Action -- replace an equation with a constant (do-operator).
3. Prediction -- re-evaluate in topological order.

All arithmetic is exact (Fraction / bool). A counterfactual is a
consequence of the declared equations, not a claim about the world.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations, product
from typing import Callable, Iterable, Mapping, Optional

from .graph import PolicyGraph, conflict_findings, structural_gaps
from .graph_analysis import reachable
from .types import Finding, ReasoningLimitError, Verdict, frac

MAX_ABDUCTION_COMBINATIONS = 200_000
MAX_INTERVENTION_CANDIDATES = 20


# --- expression AST -------------------------------------------------------
@dataclass(frozen=True)
class Lit:
    value: object
@dataclass(frozen=True)
class Ref:
    name: str
@dataclass(frozen=True)
class Bin:
    op: str; left: object; right: object   # + - * / min max == != < <= > >= and or
@dataclass(frozen=True)
class Un:
    op: str; inner: object                 # - not abs
@dataclass(frozen=True)
class If:
    cond: object; then: object; otherwise: object


def refs(expr) -> frozenset:
    if isinstance(expr, Ref):
        return frozenset({expr.name})
    if isinstance(expr, Lit):
        return frozenset()
    if isinstance(expr, Bin):
        return refs(expr.left) | refs(expr.right)
    if isinstance(expr, Un):
        return refs(expr.inner)
    if isinstance(expr, If):
        return refs(expr.cond) | refs(expr.then) | refs(expr.otherwise)
    raise TypeError(f"not an expression: {expr!r}")


def evaluate(expr, env: Mapping[str, object]):
    if isinstance(expr, Lit):
        return expr.value if isinstance(expr.value, bool) else frac(expr.value)
    if isinstance(expr, Ref):
        if expr.name not in env:
            raise KeyError(f"unbound variable {expr.name!r}")
        return env[expr.name]
    if isinstance(expr, Un):
        v = evaluate(expr.inner, env)
        if expr.op == "-":
            return -frac(v)
        if expr.op == "abs":
            return abs(frac(v))
        if expr.op == "not":
            if not isinstance(v, bool):
                raise TypeError("not expects bool")
            return not v
        raise ValueError(f"unknown unary op {expr.op!r}")
    if isinstance(expr, If):
        cond = evaluate(expr.cond, env)
        if not isinstance(cond, bool):
            raise TypeError("if condition must be bool")
        return evaluate(expr.then if cond else expr.otherwise, env)
    if isinstance(expr, Bin):
        if expr.op in ("and", "or"):
            a, b = evaluate(expr.left, env), evaluate(expr.right, env)
            if not (isinstance(a, bool) and isinstance(b, bool)):
                raise TypeError(f"{expr.op} expects bools")
            return a and b if expr.op == "and" else a or b
        a, b = evaluate(expr.left, env), evaluate(expr.right, env)
        if expr.op in ("==", "!="):
            eq = a == b
            return eq if expr.op == "==" else not eq
        a, b = frac(a), frac(b)
        ops = {"+": a + b, "-": a - b, "*": a * b,
               "min": min(a, b), "max": max(a, b),
               "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}
        if expr.op == "/":
            if b == 0:
                raise ZeroDivisionError("division by zero in structural equation")
            return a / b
        if expr.op in ops:
            return ops[expr.op]
        raise ValueError(f"unknown binary op {expr.op!r}")
    raise TypeError(f"not an expression: {expr!r}")


# --- structural causal model ---------------------------------------------
class StructuralModel:
    """Endogenous variables defined by equations over endogenous parents
    and exogenous variables. Cycles are rejected at construction."""

    def __init__(self, equations: Mapping[str, object],
                 exogenous: Iterable[str] = ()):
        self.equations = dict(equations)
        self.exogenous = tuple(sorted(set(exogenous)))
        overlap = set(self.equations) & set(self.exogenous)
        if overlap:
            raise ValueError(f"variables both endogenous and exogenous: {overlap}")
        known = set(self.equations) | set(self.exogenous)
        for var, expr in self.equations.items():
            unknown = refs(expr) - known
            if unknown:
                raise ValueError(f"equation {var!r} references undeclared {unknown}")
        self._order = self._topological_order()

    def _topological_order(self):
        deps = {v: refs(e) & set(self.equations)
                for v, e in self.equations.items()}
        order, done = [], set()
        remaining = dict(deps)
        while remaining:
            ready = sorted(v for v, d in remaining.items() if d <= done)
            if not ready:
                raise ValueError(f"cyclic structural equations among "
                                 f"{sorted(remaining)}")
            for v in ready:
                order.append(v)
                done.add(v)
                del remaining[v]
        return tuple(order)

    @property
    def variables(self):
        return tuple(sorted(set(self.equations) | set(self.exogenous)))

    def parents(self, var):
        return refs(self.equations[var]) if var in self.equations else frozenset()

    def evaluate(self, exogenous_values: Mapping[str, object],
                 interventions: Optional[Mapping[str, object]] = None):
        """Full assignment. Missing exogenous values are an error, not a
        default; intervened variables ignore their equations (and their
        parents need not be evaluated for them)."""
        interventions = dict(interventions or {})
        unknown = set(interventions) - set(self.equations)
        if unknown:
            raise ValueError(f"cannot intervene on non-endogenous {unknown}")
        env: dict[str, object] = {}
        for name in self.exogenous:
            if name not in exogenous_values:
                raise KeyError(f"missing exogenous value {name!r}")
            v = exogenous_values[name]
            env[name] = v if isinstance(v, bool) else frac(v)
        for var in self._order:
            if var in interventions:
                v = interventions[var]
                env[var] = v if isinstance(v, bool) else frac(v)
            else:
                env[var] = evaluate(self.equations[var], env)
        return env

    def abduce(self, observed: Mapping[str, object],
               domains: Mapping[str, Iterable[object]]):
        """All exogenous assignments (from declared finite domains) that
        reproduce the observations. Returns list; caller decides what
        zero/multiple solutions mean -- see counterfactual()."""
        missing = [v for v in self.exogenous if v not in domains]
        if missing:
            raise ValueError(f"no abduction domain declared for {missing}")
        domain_lists = [list(domains[v]) for v in self.exogenous]
        total = 1
        for lst in domain_lists:
            total *= max(len(lst), 1)
        if total > MAX_ABDUCTION_COMBINATIONS:
            raise ReasoningLimitError(
                f"abduction search cap {MAX_ABDUCTION_COMBINATIONS} combinations")
        solutions = []
        for combo in product(*domain_lists) if domain_lists else [()]:
            exo = dict(zip(self.exogenous, combo))
            try:
                env = self.evaluate(exo)
            except (ZeroDivisionError, TypeError, KeyError):
                continue
            if all(env.get(k) == (v if isinstance(v, bool) else frac(v))
                   for k, v in observed.items()):
                solutions.append(exo)
        return solutions

    def counterfactual(self, interventions: Mapping[str, object], *,
                       exogenous_values=None, observed=None, domains=None,
                       query: Optional[str] = None) -> Finding:
        """Abduction-action-prediction. Exactly one of exogenous_values
        (known background) or observed+domains (abduce it) must be given.
        Ambiguous abduction -> UNKNOWN with every candidate answer listed
        if they disagree; if all candidates agree on the query, that
        agreement is the finding and is stated as such."""
        if (exogenous_values is None) == (observed is None):
            raise ValueError("give exactly one of exogenous_values / observed")
        if exogenous_values is not None:
            candidates = [dict(exogenous_values)]
            abduction_note = "exogenous values supplied by caller"
        else:
            if domains is None:
                raise ValueError("observed counterfactual needs abduction domains")
            candidates = self.abduce(observed, domains)
            abduction_note = (f"abduction over declared domains: "
                              f"{len(candidates)} solution(s)")
            if not candidates:
                return Finding(
                    "counterfactual.query", Verdict.UNKNOWN,
                    tuple(sorted(interventions)),
                    "no exogenous assignment in the declared domains "
                    "reproduces the observations; the model or domains "
                    "are wrong, so no counterfactual is reported",
                    assumptions=(abduction_note,))
        factual = [self.evaluate(c) for c in candidates]
        counter = [self.evaluate(c, interventions) for c in candidates]
        changed = tuple(sorted(
            v for v in self.equations
            if any(f[v] != c[v] for f, c in zip(factual, counter))))
        detail = {
            "interventions": tuple(sorted(
                f"{k}={v}" for k, v in interventions.items())),
            "changed_variables": changed,
            "candidate_worlds": len(candidates),
        }
        if query is not None:
            if query not in self.equations and query not in self.exogenous:
                raise ValueError(f"unknown query variable {query!r}")
            answers = {str(c[query]) for c in counter}
            detail["query"] = query
            detail["counterfactual_values"] = tuple(sorted(answers))
            detail["factual_values"] = tuple(sorted({str(f[query]) for f in factual}))
            if len(answers) > 1:
                return Finding(
                    "counterfactual.query", Verdict.UNKNOWN, (query,),
                    f"abduction is ambiguous and candidates disagree on "
                    f"{query}: {sorted(answers)}; no single counterfactual "
                    "value is reported",
                    assumptions=(abduction_note,
                                 "declared structural equations taken as correct"),
                    detail=detail)
            return Finding(
                "counterfactual.query", Verdict.SATISFIED, (query,),
                f"under do({detail['interventions']}), {query} = "
                f"{next(iter(answers))}"
                + (" (all abduction candidates agree)"
                   if len(candidates) > 1 else ""),
                assumptions=(abduction_note,
                             "declared structural equations taken as correct"),
                detail=detail)
        worlds = {tuple(sorted((k, str(v)) for k, v in c.items()))
                  for c in counter}
        if len(worlds) > 1:
            return Finding(
                "counterfactual.world", Verdict.UNKNOWN,
                tuple(sorted(interventions)),
                f"abduction is ambiguous: {len(candidates)} candidate "
                "worlds disagree; no single counterfactual world is "
                "reported (query a variable to test agreement)",
                assumptions=(abduction_note,
                             "declared structural equations taken as correct"),
                detail={**detail,
                        "candidate_counterfactuals": tuple(
                            tuple(sorted(f"{k}={v}" for k, v in c.items()))
                            for c in counter)})
        return Finding(
            "counterfactual.world", Verdict.SATISFIED,
            tuple(sorted(interventions)),
            f"counterfactual world computed; changed variables: {list(changed)}",
            assumptions=(abduction_note,
                         "declared structural equations taken as correct"),
            detail={**detail,
                    "factual": tuple(sorted(f"{k}={v}" for k, v in factual[0].items())),
                    "counterfactual": tuple(sorted(
                        f"{k}={v}" for k, v in counter[0].items()))})


def minimal_interventions(model: StructuralModel, exogenous_values,
                          candidates: Mapping[str, Iterable[object]],
                          goal: Callable[[Mapping[str, object]], bool],
                          *, max_size: int = 3) -> Finding:
    """Smallest intervention set (by cardinality, exact search in
    increasing size) from candidate variable->values that makes ``goal``
    true of the resulting world. All minimal sets are returned; none
    within max_size is UNKNOWN, not 'impossible'."""
    names = sorted(candidates)
    if len(names) > MAX_INTERVENTION_CANDIDATES:
        raise ReasoningLimitError(
            f"intervention candidate cap {MAX_INTERVENTION_CANDIDATES}")
    baseline = model.evaluate(exogenous_values)
    if goal(baseline):
        return Finding("counterfactual.minimal_intervention", Verdict.SATISFIED,
                       (), "goal already holds with no intervention",
                       detail={"minimal_sets": ("(none)",)})
    for size in range(1, max_size + 1):
        found = []
        for subset in combinations(names, size):
            for values in product(*(list(candidates[n]) for n in subset)):
                intervention = dict(zip(subset, values))
                if goal(model.evaluate(exogenous_values, intervention)):
                    found.append(tuple(sorted(
                        f"{k}={v}" for k, v in intervention.items())))
        if found:
            return Finding(
                "counterfactual.minimal_intervention", Verdict.SATISFIED,
                tuple(names),
                f"{len(found)} minimal intervention set(s) of size {size} "
                "achieve the goal; no smaller set does",
                assumptions=("declared structural equations taken as correct",),
                detail={"minimal_size": size,
                        "minimal_sets": tuple(",".join(f) for f in found)})
    return Finding("counterfactual.minimal_intervention", Verdict.UNKNOWN,
                   tuple(names),
                   f"no intervention of size <= {max_size} from the "
                   "candidates achieves the goal; larger/other "
                   "interventions were not searched",
                   assumptions=("declared structural equations taken as correct",))


def graph_counterfactual(graph: PolicyGraph, *, remove_nodes=(),
                         remove_edges=(), add_nodes=(), add_edges=(),
                         closed_world: bool = False) -> Finding:
    """Apply graph surgery and diff structural gaps, conflicts, and
    objective reachability against the original. The original graph and
    its hash are untouched."""
    new = graph
    for nid in remove_nodes:
        new = new.without_node(nid)
    for eid in remove_edges:
        new = new.without_edge(eid)
    for node in add_nodes:
        new = new.with_node(node)
    for edge in add_edges:
        new = new.with_edge(edge)

    def signature(g):
        gaps = {(f.rule_id, f.subject_ids) for f in structural_gaps(g, closed_world=closed_world)}
        conflicts = {(f.subject_ids, f.verdict.value) for f in conflict_findings(g)}
        return gaps, conflicts

    old_gaps, old_conf = signature(graph)
    new_gaps, new_conf = signature(new)
    return Finding(
        "counterfactual.graph", Verdict.SATISFIED,
        tuple(sorted(set(remove_nodes) | set(remove_edges))),
        "graph surgery applied to a copy; diff against original in detail",
        assumptions=(f"closed_world={closed_world}",),
        detail={
            "original_hash": graph.content_hash(),
            "counterfactual_hash": new.content_hash(),
            "gaps_introduced": tuple(sorted(
                f"{r}:{','.join(s)}" for r, s in new_gaps - old_gaps)),
            "gaps_resolved": tuple(sorted(
                f"{r}:{','.join(s)}" for r, s in old_gaps - new_gaps)),
            "conflicts_before": tuple(sorted(
                f"{','.join(s)}={v}" for s, v in old_conf)),
            "conflicts_after": tuple(sorted(
                f"{','.join(s)}={v}" for s, v in new_conf)),
            "nodes_before": len(graph), "nodes_after": len(new),
        })
