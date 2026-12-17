"""Quantitative feasibility. Three states, never confused:
impossible (target > hard ceiling), improbable (within ceiling but above
a stated percentile/expected yield), unsupported (missing inputs)."""

import math

def _check_number(name, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite number >= 0, got {value!r}")

def production_ceiling(capacities: dict, yield_rate=1.0, target=None):
    """Q_actual <= min(C_m,C_s,C_l,C_e) * Y. All same units."""
    _check_number("yield_rate", yield_rate)
    if target is not None:
        _check_number("target", target)
    for k, v in (capacities or {}).items():
        if v is not None:
            _check_number(f"capacity {k!r}", v)
    if not capacities or any(v is None for v in capacities.values()):
        return {"state":"unsupported","reason":"missing capacity inputs",
                "capacities":capacities}
    bottleneck=min(capacities, key=capacities.get)
    ceiling=capacities[bottleneck]*yield_rate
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
    if deadline_year<capability_year:
        return {"state":"impossible","reason":
                f"promised {deadline_year} before capability {capability_year}"}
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
    if max_growth_rate is not None:
        _check_number("max_growth_rate", max_growth_rate)
    out = {"current": current, "target": target, "periods": periods,
           "linear_increment_per_period": (target - current) / periods,
           "formula": "cagr = (target/current)^(1/periods) - 1"}
    if current == 0:
        out["cagr"] = None
        out["state"] = "unsupported"
        out["reason"] = "compound rate undefined from a zero base; " \
                        "use the linear increment"
        return out
    cagr = (target / current) ** (1 / periods) - 1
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
    if len(demand) != len(supply) or not demand:
        raise ValueError("demand and supply must be non-empty, equal length")
    for i, (d, s) in enumerate(zip(demand, supply)):
        _check_number(f"demand[{i}]", d); _check_number(f"supply[{i}]", s)
    gaps = [max(0.0, d - s) for d, s in zip(demand, supply)]
    out = {"demand": list(demand), "supply": list(supply),
           "shortfall_per_period": gaps, "total_shortfall": sum(gaps),
           "periods_short": sum(1 for g in gaps if g > 0),
           "formula": "shortfall_t = max(0, demand_t - supply_t)"}
    out["state"] = "impossible" if sum(gaps) > 0 else "feasible_on_stated_inputs"
    out["reason"] = ("stated supply does not meet stated demand in "
                     f"{out['periods_short']} period(s)") if sum(gaps) > 0 \
        else "stated supply meets stated demand in every period"
    return out

def stockpile_endurance(stock=None, consumption_per_period=None,
                        resupply_per_period=0.0):
    """Periods a stock lasts at stated consumption net of resupply."""
    miss = _missing(("stock", stock),
                    ("consumption_per_period", consumption_per_period))
    if miss:
        return {"state": "unsupported", "missing": miss,
                "formula": "periods = stock / (consumption - resupply)"}
    _check_number("stock", stock)
    _check_number("consumption_per_period", consumption_per_period)
    _check_number("resupply_per_period", resupply_per_period)
    net = consumption_per_period - resupply_per_period
    out = {"stock": stock, "consumption_per_period": consumption_per_period,
           "resupply_per_period": resupply_per_period, "net_draw": net,
           "formula": "periods = stock / (consumption - resupply)"}
    if net <= 0:
        out.update(state="feasible_on_stated_inputs", periods=None,
                   reason="resupply meets or exceeds consumption; stock "
                          "does not deplete on stated inputs")
    else:
        out.update(state="feasible_on_stated_inputs",
                   periods=stock / net,
                   reason="stock depletes after the stated number of "
                          "periods at the stated net draw; compare with "
                          "the required duration (not supplied here)")
    return out

def workforce_pipeline(current=None, target=None, periods=None,
                       intake_per_period=None, attrition_rate=0.0,
                       training_lag_periods=0):
    """Deterministic headcount simulation with training lag + attrition.

    Intake in period t joins the trained workforce in period
    t + training_lag_periods. Attrition applies to the trained stock
    each period. No productivity/quality claim is made.
    """
    miss = _missing(("current", current), ("target", target),
                    ("periods", periods),
                    ("intake_per_period", intake_per_period))
    if miss:
        return {"state": "unsupported", "missing": miss,
                "formula": "stock_t+1 = stock_t*(1-attrition) + intake_{t-lag}"}
    for n, v in (("current", current), ("target", target),
                 ("intake_per_period", intake_per_period),
                 ("attrition_rate", attrition_rate)):
        _check_number(n, v)
    if not isinstance(periods, int) or isinstance(periods, bool) or periods <= 0:
        raise ValueError("periods must be a positive integer")
    if not isinstance(training_lag_periods, int) \
            or isinstance(training_lag_periods, bool) \
            or training_lag_periods < 0:
        raise ValueError("training_lag_periods must be an integer >= 0")
    if attrition_rate > 1:
        raise ValueError("attrition_rate must be <= 1")
    stock, trajectory = float(current), [float(current)]
    for t in range(periods):
        joined = intake_per_period if t >= training_lag_periods else 0.0
        stock = stock * (1 - attrition_rate) + joined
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
    _check_number("envelope", envelope)
    for k, v in allocations.items():
        _check_number(f"allocation {k!r}", v)
    total = sum(allocations.values())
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
    a feasibility state.
    """
    if not tasks:
        return {"state": "unsupported", "missing": ["tasks"],
                "formula": "critical path = longest dependency chain"}
    finish, path, visiting = {}, {}, set()
    def visit(name):
        if name in finish:
            return finish[name]
        if name in visiting:
            raise ValueError(f"dependency cycle involving {name!r}")
        if name not in tasks:
            raise ValueError(f"unknown dependency {name!r}")
        visiting.add(name)
        duration, deps = tasks[name]
        _check_number(f"duration {name!r}", duration)
        best_dep, best = None, 0.0
        for d in deps:
            if visit(d) > best:
                best, best_dep = finish[d], d
        visiting.discard(name)
        finish[name] = best + duration
        path[name] = (path[best_dep] if best_dep else []) + [name]
        return finish[name]
    for name in tasks:
        visit(name)
    end = max(finish, key=finish.get)
    out = {"tasks": {k: [v[0], list(v[1])] for k, v in tasks.items()},
           "critical_path": path[end], "critical_path_length": finish[end],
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

def sensitivity_ceiling(capacity_ranges=None, target=None, yield_rate=1.0):
    """Interval version of production_ceiling.

    capacity_ranges: {stage: (low, high)}. Impossible if target exceeds
    even the high-end ceiling; improbable if it exceeds the low-end
    ceiling (feasible only if every stage lands above its low end).
    """
    if not capacity_ranges or target is None:
        return {"state": "unsupported",
                "missing": _missing(("capacity_ranges", capacity_ranges or None),
                                    ("target", target)),
                "formula": "ceiling in [min(low), min(high)] * yield"}
    _check_number("target", target); _check_number("yield_rate", yield_rate)
    lows, highs = {}, {}
    for k, (lo, hi) in capacity_ranges.items():
        _check_number(f"low {k!r}", lo); _check_number(f"high {k!r}", hi)
        if lo > hi:
            raise ValueError(f"capacity range {k!r}: low > high")
        lows[k], highs[k] = lo, hi
    low_ceiling = min(lows.values()) * yield_rate
    high_ceiling = min(highs.values()) * yield_rate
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
    converted = value * _RATE_UNITS[to_unit] / _RATE_UNITS[from_unit]
    return {"value": value, "from_unit": from_unit, "to_unit": to_unit,
            "converted": converted,
            "convention": "month = 365.25/12 days, year = 365.25 days"}
