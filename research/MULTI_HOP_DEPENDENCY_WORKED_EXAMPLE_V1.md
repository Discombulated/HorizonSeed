# Multi-Hop Strategic Dependency — Worked Example v1

**Status:** Synthetic research demonstration; not a real-world finding, not implemented, not solver-executed.  
**Date:** 2026-12-19  
**Companion:** `FORMAL_SEMANTICS_DECISION_RECORD_V1.md`

## Executive result

This example demonstrates a multi-hop temporal dependency that can be composed from several individually plausible commitments. Under an explicitly stated import-only procurement assumption, the chain misses a downstream commissioning deadline by six months. A domestic-procurement countermodel makes the deadline feasible, so the unconditional failure claim is not justified unless the import-only assumption is itself supported by source evidence.

**Correct classification:** CONDITIONAL TEMPORAL INCOMPATIBILITY if import-only procurement is evidenced; otherwise UNKNOWN / DEPENDENCY RISK. It is not a direct logical contradiction.

All dates, durations, actors and project details below are fictional assumptions for demonstrating the method.

## 1. Dependency graph

```mermaid
flowchart LR
  P[Port upgrade\nready 31 Dec 2028]
  T[Transformer delivery\n18 months after port]
  S[Substation build\n12 months after transformers]
  H[Hydrogen plant\ncommission by 31 Dec 2030]
  P -->|REQUIRES / 18 mo lead| T
  T -->|PRECEDES / 12 mo build| S
  S -->|REQUIRED BY| H
  D[Domestic procurement\n9 months from 1 Jan 2028]
  D -. alternative path .-> S
```

## 2. Source-like assumptions (synthetic)

| ID | Assumption |
|---|---|
| P1 | The port upgrade is operational by 31 December 2028. |
| P2 | Required transformers arrive 18 months after port readiness. |
| P3 | Substation construction requires 12 months after all transformers arrive. |
| P4 | The hydrogen plant requires that substation and must commission by 31 December 2030. |
| P5 | All required transformers must use the port; no domestic, alternate-port, leased or substitute route is available. |

P5 is decisive. If P5 is not explicitly supported, the solver cannot treat the import route as exclusive.

## 3. Arithmetic

Use discrete monthly planning periods: month 0 is the programme start on 1 January 2028; month 9 is the end of September 2028; month 12 is the end of December 2028. Dates are represented at month-end for this simplified example.

- Port ready: 31 December 2028 = month 12.
- Imported transformers: month 12 + 18 = month 30 = 30 June 2030.
- Substation ready: month 30 + 12 = month 42 = 30 June 2031.
- Hydrogen deadline: 31 December 2030 = month 36.

Thus, under P1–P5:

```text
t_port <= 12
t_transformer >= t_port + 18
t_substation >= t_transformer + 12
t_hydrogen >= t_substation
t_hydrogen <= 36
```

The constraints imply `t_hydrogen >= 42` and `t_hydrogen <= 36`. No schedule satisfies both. The earliest completion is six months beyond the deadline.

## 4. Countermodel

Remove P5 and allow an equivalent domestic route:

- Programme begins 1 January 2028 (month 0).
- Domestic transformers are available after 9 months: 30 September 2028.
- Substation build takes 12 months: ready 30 September 2029 (month 21).
- Hydrogen commissioning can occur at month 21, before the month-36 deadline.

This is a satisfying schedule. It defeats the unconditional claim that the hydrogen programme cannot meet its deadline.

The countermodel is not evidence that domestic supply exists in a real country. It demonstrates which assumption must be verified before the incompatibility can be called unconditional.

## 5. What the engine must prove

1. Each edge has an evidence span and typed relation; no edge from co-occurrence alone.
2. The 18-month and 12-month durations use compatible time units and explicit start/end semantics.
3. The hydrogen deadline is a binding commitment, not an aspiration or forecast.
4. The port and transformer dependencies apply to the same project, location and validity period.
5. P5 excludes alternative procurement routes; otherwise preserve the countermodel.
6. The solver input, result, assumptions and replay data are retained.
7. If any decisive assumption is unknown, return CONDITIONAL or UNKNOWN—not PROVEN.

## 6. Failure cascade

If the hydrogen plant is an explicit required predecessor for another programme (for example, a downstream ammonia facility), the delay can propagate. That downstream edge must itself be evidenced, and the downstream commissioning window must be modelled. HorizonSeed must not infer a cascade merely because two programmes are described as related.

## 7. What this example does and does not establish

**Establishes:** the arithmetic of the fictional temporal chain; the importance of multi-hop composition; and how a countermodel can defeat an overbroad conclusion.

**Does not establish:** that the chain exists in a real policy corpus; that the v236 engine can extract these relations; that a solver was run; that HorizonSeed currently performs multi-hop reasoning; or any real-document precision/recall.

## 8. Research basis

This is a small instance of resource-constrained/precedence-constrained scheduling and temporal feasibility. Relevant literature includes:

- [SMT encodings for Resource-Constrained Project Scheduling Problems (2020)](https://www.sciencedirect.com/science/article/pii/S0360835220304873), which describes SMT formulations for precedence and resource constraints.
- [Kreter, Rieck & Zimmermann (2016)](https://www.sciencedirect.com/science/article/pii/S037722171501070X), which treats resource-constrained scheduling with general temporal constraints and calendars.
- [De Reyck & Herroelen (1999)](https://www.sciencedirect.com/science/article/abs/pii/S0377221799001514), which models multiple execution modes, generalized precedence and multiple resource types.

These works support the mathematical modelling family. They do not validate this synthetic example or HorizonSeed's implementation.
