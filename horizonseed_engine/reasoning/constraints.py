"""Numeric constraint reasoning: exact linear feasibility over the
rationals via Fourier-Motzkin elimination, per-variable tightest bounds,
and deletion-minimal infeasible cores.

Exactness over scale: FM is exponential in the worst case, so caps raise
ReasoningLimitError rather than approximate. Coefficients are Fractions;
``0.1`` means exactly 1/10 (see types.frac). No variable gets a silent
default bound -- an unbounded variable reports an unbounded side.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Iterable, Mapping, Optional

from .types import Finding, ReasoningLimitError, Verdict, frac

MAX_VARS = 24
MAX_INEQUALITIES = 4000
SENSES = ("<=", ">=", "==", "<", ">")


@dataclass(frozen=True)
class LinearConstraint:
    """``sum(coeffs[v] * v) <sense> rhs`` with exact rational coefficients."""
    id: str
    coeffs: tuple[tuple[str, Fraction], ...]
    sense: str
    rhs: Fraction
    evidence_ids: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()

    def __init__(self, id, coeffs: Mapping[str, object], sense, rhs,
                 evidence_ids=(), assumptions=()):
        if not id:
            raise ValueError("constraint needs an id")
        if sense not in SENSES:
            raise ValueError(f"sense must be one of {SENSES}")
        items = tuple(sorted((str(k), frac(v)) for k, v in coeffs.items()
                             if frac(v) != 0))
        object.__setattr__(self, "id", id)
        object.__setattr__(self, "coeffs", items)
        object.__setattr__(self, "sense", sense)
        object.__setattr__(self, "rhs", frac(rhs))
        object.__setattr__(self, "evidence_ids", tuple(evidence_ids))
        object.__setattr__(self, "assumptions", tuple(assumptions))

    @property
    def variables(self) -> frozenset:
        return frozenset(k for k, _ in self.coeffs)

    def render(self) -> str:
        lhs = " + ".join(f"{c}*{v}" if c != 1 else v for v, c in self.coeffs) or "0"
        return f"{lhs} {self.sense} {self.rhs}"

    def evaluate(self, assignment: Mapping[str, object]) -> Optional[bool]:
        """None if a needed variable is unassigned (not treated as 0)."""
        total = Fraction(0)
        for var, coeff in self.coeffs:
            if var not in assignment:
                return None
            total += coeff * frac(assignment[var])
        return {"<=": total <= self.rhs, ">=": total >= self.rhs,
                "==": total == self.rhs, "<": total < self.rhs,
                ">": total > self.rhs}[self.sense]


# Internal form: (coeffs dict, rhs, strict) meaning sum <= rhs (or < rhs).
def _normalise(constraints):
    ineqs = []
    for c in constraints:
        coeffs = dict(c.coeffs)
        if c.sense in ("<=", "<"):
            ineqs.append((coeffs, c.rhs, c.sense == "<"))
        elif c.sense in (">=", ">"):
            ineqs.append(({k: -v for k, v in coeffs.items()}, -c.rhs,
                          c.sense == ">"))
        else:  # ==
            ineqs.append((coeffs, c.rhs, False))
            ineqs.append(({k: -v for k, v in coeffs.items()}, -c.rhs, False))
    return ineqs


def _eliminate(ineqs, variables):
    """Fourier-Motzkin: eliminate ``variables`` in order, return the
    projected inequality system over the remaining variables."""
    ineqs = [(dict(c), r, s) for c, r, s in ineqs]
    for var in variables:
        pos, neg, rest = [], [], []
        for coeffs, rhs, strict in ineqs:
            a = coeffs.get(var, Fraction(0))
            (pos if a > 0 else neg if a < 0 else rest).append((coeffs, rhs, strict))
        combined = list(rest)
        for pc, pr, ps in pos:
            for nc, nr, ns in neg:
                # pc: a*x + P <= pr (a>0); nc: -b*x + N <= nr (b>0)
                # eliminate x: b*(pc) + a*(nc)  ->  b*P + a*N <= b*pr + a*nr
                a, b = pc[var], -nc[var]
                coeffs: dict[str, Fraction] = {}
                for src, scale in ((pc, b), (nc, a)):
                    for k, v in src.items():
                        if k != var:
                            coeffs[k] = coeffs.get(k, Fraction(0)) + scale * v
                coeffs = {k: v for k, v in coeffs.items() if v != 0}
                combined.append((coeffs, b * pr + a * nr, ps or ns))
                if len(combined) > MAX_INEQUALITIES:
                    raise ReasoningLimitError(
                        f"Fourier-Motzkin cap {MAX_INEQUALITIES} inequalities; "
                        "refusing to approximate")
        # drop exact duplicates to slow blow-up
        seen, deduped = set(), []
        for coeffs, rhs, strict in combined:
            key = (tuple(sorted(coeffs.items())), rhs, strict)
            if key not in seen:
                seen.add(key)
                deduped.append((coeffs, rhs, strict))
        ineqs = deduped
    return ineqs


def _feasible_ineqs(ineqs, variables) -> bool:
    projected = _eliminate(ineqs, variables)
    for coeffs, rhs, strict in projected:
        if coeffs:
            continue  # variables remain only if caller kept some
        if strict and not Fraction(0) < rhs:
            return False
        if not strict and not Fraction(0) <= rhs:
            return False
    return True


def _all_variables(constraints):
    ids = [c.id for c in constraints]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate linear constraint id")
    out = set()
    for c in constraints:
        out |= c.variables
    if len(out) > MAX_VARS:
        raise ReasoningLimitError(f"linear variables cap {MAX_VARS}")
    return sorted(out)


def is_feasible(constraints: Iterable[LinearConstraint]) -> bool:
    constraints = list(constraints)
    return _feasible_ineqs(_normalise(constraints), _all_variables(constraints))


def variable_bounds(constraints, var: str):
    """Tightest (low, high) for ``var``; None side = unbounded. Bounds are
    infima/suprema: with strict constraints the bound itself may not be
    attainable, which the caller can test via is_feasible with var pinned.
    Raises ValueError if the system is infeasible."""
    constraints = list(constraints)
    if not is_feasible(constraints):
        raise ValueError("infeasible system has no bounds")
    variables = _all_variables(constraints)
    if var not in variables:
        raise ValueError(f"variable {var!r} does not appear in constraints")
    projected = _eliminate(_normalise(constraints),
                           [v for v in variables if v != var])
    low = high = None
    for coeffs, rhs, strict in projected:
        a = coeffs.get(var, Fraction(0))
        if a == 0:
            if (strict and not 0 < rhs) or (not strict and not 0 <= rhs):
                raise ValueError("infeasible system has no bounds")
            continue
        bound = rhs / a
        if a > 0:
            high = bound if high is None else min(high, bound)
        else:
            low = bound if low is None else max(low, bound)
    return low, high


def check_feasibility(constraints) -> Finding:
    constraints = list(constraints)
    if not constraints:
        return Finding("constraint.feasibility", Verdict.UNKNOWN,
                       explanation="no numeric constraints supplied")
    ev = tuple(sorted({e for c in constraints for e in c.evidence_ids}))
    asm = tuple(sorted({s for c in constraints for s in c.assumptions}))
    if is_feasible(constraints):
        bounds = {}
        for var in _all_variables(constraints):
            lo, hi = variable_bounds(constraints, var)
            bounds[var] = f"[{lo if lo is not None else '-inf'}, " \
                          f"{hi if hi is not None else '+inf'}]"
        return Finding(
            "constraint.feasibility", Verdict.SATISFIED,
            tuple(c.id for c in constraints),
            "linear constraints are jointly feasible over the rationals; "
            "per-variable bounds are tightest derivable (unbounded sides "
            "shown as inf, never defaulted)",
            assumptions=asm, evidence_ids=ev,
            detail={"bounds": tuple(sorted(f"{k}={v}" for k, v in bounds.items()))})
    core = list(constraints)
    for cand in list(core):
        trial = [c for c in core if c is not cand]
        if trial and not is_feasible(trial):
            core = trial
    core_ids = tuple(c.id for c in core)
    by_id = {c.id: c for c in constraints}
    return Finding(
        "constraint.feasibility", Verdict.VIOLATED, core_ids,
        "linear constraints are jointly infeasible; core is "
        "deletion-minimal (removing any member restores feasibility)",
        assumptions=asm, evidence_ids=ev, core=core_ids,
        derivation=tuple(f"{i}: {by_id[i].render()}" for i in core_ids))
