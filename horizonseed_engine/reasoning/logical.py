"""Logical reasoning: propositional formulas, three-valued evaluation,
exact SAT (DPLL over a Tseitin encoding), minimal unsat cores, entailment.

No heuristics that can flip an answer: DPLL is complete, cores are
deletion-minimised, and caps raise ReasoningLimitError instead of
returning a guess. A model returned for a satisfiable set is a witness;
variables absent from it are unconstrained, not false.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Mapping, Optional

from .types import Finding, ReasoningLimitError, Verdict

MAX_VARS = 512
MAX_CLAUSES = 20000


# --- formula AST ---------------------------------------------------------
@dataclass(frozen=True)
class Var:
    name: str
@dataclass(frozen=True)
class Const:
    value: bool
@dataclass(frozen=True)
class Not:
    inner: object
@dataclass(frozen=True)
class And:
    parts: tuple
    def __init__(self, *parts): object.__setattr__(self, "parts", tuple(parts))
@dataclass(frozen=True)
class Or:
    parts: tuple
    def __init__(self, *parts): object.__setattr__(self, "parts", tuple(parts))
@dataclass(frozen=True)
class Implies:
    left: object; right: object
@dataclass(frozen=True)
class Iff:
    left: object; right: object

Formula = object  # union of the node types above


def variables(f) -> frozenset:
    if isinstance(f, Var):
        return frozenset({f.name})
    if isinstance(f, Const):
        return frozenset()
    if isinstance(f, Not):
        return variables(f.inner)
    if isinstance(f, (And, Or)):
        out = frozenset()
        for p in f.parts:
            out |= variables(p)
        return out
    if isinstance(f, (Implies, Iff)):
        return variables(f.left) | variables(f.right)
    raise TypeError(f"not a formula: {f!r}")


def evaluate(f, assignment: Mapping[str, bool]) -> Optional[bool]:
    """Kleene three-valued evaluation: None = undecided by this partial
    assignment. ``False and unknown`` is False; ``True or unknown`` True."""
    if isinstance(f, Var):
        return assignment.get(f.name)
    if isinstance(f, Const):
        return f.value
    if isinstance(f, Not):
        v = evaluate(f.inner, assignment)
        return None if v is None else not v
    if isinstance(f, And):
        vals = [evaluate(p, assignment) for p in f.parts]
        if False in vals:
            return False
        return True if all(v is True for v in vals) else None
    if isinstance(f, Or):
        vals = [evaluate(p, assignment) for p in f.parts]
        if True in vals:
            return True
        return False if all(v is False for v in vals) else None
    if isinstance(f, Implies):
        return evaluate(Or(Not(f.left), f.right), assignment)
    if isinstance(f, Iff):
        a, b = evaluate(f.left, assignment), evaluate(f.right, assignment)
        return None if a is None or b is None else a == b
    raise TypeError(f"not a formula: {f!r}")


def render(f) -> str:
    if isinstance(f, Var):
        return f.name
    if isinstance(f, Const):
        return "true" if f.value else "false"
    if isinstance(f, Not):
        return f"!{render(f.inner)}" if isinstance(f.inner, (Var, Const)) \
            else f"!({render(f.inner)})"
    if isinstance(f, And):
        return "(" + " & ".join(render(p) for p in f.parts) + ")"
    if isinstance(f, Or):
        return "(" + " | ".join(render(p) for p in f.parts) + ")"
    if isinstance(f, Implies):
        return f"({render(f.left)} -> {render(f.right)})"
    if isinstance(f, Iff):
        return f"({render(f.left)} <-> {render(f.right)})"
    raise TypeError(f"not a formula: {f!r}")


# --- parser --------------------------------------------------------------
_TOKEN = re.compile(r"\s*(<->|->|[!~&|()]|[A-Za-z_][A-Za-z0-9_.]*)")


def parse(text: str):
    """Parse ``a & (b -> !c)``, keywords and/or/not/true/false also work.
    Precedence: <-> lowest, then -> (right-assoc), |, &, ! highest."""
    raw, pos = [], 0
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m:
            if text[pos:].strip() == "":
                break
            raise ValueError(f"unparseable at {text[pos:pos+12]!r}")
        raw.append(m.group(1))
        pos = m.end()
    toks = [{"and": "&", "or": "|", "not": "!"}.get(t.lower(), t) for t in raw]
    idx = 0

    def peek():
        return toks[idx] if idx < len(toks) else None

    def take(tok=None):
        nonlocal idx
        if tok is not None and peek() != tok:
            raise ValueError(f"expected {tok!r}, got {peek()!r}")
        idx += 1
        return toks[idx - 1]

    def p_iff():
        left = p_implies()
        while peek() == "<->":
            take(); left = Iff(left, p_implies())
        return left

    def p_implies():
        left = p_or()
        if peek() == "->":
            take(); return Implies(left, p_implies())
        return left

    def p_or():
        parts = [p_and()]
        while peek() == "|":
            take(); parts.append(p_and())
        return parts[0] if len(parts) == 1 else Or(*parts)

    def p_and():
        parts = [p_unary()]
        while peek() == "&":
            take(); parts.append(p_unary())
        return parts[0] if len(parts) == 1 else And(*parts)

    def p_unary():
        if peek() in ("!", "~"):
            take(); return Not(p_unary())
        if peek() == "(":
            take(); inner = p_iff(); take(")"); return inner
        tok = peek()
        if tok is None or tok in ("&", "|", ")", "->", "<->"):
            raise ValueError(f"expected operand, got {tok!r}")
        take()
        if tok.lower() == "true":
            return Const(True)
        if tok.lower() == "false":
            return Const(False)
        return Var(tok)

    formula = p_iff()
    if idx != len(toks):
        raise ValueError(f"trailing tokens: {toks[idx:]}")
    return formula


# --- SAT: Tseitin + DPLL --------------------------------------------------
def _tseitin(formulas):
    """Return (clauses, var_index). Literals are nonzero ints, sign = polarity."""
    index: dict[str, int] = {}
    clauses: list[tuple[int, ...]] = []

    def lit_for(name):
        if name not in index:
            index[name] = len(index) + 1
        return index[name]

    def encode(f) -> int:
        if isinstance(f, Var):
            return lit_for(f.name)
        if isinstance(f, Const):
            aux = lit_for(f"$const{len(index)}")
            clauses.append((aux,) if f.value else (-aux,))
            return aux
        if isinstance(f, Not):
            return -encode(f.inner)
        if isinstance(f, Implies):
            return encode(Or(Not(f.left), f.right))
        if isinstance(f, Iff):
            return encode(And(Implies(f.left, f.right), Implies(f.right, f.left)))
        if isinstance(f, (And, Or)):
            if not f.parts:
                return encode(Const(isinstance(f, And)))
            if len(f.parts) == 1:
                return encode(f.parts[0])
            aux = lit_for(f"$aux{len(index)}")
            subs = [encode(p) for p in f.parts]
            if isinstance(f, And):
                for s in subs:
                    clauses.append((-aux, s))
                clauses.append(tuple([aux] + [-s for s in subs]))
            else:
                for s in subs:
                    clauses.append((aux, -s))
                clauses.append(tuple([-aux] + subs))
            return aux
        raise TypeError(f"not a formula: {f!r}")

    for f in formulas:
        clauses.append((encode(f),))
    if len(index) > MAX_VARS or len(clauses) > MAX_CLAUSES:
        raise ReasoningLimitError(
            f"SAT size cap: {len(index)} vars / {len(clauses)} clauses")
    return clauses, index


def _dpll(clauses, assignment: dict[int, bool]):
    """Complete DPLL with unit propagation. Returns model dict or None."""
    # unit propagation to fixpoint
    while True:
        unit = None
        all_sat = True
        for clause in clauses:
            unassigned = []
            satisfied = False
            for lit in clause:
                val = assignment.get(abs(lit))
                if val is None:
                    unassigned.append(lit)
                elif val == (lit > 0):
                    satisfied = True
                    break
            if satisfied:
                continue
            all_sat = False
            if not unassigned:
                return None                      # conflict
            if len(unassigned) == 1:
                unit = unassigned[0]
                break
        if all_sat:
            return assignment
        if unit is None:
            break
        assignment = {**assignment, abs(unit): unit > 0}
    # branch on first unassigned variable in an unsatisfied clause
    branch = None
    for clause in clauses:
        if any(assignment.get(abs(l)) == (l > 0) for l in clause):
            continue
        for lit in clause:
            if abs(lit) not in assignment:
                branch = abs(lit)
                break
        if branch:
            break
    if branch is None:
        return assignment
    for value in (True, False):
        result = _dpll(clauses, {**assignment, branch: value})
        if result is not None:
            return result
    return None


def satisfiable(formulas) -> Optional[dict[str, bool]]:
    """Model (original variables only; absent = unconstrained) or None if UNSAT."""
    formulas = list(formulas)
    clauses, index = _tseitin(formulas)
    model = _dpll(clauses, {})
    if model is None:
        return None
    return {name: model[i] for name, i in index.items()
            if not name.startswith("$") and i in model}


# --- named assertions, cores, entailment ---------------------------------
@dataclass(frozen=True)
class Assertion:
    id: str
    formula: object
    evidence_ids: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()

    def __post_init__(self):
        if not self.id:
            raise ValueError("assertion needs an id")
        if isinstance(self.formula, str):
            object.__setattr__(self, "formula", parse(self.formula))
        object.__setattr__(self, "evidence_ids", tuple(self.evidence_ids))
        object.__setattr__(self, "assumptions", tuple(self.assumptions))


def _minimal_core(assertions) -> tuple[str, ...]:
    """Deletion-minimal unsat subset: removing any member makes it SAT.
    (Minimal, not guaranteed minimum-cardinality; stated as such.)"""
    core = list(assertions)
    for candidate in list(core):
        trial = [a for a in core if a is not candidate]
        if satisfiable([a.formula for a in trial]) is None:
            core = trial
    return tuple(a.id for a in core)


def check_consistency(assertions) -> Finding:
    assertions = list(assertions)
    if not assertions:
        return Finding("logic.consistency", Verdict.UNKNOWN,
                       explanation="no assertions supplied; nothing to check")
    model = satisfiable([a.formula for a in assertions])
    ev = tuple(sorted({e for a in assertions for e in a.evidence_ids}))
    asm = tuple(sorted({s for a in assertions for s in a.assumptions}))
    if model is not None:
        return Finding(
            "logic.consistency", Verdict.SATISFIED,
            tuple(a.id for a in assertions),
            "assertions are jointly satisfiable; witness model in detail "
            "(variables absent from the model are unconstrained, not false)",
            assumptions=asm, evidence_ids=ev,
            derivation=tuple(render(a.formula) for a in assertions),
            detail={"model": tuple(sorted(f"{k}={str(v).lower()}"
                                           for k, v in model.items()))})
    core = _minimal_core(assertions)
    by_id = {a.id: a for a in assertions}
    return Finding(
        "logic.consistency", Verdict.VIOLATED, core,
        "assertions are jointly unsatisfiable; core is deletion-minimal "
        "(removing any core member restores satisfiability)",
        assumptions=asm, evidence_ids=ev, core=core,
        derivation=tuple(f"{i}: {render(by_id[i].formula)}" for i in core))


def check_entailment(assertions, query, *, query_id: str = "query") -> Finding:
    """Does the assertion set entail ``query``? Inconsistent premises do
    NOT count as entailment here (no explosion): reported separately."""
    assertions = list(assertions)
    if isinstance(query, str):
        query = parse(query)
    ev = tuple(sorted({e for a in assertions for e in a.evidence_ids}))
    if satisfiable([a.formula for a in assertions]) is None:
        return Finding("logic.entailment", Verdict.UNKNOWN, (query_id,),
                       "premises are inconsistent, so entailment is not "
                       "reported (ex falso is not a finding)",
                       evidence_ids=ev,
                       core=_minimal_core(assertions) if assertions else ())
    counter = satisfiable([a.formula for a in assertions] + [Not(query)])
    if counter is None:
        return Finding("logic.entailment", Verdict.SATISFIED, (query_id,),
                       f"premises entail {render(query)}",
                       evidence_ids=ev,
                       derivation=(f"premises + !({render(query)}) is UNSAT",))
    also = satisfiable([a.formula for a in assertions] + [query])
    if also is None:
        return Finding("logic.entailment", Verdict.VIOLATED, (query_id,),
                       f"premises entail the negation of {render(query)}",
                       evidence_ids=ev,
                       detail={"counterexample_model": tuple(sorted(
                           f"{k}={str(v).lower()}" for k, v in counter.items()))})
    return Finding("logic.entailment", Verdict.UNKNOWN, (query_id,),
                   f"premises decide neither {render(query)} nor its negation",
                   evidence_ids=ev,
                   detail={"model_with_query_true": tuple(sorted(
                               f"{k}={str(v).lower()}" for k, v in also.items())),
                           "model_with_query_false": tuple(sorted(
                               f"{k}={str(v).lower()}" for k, v in counter.items()))})
