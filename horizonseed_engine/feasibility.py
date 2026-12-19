"""Quantitative feasibility. Three states, never confused:
impossible (target > hard ceiling), improbable (within ceiling but above
a stated percentile/expected yield), unsupported (missing inputs).

Assumptions are explicit and enforced, never silently invented:
- All quantities in one call share units (caller-stated); the module
  cannot detect a units mismatch, so results echo inputs + formula.
- yield_rate is a fraction in [0, 1]; >1 would manufacture output
  from nothing and is rejected, not clamped.
- Inputs must be finite and >= 0 (booleans rejected); computed
  results that overflow to inf are errors, never reported -- inf in
  a result would serialise as invalid JSON and read as a finding.
- The 10% "improbable" band is a stated heuristic convention, not a
  probability. No distribution is assumed anywhere in this module.
- Deterministic arithmetic on stated inputs only: "feasible" means
  feasible_on_stated_inputs, never feasible in the world.
- Missing inputs are never defaulted. Yield, resupply, attrition,
  training lag and required duration have no silent 1.0/0.0 fallback:
  omit one and the state is "unsupported" with the missing names
  listed (the arithmetic that does not need it may still be reported,
  labelled as unjudged). Callers who mean zero/perfect yield must say
  so explicitly, so the assumption is in the record.
- documented_production_ceiling() is the evidence-facing entry point:
  every numeric input must carry value + unit + provenance (doc_id,
  span, quote) and matching unit/period/scope, or the state is
  "unsupported". A bare number with no documented constraint behind
  it cannot produce a feasibility judgement."""

import math

def _check_number(name, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite number >= 0, got {value!r}")

def _check_yield(yield_rate):
    _check_number("yield_rate", yield_rate)
    if yield_rate > 1:
        raise ValueError(
            f"yield_rate must be a fraction in [0, 1], got {yield_rate!r}; "
            "a yield above 1 manufactures output from nothing")

def _finite(name, value):
    if not math.isfinite(value):
        raise ValueError(
            f"{name} overflowed finite arithmetic on the stated inputs; "
            "rescale units (e.g. thousands/millions) and retry")
    return value

# Work bounds: these functions may be called on analyst-supplied
# numbers, so loop/trajectory sizes are capped instead of trusting
# the caller not to pass periods=10**9.
MAX_PERIODS = 100_000
MAX_TASKS = 10_000
MAX_SEQUENCE = 100_000

def production_ceiling(capacities: dict, yield_rate=None, target=None):
    """Q_actual <= min(C_m,C_s,C_l,C_e) * Y. All same units.

    yield_rate is required for a judgement: omitting it is missing
    evidence, not an implicit perfect yield of 1.0."""
    if yield_rate is not None:
        _check_yield(yield_rate)
    if capacities is not None and not isinstance(capacities, dict):
        raise ValueError("capacities must be a dict of stage -> capacity")
    if target is not None:
        _check_number("target", target)
    for k, v in (capacities or {}).items():
        if v is not None:
            _check_number(f"capacity {k!r}", v)
    missing = []
    if not capacities:
        missing.append("capacities")
    else:
        missing += [f"capacity {k!r}" for k, v in capacities.items()
                    if v is None]
    if yield_rate is None:
        missing.append("yield_rate")
    if missing:
        return {"state":"unsupported","missing":missing,
                "reason":"missing documented inputs: "
                         + ", ".join(missing)
                         + " (missing inputs are never defaulted)",
                "capacities":capacities,"yield":yield_rate,
                "target":target}
    bottleneck=min(capacities, key=capacities.get)
    ceiling=_finite("ceiling", capacities[bottleneck]*yield_rate)
    out={"ceiling":ceiling,"bottleneck":bottleneck,"capacities":capacities,
         "yield":yield_rate,"target":target}
    if target is None: out["state"]="unsupported"; out["reason"]="no target given"
    elif target>ceiling:
        out["state"]="impossible"
        out["reason"]=f"target {target} > ceiling {ceiling} (bottleneck {bottleneck})"
        out["shortfall"]=target-ceiling
    elif target>0.9*ceiling:
        out["state"]="improbable"; out["reason"]="target within 10% of hard ceiling; any slippage fails"
    else:
        out["state"]="feasible_on_stated_inputs"; out["reason"]="target below ceiling"
    return out

def timeline_check(deadline_year, capability_year):
    if deadline_year is None or capability_year is None:
        return {"state":"unsupported"}
    for _n, _v in (("deadline_year", deadline_year),
                   ("capability_year", capability_year)):
        if isinstance(_v, bool) or not isinstance(_v, (int, float)) \
                or not math.isfinite(_v):
            raise ValueError(f"{_n} must be a finite number, got {_v!r}")
    if deadline_year<capability_year:
        return {"state":"impossible","reason":
                f"promised {deadline_year} before capability {capability_year}"}
    if deadline_year==capability_year:
        return {"state":"unsupported","missing":["within_year_ordering"],
                "reason":"deadline and capability fall in the same "
                         "year; year granularity alone cannot establish "
                         "which comes first"}
    return {"state":"feasible_on_stated_inputs"}

# --- Quantitative feasibility suite (real-doc eval piece B) -----------------
# Same state vocabulary throughout: impossible (arithmetic forbids it on
# stated inputs), improbable (within 10% of a hard bound / above the low
# end of a stated range), feasible_on_stated_inputs, unsupported (inputs
# missing -- never invent a default). Every result echoes its inputs and
# the formula used, so an analyst can re-derive it.

def _missing(*pairs):
    return [name for name, v in pairs if v is None]

def required_ramp(current=None, target=None, periods=None,
                  max_growth_rate=None):
    """Growth needed to go current -> target in `periods` periods.

    Reports the linear increment per period and the compound rate.
    Impossible only against a stated max_growth_rate; without one the
    required rate is reported, not judged.
    """
    miss = _missing(("current", current), ("target", target),
                    ("periods", periods))
    if miss:
        return {"state": "unsupported", "missing": miss,
                "formula": "cagr = (target/current)^(1/periods) - 1"}
    for n, v in (("current", current), ("target", target),
                 ("periods", periods)):
        _check_number(n, v)
    if periods == 0:
        raise ValueError("periods must be > 0")
    if periods > MAX_PERIODS:
        raise ValueError(f"periods must be <= {MAX_PERIODS}")
    if max_growth_rate is not None:
        _check_number("max_growth_rate", max_growth_rate)
    out = {"current": current, "target": target, "periods": periods,
           "linear_increment_per_period": _finite(
            "linear_increment_per_period", (target - current) / periods),
           "formula": "cagr = (target/current)^(1/periods) - 1"}
    if current == 0:
        out["cagr"] = None
        out["state"] = "unsupported"
        out["reason"] = "compound rate undefined from a zero base; " \
                        "use the linear increment"
        return out
    try:
        cagr = _finite("cagr", (target / current) ** (1 / periods) - 1)
    except OverflowError:
        raise ValueError(
            "cagr overflowed finite arithmetic on the stated inputs; "
            "rescale units and retry") from None
    out["cagr"] = cagr
    if max_growth_rate is None:
        out["state"] = "unsupported"
        out["reason"] = "no maximum achievable growth rate stated; " \
                        "required rate reported without a feasibility judgement"
    elif cagr > max_growth_rate:
        out["state"] = "impossible"
        out["reason"] = f"required compound growth {cagr:.1%} per period " \
                        f"> stated maximum {max_growth_rate:.1%}"
    elif cagr > 0.9 * max_growth_rate:
        out["state"] = "improbable"
        out["reason"] = "required growth within 10% of stated maximum"
    else:
        out["state"] = "feasible_on_stated_inputs"
        out["reason"] = "required growth below stated maximum"
    return out

def cumulative_shortfall(demand=None, supply=None):
    """Per-period demand vs supply sequences (same length/units)."""
    if demand is None or supply is None:
        return {"state": "unsupported",
                "missing": _missing(("demand", demand), ("supply", supply)),
                "formula": "shortfall_t = max(0, demand_t - supply_t)"}
    if not isinstance(demand, (list, tuple)) \
            or not isinstance(supply, (list, tuple)):
        raise ValueError("demand and supply must be lists of numbers")
    if len(demand) > MAX_SEQUENCE:
        raise ValueError(f"demand/supply length must be <= {MAX_SEQUENCE}")
    if len(demand) != len(supply) or not demand:
        raise ValueError("demand and supply must be non-empty, equal length")
    missing = [f"demand[{i}]" for i, d in enumerate(demand) if d is None] \
        + [f"supply[{i}]" for i, s in enumerate(supply) if s is None]
    if missing:
        return {"state": "unsupported", "missing": missing,
                "formula": "shortfall_t = max(0, demand_t - supply_t)"}
    for i, (d, s) in enumerate(zip(demand, supply)):
        _check_number(f"demand[{i}]", d); _check_number(f"supply[{i}]", s)
    gaps = [max(0.0, d - s) for d, s in zip(demand, supply)]
    out = {"demand": list(demand), "supply": list(supply),
           "shortfall_per_period": gaps,
           "total_shortfall": _finite("total_shortfall", sum(gaps)),
           "periods_short": sum(1 for g in gaps if g > 0),
           "formula": "shortfall_t = max(0, demand_t - supply_t)"}
    out["state"] = "impossible" if sum(gaps) > 0 else "feasible_on_stated_inputs"
    out["reason"] = ("stated supply does not meet stated demand in "
                     f"{out['periods_short']} period(s)") if sum(gaps) > 0 \
        else "stated supply meets stated demand in every period"
    return out

def stockpile_endurance(stock=None, consumption_per_period=None,
                        resupply_per_period=None, required_periods=None):
    """Periods a stock lasts at stated consumption net of resupply.

    Resupply is never defaulted to zero, and endurance alone is not a
    feasibility judgement: without a documented required_periods the
    periods are reported with state "unsupported"."""
    miss = _missing(("stock", stock),
                    ("consumption_per_period", consumption_per_period),
                    ("resupply_per_period", resupply_per_period))
    if miss:
        return {"state": "unsupported", "missing": miss,
                "formula": "periods = stock / (consumption - resupply)"}
    _check_number("stock", stock)
    _check_number("consumption_per_period", consumption_per_period)
    _check_number("resupply_per_period", resupply_per_period)
    if required_periods is not None:
        _check_number("required_periods", required_periods)
    net = consumption_per_period - resupply_per_period
    out = {"stock": stock, "consumption_per_period": consumption_per_period,
           "resupply_per_period": resupply_per_period, "net_draw": net,
           "required_periods": required_periods,
           "formula": "periods = stock / (consumption - resupply)"}
    if net <= 0:
        periods = None
        out["periods"] = None
        out["endurance_note"] = ("resupply meets or exceeds "
                                 "consumption; stock does not deplete "
                                 "on stated inputs")
    else:
        periods = _finite("periods", stock / net)
        out["periods"] = periods
        out["endurance_note"] = ("stock depletes after the stated "
                                 "number of periods at the stated net "
                                 "draw")
    if required_periods is None:
        out.update(state="unsupported", missing=["required_periods"],
                   reason="endurance reported without a feasibility "
                          "judgement: no documented required duration "
                          "was supplied")
    elif periods is None or periods >= required_periods:
        if periods is not None and periods < 1.1 * required_periods:
            out.update(state="improbable",
                       reason="endurance within 10% of the required "
                              "duration; any slippage fails")
        else:
            out.update(state="feasible_on_stated_inputs",
                       reason="endurance meets the documented "
                              "required duration")
    else:
        out.update(state="impossible",
                   shortfall_periods=required_periods - periods,
                   reason="stock depletes before the documented "
                          "required duration")
    return out

def workforce_pipeline(current=None, target=None, periods=None,
                       intake_per_period=None, attrition_rate=None,
                       training_lag_periods=None):
    """Deterministic headcount simulation with training lag + attrition.

    Intake in period t joins the trained workforce in period
    t + training_lag_periods. Attrition applies to the trained stock
    each period. No productivity/quality claim is made.
    """
    # Supplied inputs are validated even when others are missing: a
    # malformed stated constraint is an error, not "unsupported".
    for n, v in (("current", current), ("target", target),
                 ("intake_per_period", intake_per_period),
                 ("attrition_rate", attrition_rate)):
        if v is not None:
            _check_number(n, v)
    if attrition_rate is not None and attrition_rate > 1:
        raise ValueError("attrition_rate must be <= 1")
    if periods is not None:
        if not isinstance(periods, int) or isinstance(periods, bool) \
                or periods <= 0:
            raise ValueError("periods must be a positive integer")
        if periods > MAX_PERIODS:
            raise ValueError(f"periods must be <= {MAX_PERIODS}")
    if training_lag_periods is not None and (
            not isinstance(training_lag_periods, int)
            or isinstance(training_lag_periods, bool)
            or training_lag_periods < 0):
        raise ValueError("training_lag_periods must be an integer >= 0")
    miss = _missing(("current", current), ("target", target),
                    ("periods", periods),
                    ("intake_per_period", intake_per_period),
                    ("attrition_rate", attrition_rate),
                    ("training_lag_periods", training_lag_periods))
    if miss:
        return {"state": "unsupported", "missing": miss,
                "formula": "stock_t+1 = stock_t*(1-attrition) + intake_{t-lag}"}
    stock, trajectory = float(current), [float(current)]
    for t in range(periods):
        joined = intake_per_period if t >= training_lag_periods else 0.0
        stock = _finite("stock",
                        stock * (1 - attrition_rate) + joined)
        trajectory.append(stock)
    out = {"current": current, "target": target, "periods": periods,
           "intake_per_period": intake_per_period,
           "attrition_rate": attrition_rate,
           "training_lag_periods": training_lag_periods,
           "trajectory": trajectory, "final": stock,
           "formula": "stock_t+1 = stock_t*(1-attrition) + intake_{t-lag}"}
    if stock >= target:
        out["state"] = "feasible_on_stated_inputs"
        out["reason"] = "simulated trained stock reaches the target"
    else:
        out["state"] = "impossible"
        out["shortfall"] = target - stock
        out["reason"] = "simulated trained stock falls short of the " \
                        "target on stated intake/lag/attrition"
    return out

def budget_share(allocations=None, envelope=None):
    """Stated allocations (same currency/units) vs a stated envelope."""
    if not allocations or envelope is None:
        return {"state": "unsupported",
                "missing": _missing(("allocations", allocations or None),
                                    ("envelope", envelope)),
                "formula": "sum(allocations) <= envelope"}
    if not isinstance(allocations, dict):
        raise ValueError("allocations must be a dict of name -> amount")
    _check_number("envelope", envelope)
    missing = [f"allocation {k!r}" for k, v in allocations.items()
               if v is None]
    if missing:
        return {"state": "unsupported", "missing": missing,
                "formula": "sum(allocations) <= envelope"}
    for k, v in allocations.items():
        _check_number(f"allocation {k!r}", v)
    total = _finite("total_allocated", sum(allocations.values()))
    out = {"allocations": dict(allocations), "envelope": envelope,
           "total_allocated": total,
           "shares": {k: (v / envelope if envelope else None)
                      for k, v in allocations.items()},
           "formula": "sum(allocations) <= envelope"}
    if total > envelope:
        out.update(state="impossible", excess=total - envelope,
                   reason=f"allocations sum to {total} > envelope {envelope}")
    elif envelope and total > 0.9 * envelope:
        out.update(state="improbable",
                   reason="allocations consume >90% of the envelope; "
                          "no contingency on stated inputs")
    else:
        out.update(state="feasible_on_stated_inputs",
                   reason="allocations fit within the envelope")
    return out

def critical_path(tasks=None, deadline=None):
    """Longest dependency chain. tasks: {name: (duration, [deps])}.

    Durations and deadline in the same units. Cycles are an error, not
    a feasibility state. Iterative DFS with parent pointers: a deep
    chain neither hits the recursion limit nor copies O(n^2) path
    lists, and task count is capped (MAX_TASKS).
    """
    if not tasks:
        return {"state": "unsupported", "missing": ["tasks"],
                "formula": "critical path = longest dependency chain"}
    if not isinstance(tasks, dict):
        raise ValueError("tasks must be a dict of name -> (duration, [deps])")
    if len(tasks) > MAX_TASKS:
        raise ValueError(f"at most {MAX_TASKS} tasks")
    durations, deps_of = {}, {}
    for name, spec in tasks.items():
        if not isinstance(name, str) or not name:
            raise ValueError("task names must be non-empty strings")
        try:
            duration, deps = spec
        except (TypeError, ValueError):
            raise ValueError(
                f"task {name!r} must be (duration, [deps])") from None
        if duration is None:
            return {"state": "unsupported",
                    "missing": [f"duration {name!r}"],
                    "formula": "critical path = longest dependency chain"}
        _check_number(f"duration {name!r}", duration)
        if isinstance(deps, (str, bytes)) \
                or not isinstance(deps, (list, tuple)):
            raise ValueError(f"task {name!r} deps must be a list of names")
        for d in deps:
            if d not in tasks:
                raise ValueError(f"unknown dependency {d!r}")
        durations[name], deps_of[name] = duration, list(deps)
    finish, parent, state = {}, {}, {}  # state: 1=visiting, 2=done
    for root in tasks:
        if state.get(root) == 2:
            continue
        stack = [(root, iter(deps_of[root]))]
        state[root] = 1
        while stack:
            name, it = stack[-1]
            advanced = False
            for dep in it:
                if state.get(dep) == 1:
                    raise ValueError(
                        f"dependency cycle involving {dep!r}")
                if state.get(dep) != 2:
                    state[dep] = 1
                    stack.append((dep, iter(deps_of[dep])))
                    advanced = True
                    break
            if advanced:
                continue
            best_dep, best = None, 0.0
            for dep in deps_of[name]:
                if finish[dep] > best:
                    best, best_dep = finish[dep], dep
            finish[name] = _finite(f"finish {name!r}",
                                   best + durations[name])
            parent[name] = best_dep
            state[name] = 2
            stack.pop()
    end = max(finish, key=finish.get)
    path, node = [], end
    while node is not None:
        path.append(node)
        node = parent[node]
    path.reverse()
    out = {"tasks": {k: [durations[k], deps_of[k]] for k in tasks},
           "critical_path": path, "critical_path_length": finish[end],
           "deadline": deadline,
           "formula": "critical path = longest dependency chain"}
    if deadline is None:
        out.update(state="unsupported",
                   reason="no deadline stated; path length reported only")
    else:
        _check_number("deadline", deadline)
        out["slack"] = deadline - finish[end]
        if finish[end] > deadline:
            out.update(state="impossible",
                       reason=f"critical path {finish[end]} > deadline {deadline}")
        elif finish[end] > 0.9 * deadline:
            out.update(state="improbable",
                       reason="critical path within 10% of the deadline")
        else:
            out.update(state="feasible_on_stated_inputs",
                       reason="critical path fits before the deadline")
    return out

def sensitivity_ceiling(capacity_ranges=None, target=None, yield_rate=None):
    """Interval version of production_ceiling.

    capacity_ranges: {stage: (low, high)}. Impossible if target exceeds
    even the high-end ceiling; improbable if it exceeds the low-end
    ceiling (feasible only if every stage lands above its low end).
    """
    if not capacity_ranges or target is None or yield_rate is None:
        return {"state": "unsupported",
                "missing": _missing(("capacity_ranges", capacity_ranges or None),
                                    ("target", target),
                                    ("yield_rate", yield_rate)),
                "formula": "ceiling in [min(low), min(high)] * yield"}
    if not isinstance(capacity_ranges, dict):
        raise ValueError("capacity_ranges must be a dict of stage -> (low, high)")
    _check_number("target", target); _check_yield(yield_rate)
    lows, highs = {}, {}
    for k, spec in capacity_ranges.items():
        try:
            lo, hi = spec
        except (TypeError, ValueError):
            raise ValueError(
                f"capacity range {k!r} must be (low, high)") from None
        if lo is None or hi is None:
            return {"state": "unsupported",
                    "missing": [f"capacity range {k!r}"],
                    "formula": "ceiling in [min(low), min(high)] * yield"}
        _check_number(f"low {k!r}", lo); _check_number(f"high {k!r}", hi)
        if lo > hi:
            raise ValueError(f"capacity range {k!r}: low > high")
        lows[k], highs[k] = lo, hi
    low_ceiling = _finite("low_ceiling", min(lows.values()) * yield_rate)
    high_ceiling = _finite("high_ceiling",
                           min(highs.values()) * yield_rate)
    out = {"capacity_ranges": {k: list(v) for k, v in capacity_ranges.items()},
           "target": target, "yield": yield_rate,
           "ceiling_interval": [low_ceiling, high_ceiling],
           "low_bottleneck": min(lows, key=lows.get),
           "high_bottleneck": min(highs, key=highs.get),
           "formula": "ceiling in [min(low), min(high)] * yield"}
    if target > high_ceiling:
        out.update(state="impossible",
                   reason=f"target {target} exceeds even the high-end "
                          f"ceiling {high_ceiling}")
    elif target > low_ceiling:
        out.update(state="improbable",
                   reason=f"target {target} exceeds the low-end ceiling "
                          f"{low_ceiling}; feasible only above low-end "
                          "capacity at the bottleneck")
    else:
        out.update(state="feasible_on_stated_inputs",
                   reason="target at or below the low-end ceiling")
    return out

_RATE_UNITS = {"per_day": 1.0, "per_week": 7.0, "per_month": 365.25 / 12,
               "per_year": 365.25}

def convert_rate(value, from_unit, to_unit):
    """Convert a rate between per_day/per_week/per_month/per_year.

    Month = 365.25/12 days (stated convention, echoed in the result).
    Unknown units are an error, never a silent pass-through.
    """
    _check_number("value", value)
    for u in (from_unit, to_unit):
        if u not in _RATE_UNITS:
            raise ValueError(f"unknown rate unit {u!r}; "
                             f"known: {sorted(_RATE_UNITS)}")
    converted = _finite("converted",
                        value * _RATE_UNITS[to_unit] / _RATE_UNITS[from_unit])
    return {"value": value, "from_unit": from_unit, "to_unit": to_unit,
            "converted": converted,
            "convention": "month = 365.25/12 days, year = 365.25 days"}

# --- Documented numeric constraints ---------------------------------------
# The arithmetic above trusts its caller. Evidence does not get that
# trust: a feasibility judgement from documents requires every number
# to be documented -- value, unit, and provenance (doc_id, span,
# quote) -- with unit/period/scope matching across the comparison.
# Anything missing or mismatched is "unsupported", never defaulted,
# converted silently, or borrowed from another scope/period.

def _documentation_gaps(name, constraint):
    """Missing/invalid documentation fields for one constraint dict."""
    if not isinstance(constraint, dict):
        return [f"{name} (not a documented constraint)"]
    gaps = []
    value = constraint.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value) or value < 0:
        gaps.append(f"{name}.value")
    if not isinstance(constraint.get("unit"), str) \
            or not constraint["unit"].strip():
        gaps.append(f"{name}.unit")
    if not isinstance(constraint.get("doc_id"), str) \
            or not constraint["doc_id"].strip():
        gaps.append(f"{name}.doc_id")
    start, end = constraint.get("start"), constraint.get("end")
    if isinstance(start, bool) or not isinstance(start, int) \
            or isinstance(end, bool) or not isinstance(end, int) \
            or not 0 <= start < end:
        gaps.append(f"{name}.span")
    if not isinstance(constraint.get("quote"), str) \
            or not constraint["quote"].strip():
        gaps.append(f"{name}.quote")
    return gaps

def documented_production_ceiling(target=None, capacities=None,
                                  yield_rate=None):
    """production_ceiling over documented constraints only.

    target / each capacity / yield_rate: {"value", "unit", "doc_id",
    "start", "end", "quote", optional "period", optional "scope"}.
    Target and capacities must share unit, and period/scope wherever
    either side states one. Yield unit must be "fraction"/"ratio"
    (value in [0,1]) or "percent"/"%" (value in [0,100], converted
    explicitly and echoed). Missing documentation, a unit mismatch,
    or a period/scope mismatch returns "unsupported" naming the gap;
    no value is ever defaulted.
    """
    formula = "Q_actual <= min(capacities) * yield (documented inputs)"
    missing = []
    if target is None:
        missing.append("target")
    else:
        missing += _documentation_gaps("target", target)
    if not capacities or not isinstance(capacities, dict):
        missing.append("capacities")
        capacities = {}
    for name, constraint in capacities.items():
        if constraint is None:
            missing.append(f"capacity {name!r}")
        else:
            missing += _documentation_gaps(f"capacity {name!r}",
                                           constraint)
    if yield_rate is None:
        missing.append("yield_rate")
    else:
        missing += _documentation_gaps("yield_rate", yield_rate)
    if missing:
        return {"state": "unsupported", "missing": missing,
                "reason": "undocumented numeric constraint(s): "
                          + ", ".join(missing),
                "formula": formula}
    mismatches = []
    for name, constraint in capacities.items():
        if constraint["unit"].strip().lower() \
                != target["unit"].strip().lower():
            mismatches.append(
                f"capacity {name!r} unit {constraint['unit']!r} != "
                f"target unit {target['unit']!r}")
        for field in ("period", "scope"):
            a, b = target.get(field), constraint.get(field)
            if (a is None) != (b is None) or \
                    (a is not None and str(a).strip().lower()
                     != str(b).strip().lower()):
                mismatches.append(
                    f"capacity {name!r} {field} {b!r} does not match "
                    f"target {field} {a!r}")
    yield_unit = yield_rate["unit"].strip().lower()
    if yield_unit in ("fraction", "ratio"):
        yield_value = yield_rate["value"]
        if yield_value > 1:
            mismatches.append("yield_rate fraction above 1")
    elif yield_unit in ("percent", "%"):
        yield_value = yield_rate["value"] / 100.0
        if yield_rate["value"] > 100:
            mismatches.append("yield_rate percent above 100")
    else:
        mismatches.append(f"yield_rate unit {yield_rate['unit']!r} "
                          "is not fraction/ratio/percent")
        yield_value = None
    if mismatches:
        return {"state": "unsupported", "missing": [],
                "mismatches": mismatches,
                "reason": "documented constraints are not comparable: "
                          + "; ".join(mismatches),
                "formula": formula}
    out = production_ceiling(
        {name: c["value"] for name, c in capacities.items()},
        yield_rate=yield_value, target=target["value"])
    out["unit"] = target["unit"]
    out["period"] = target.get("period")
    out["scope"] = target.get("scope")
    out["documented_inputs"] = {
        "target": dict(target),
        "capacities": {name: dict(c) for name, c in capacities.items()},
        "yield_rate": dict(yield_rate)}
    out["formula"] = formula
    return out
