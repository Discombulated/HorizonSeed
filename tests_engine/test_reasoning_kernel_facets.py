"""Progress 31 facets: logical / temporal / numeric constraint.
Synthetic fixtures only."""
from fractions import Fraction

import pytest

from horizonseed_engine.reasoning import Verdict
from horizonseed_engine.reasoning.constraints import (
    LinearConstraint, check_feasibility, is_feasible, variable_bounds,
)
from horizonseed_engine.reasoning.logical import (
    Assertion, check_consistency, check_entailment, evaluate, parse,
    render, satisfiable,
)
from horizonseed_engine.reasoning.temporal import (
    DifferenceConstraint, Interval, Task, TemporalNetwork, allen, at,
    between, check_schedule, duration,
)


# --- logical ---------------------------------------------------------------
def test_parser_precedence_and_render_roundtrip():
    f = parse("a & b -> !c | d <-> e")
    assert render(parse(render(f))) == render(f)
    assert evaluate(parse("a and not b"), {"a": True, "b": False}) is True
    with pytest.raises(ValueError):
        parse("a &")
    with pytest.raises(ValueError):
        parse("a b")


def test_kleene_three_valued_evaluation():
    assert evaluate(parse("a & b"), {"a": False}) is False
    assert evaluate(parse("a | b"), {"a": True}) is True
    assert evaluate(parse("a & b"), {"a": True}) is None
    assert evaluate(parse("!a"), {}) is None


def test_sat_model_is_witness_and_absent_vars_unconstrained():
    model = satisfiable([parse("x -> y"), parse("x")])
    assert model["x"] is True and model["y"] is True
    assert satisfiable([parse("x"), parse("!x")]) is None
    assert satisfiable([parse("x | y")]) is not None


def test_consistency_core_is_deletion_minimal():
    assertions = [Assertion("keep1", "x -> y"), Assertion("keep2", "x"),
                  Assertion("keep3", "!y"), Assertion("noise", "z | !z")]
    f = check_consistency(assertions)
    assert f.verdict is Verdict.VIOLATED
    assert set(f.core) == {"keep1", "keep2", "keep3"}
    for dropped in f.core:
        rest = [a for a in assertions if a.id != dropped]
        assert check_consistency(rest).verdict is Verdict.SATISFIED
    assert check_consistency([]).verdict is Verdict.UNKNOWN


def test_entailment_three_outcomes_and_no_explosion():
    premises = [Assertion("p1", "x -> y"), Assertion("p2", "x")]
    assert check_entailment(premises, "y").verdict is Verdict.SATISFIED
    assert check_entailment(premises, "!y").verdict is Verdict.VIOLATED
    assert check_entailment(premises, "z").verdict is Verdict.UNKNOWN
    inconsistent = premises + [Assertion("p3", "!y")]
    f = check_entailment(inconsistent, "anything")
    assert f.verdict is Verdict.UNKNOWN  # ex falso is not a finding


# --- temporal --------------------------------------------------------------
def test_stn_consistent_windows_are_tightest():
    net = TemporalNetwork(at("a", 0, cid="a") + between("b", 3, 10, cid="b") +
                          duration("a", "b", 4, 6, cid="dur"))
    f = net.check()
    assert f.verdict is Verdict.SATISFIED
    assert net.window("b") == (Fraction(4), Fraction(6))
    assert net.window("a") == (Fraction(0), Fraction(0))


def test_stn_inconsistent_core():
    net = TemporalNetwork(at("a", 0, cid="a") + at("b", 5, cid="b") +
                          [DifferenceConstraint("back", "b", "a", -10)])
    f = net.check()
    assert f.verdict is Verdict.VIOLATED
    assert "back" in f.core
    # deletion-minimal: dropping any core member restores consistency
    for dropped in f.core:
        trial = TemporalNetwork([c for c in net.constraints if c.id != dropped])
        assert trial.is_consistent()


def test_allen_relations():
    a, b = Interval("a", "a_s", "a_e"), Interval("b", "b_s", "b_e")
    # a before b, but both pinned to overlap -> inconsistent
    cons = allen("before", a, b, cid="rel") + at("a_s", 0, cid="as") + \
        at("a_e", 10, cid="ae") + at("b_s", 5, cid="bs") + at("b_e", 15, cid="be")
    assert not TemporalNetwork(cons).is_consistent()
    cons = allen("overlaps", a, b, cid="rel") + at("a_s", 0, cid="as") + \
        at("a_e", 10, cid="ae") + at("b_s", 5, cid="bs") + at("b_e", 15, cid="be")
    assert TemporalNetwork(cons).is_consistent()
    with pytest.raises(ValueError):
        allen("sideways", a, b, cid="x")


def test_schedule_deadline_breach_and_unstated_deadline():
    tasks = [Task("design", 5, release=0, deadline=10),
             Task("build", 8, release=0, after=("design",), deadline=12)]
    f = check_schedule(tasks)
    assert f.verdict is Verdict.VIOLATED and f.core == ("build",)
    assert dict(f.detail)["critical_path"] == ("design", "build")
    ok = [Task("design", 5, release=0, deadline=10),
          Task("build", 8, release=0, after=("design",), deadline=20)]
    assert check_schedule(ok).verdict is Verdict.SATISFIED
    unstated = [Task("design", 5), Task("build", 8, after=("design",))]
    assert check_schedule(unstated).verdict is Verdict.UNKNOWN
    cyclic = [Task("a", 1, after=("b",)), Task("b", 1, after=("a",))]
    assert check_schedule(cyclic).verdict is Verdict.VIOLATED


# --- numeric constraints ---------------------------------------------------
def test_linear_feasibility_and_core():
    cons = [LinearConstraint("cap", {"x": 1, "y": 1}, "<=", 10),
            LinearConstraint("floor_x", {"x": 1}, ">=", 8),
            LinearConstraint("floor_y", {"y": 1}, ">=", 8),
            LinearConstraint("noise", {"x": 1}, "<=", 100)]
    f = check_feasibility(cons)
    assert f.verdict is Verdict.VIOLATED
    assert set(f.core) == {"cap", "floor_x", "floor_y"}
    assert check_feasibility([]).verdict is Verdict.UNKNOWN


def test_linear_bounds_exact_and_unbounded_not_defaulted():
    cons = [LinearConstraint("cap", {"x": 1, "y": 1}, "<=", "10"),
            LinearConstraint("y_nonneg", {"y": 1}, ">=", 0),
            LinearConstraint("x_floor", {"x": 2}, ">=", 1)]
    assert variable_bounds(cons, "x") == (Fraction(1, 2), Fraction(10))
    lo, hi = variable_bounds(cons, "y")
    assert lo == 0 and hi == Fraction(19, 2)
    # no lower bound stated for z -> unbounded side is None, not 0
    cons2 = [LinearConstraint("c", {"z": 1}, "<=", 5)]
    assert variable_bounds(cons2, "z") == (None, Fraction(5))


def test_linear_strict_and_equality_and_decimal_exactness():
    assert not is_feasible([LinearConstraint("a", {"x": 1}, "<", 1),
                            LinearConstraint("b", {"x": 1}, ">=", 1)])
    assert is_feasible([LinearConstraint("a", {"x": 1, "y": -1}, "==", 0),
                        LinearConstraint("b", {"x": 1}, "==", "0.1")])
    # 0.1 + 0.2 == 0.3 exactly in this kernel (decimal semantics)
    assert is_feasible([LinearConstraint("a", {"x": 1}, "==", 0.1),
                        LinearConstraint("b", {"y": 1}, "==", 0.2),
                        LinearConstraint("c", {"x": 1, "y": 1}, "==", 0.3)])
    c = LinearConstraint("a", {"x": 1, "y": 1}, "<=", 3)
    assert c.evaluate({"x": 1}) is None  # unassigned is not zero


def test_sat_matches_brute_force_on_seeded_random_formulas():
    import itertools
    import random
    rng = random.Random(20261218)
    names = ["a", "b", "c", "d"]

    def rand_formula(depth):
        if depth == 0 or rng.random() < 0.3:
            return parse(rng.choice(names))
        op = rng.choice(["&", "|", "->", "<->"])
        left, right = rand_formula(depth - 1), rand_formula(depth - 1)
        f = parse(f"({render(left)} {op} {render(right)})")
        return parse(f"!({render(f)})") if rng.random() < 0.2 else f

    for _ in range(200):
        formulas = [rand_formula(3) for _ in range(rng.randint(1, 4))]
        brute = any(
            all(evaluate(f, dict(zip(names, vals))) for f in formulas)
            for vals in itertools.product([False, True], repeat=len(names)))
        assert (satisfiable(formulas) is not None) == brute


def test_reasoning_package_is_isolated_from_pipeline_and_models():
    import pathlib
    pkg = pathlib.Path(__file__).resolve().parent.parent / \
        "horizonseed_engine" / "reasoning"
    forbidden = ("model_client", "pipeline", "extraction", "pairing",
                 "requests", "urllib", "socket", "open(")
    for path in pkg.glob("*.py"):
        for line in path.read_text().splitlines():
            stripped = line.strip()
            if stripped.startswith(("import ", "from ")):
                for token in forbidden:
                    assert token not in stripped, \
                        f"{path.name} imports {token}: {stripped}"
