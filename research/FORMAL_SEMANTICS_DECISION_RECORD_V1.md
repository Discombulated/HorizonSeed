# HorizonSeed Formal Semantics Decision Record v1.0

**Status:** Proposed research decision; not implemented, not frozen, not independently reviewed.  
**Date:** 2026-12-19  
**Scope:** Formal semantics for evidence-grounded structural incompatibility analysis.  
**Compatibility:** Companion to `STRUCTURAL_INCOMPATIBILITY_SPEC_V1.md` and `ADVERSARIAL_BENCHMARK_PROTOCOL_V1.md`.  
**Baseline:** HorizonSeed v236 is a recovered development baseline, not a validated intelligence system or production-ready product.

## 1. Decision summary

HorizonSeed should not attempt to encode policy prose directly as an unrestricted logical theory. It should use a staged, typed translation:

1. **Source evidence:** immutable document version, exact span, page/locator, extraction method, quote, and source provenance.
2. **Interpreted assertion:** a typed proposition with explicit speaker/issuer, actor roles, speech act, modality, polarity, time, jurisdiction, scope, conditions, and epistemic status.
3. **Constraint model:** only the subset whose semantics are explicit enough to formalise becomes a solver constraint. Every translation has a rule identifier and an evidence link.
4. **Reasoning result:** SAT witness, UNSAT under a stated assumption set, or UNKNOWN/NOT ENCODED.
5. **Analyst-facing finding:** a relationship classification with its proof boundary, countermodel or unsatisfiable core, assumptions, and unresolved interpretation alternatives.

**Core decision:** use a deliberately restricted, auditable fragment of SMT—initially quantifier-free linear integer/real arithmetic plus finite typed enumerations and explicit time intervals—as a verification backend, not as a natural-language understanding engine.

A solver proves properties of the encoded model. It does not prove that the model faithfully represents the document. Semantic translation and source grounding remain separate proof obligations.

## 2. Why this architecture

SMT is suitable where a question can be reduced to satisfiability over a declared background theory. SMT-LIB defines the standard language and theory framework; its intended benefit includes comparable solver behaviour and reusable benchmarks. The arithmetic theories provide integer and real sorts, while the Z3 guide describes model production for satisfiable formulas. These are useful foundations for feasibility questions, but they do not solve the upstream problem of extracting correct policy semantics.

Temporal reasoning should not be reduced to comparing year strings. Allen-style interval relations distinguish before, meets, overlaps, during, starts, finishes, and equality; interval constraints can be combined with endpoint arithmetic when exact dates or bounds exist. Use qualitative interval relations where documents provide qualitative timing, and arithmetic endpoints only where dates or durations are explicit.

Provenance must be modelled independently of the proposition graph. W3C PROV-DM distinguishes entities, activities, agents, derivations, and responsibility/attribution. HorizonSeed should preserve document versions, extraction and interpretation activities, responsible agents/tools, and derivation links rather than treating a quote string as sufficient provenance.

References:
- SMT-LIB overview: https://smt-lib.org/about.shtml
- SMT-LIB 2.7 integer/real theories: https://smt-lib.org/theories-Reals_Ints.shtml
- Z3 models and satisfiability: https://microsoft.github.io/z3guide/docs/optimization/intro/
- W3C PROV-DM: https://www.w3.org/TR/prov-dm/
- W3C PROV Primer: https://www.w3.org/TR/prov-primer/
- Allen interval reasoning overview: https://arxiv.org/abs/1909.01128
- Van Beek, exact/approximate temporal reasoning: https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1467-8640.1990.tb00130.x

## 3. Typed assertion model

Do not use a single generic `actor` field. A statement may contain multiple distinct roles.

Minimum assertion record:

| Field | Type | Meaning |
|---|---|---|
| assertion_id | stable identifier | Identity of this interpretation, not of the source span |
| source_span_id | provenance reference | Exact source evidence |
| issuer | AgentRef or Unknown | Institution/person issuing the document or policy |
| speaker | AgentRef or Unknown | Entity to which the sentence is attributed |
| obligated_actor | AgentRef or Unknown | Entity required or committed to act |
| implementing_actor | AgentRef or Unknown | Entity expected to execute an instrument |
| beneficiary | AgentRef or Unknown | Entity or population intended to benefit |
| speech_act | enum | ASSERT, COMMIT, DIRECTIVE, PERMISSION, PROHIBITION, ASPIRATION, FORECAST, REPORT, QUESTION, HYPOTHETICAL |
| modality | enum | MUST, SHALL, REQUIRED, SHOULD, MAY, WILL_COMMIT, INTENDS, AIMS, EXPECTS, CAN, CANNOT, NONE, UNKNOWN |
| polarity | POSITIVE, NEGATIVE, UNKNOWN | Polarity of the proposition, not inferred from a bag of negation tokens |
| predicate | typed relation | E.g. allocate, build, reduce, maintain, prohibit, depend_on |
| arguments | typed terms | Actor, instrument, target, resource, capability, event, outcome, etc. |
| quantification | explicit scope | ALL, SOME, AT_LEAST, AT_MOST, EXACTLY, UNSPECIFIED |
| validity_interval | interval or unknown | When the statement applies |
| jurisdiction | typed scope or unknown | Geographic/legal/administrative domain |
| conditions | structured formula or unresolved text | Explicit if/unless/subject-to conditions |
| epistemic_status | enum | SOURCE_ASSERTED, ATTRIBUTED, QUOTED, HYPOTHETICAL, NEGATED, WITHDRAWN, DISPUTED, UNKNOWN |
| interpretation_confidence | calibrated estimate or null | Never used as a substitute for proof |
| translation_rule | identifier | Versioned extraction/interpretation rule |
| alternatives | list | Competing parses that must remain visible where material |

Unknown is a first-class value. Do not silently replace it with a default actor, universal scope, unconditional modality, or current validity.

### 3.1 Actor attribution is a role relation

The string “the Ministry” appearing in a sentence does not establish that the Ministry made a commitment. Distinguish:
- the document issuer;
- the sentence speaker or quoted source;
- the actor bearing an obligation;
- the actor implementing an instrument;
- the actor affected by an outcome.

If the source says “the report notes that the ministry may consider…”, the ministry is not thereby committed to act. Attribution and speech act must be resolved before creating a commitment object.

### 3.2 Commitments are not factual states

“Government will construct 10 facilities” is represented as a commitment by an actor, not as evidence that the facilities exist. “10 facilities are operational” is a reported state. “The government should construct 10 facilities” is a normative recommendation, not necessarily an adopted commitment. A commitment may be evaluated for consistency with other commitments without claiming that either has been fulfilled.

## 4. Semantic layers and allowed inferences

Use four separate layers:

**L0 — Evidence.** Exact text, document identity/version, page/offset, extraction fidelity, and provenance.

**L1 — Interpretation.** Typed assertion candidates and alternatives. This layer may be uncertain and must not create solver facts by itself.

**L2 — Formalisation.** A reviewed or rule-qualified translation from an L1 assertion into a formal constraint. The mapping must state which parts are explicit and which assumptions are introduced.

**L3 — Verification.** Solver result and proof artefact over the L2 model.

A claim may be surfaced as a candidate at L1 while remaining ineligible for L3. A finding must never upgrade its own evidence status because a solver returned SAT or UNSAT.

## 5. Initial formal fragment

### 5.1 Supported in v1 proposal

- Finite enumerated types for actors, instruments, jurisdictions, units, speech acts, and relation kinds.
- Integer and rational/real variables.
- Linear equalities and inequalities.
- Explicit Boolean guards for conditions, where their semantics are unambiguous.
- Finite sets and indexed resource buckets only where membership is explicit.
- Time intervals with explicit lower/upper endpoints and qualitative Allen relations.
- Uninterpreted identifiers for entities whose internal semantics are not yet modelled.

### 5.2 Excluded from PROVEN status in v1

- Non-linear products of decision variables.
- Probabilistic claims and confidence-weighted feasibility.
- Open-ended quantification over actors, programmes, or populations.
- Implicit causal inference from proximity or co-occurrence.
- Resource substitution without an explicit conversion or substitution rule.
- Aggregation across different fiscal years, jurisdictions, currencies, price bases, or accounting categories without a documented mapping.
- Table interpretation when row/column/header/unit association is unresolved.
- Inferences requiring unstated policy priorities or assumptions about implementation.
- Semantic equivalence inferred only from shared words or embedding similarity.

Unsupported constructs return UNKNOWN or remain candidates. They are not approximated into a proof-eligible form without an explicit conservative abstraction argument.

## 6. Relationship semantics

The system must distinguish at least these outcomes:

1. **DIRECT_LOGICAL_CONTRADICTION:** two source-grounded propositions cannot both be true under the same scope, time, and interpretation.
2. **JOINT_RESOURCE_INFEASIBILITY:** two or more commitments cannot jointly be satisfied under explicit resource bounds and compatible accounting bases.
3. **DEPENDENCY_INCOMPATIBILITY:** a required dependency is unavailable, prohibited, or temporally incompatible under explicit relations.
4. **TEMPORAL_INCOMPATIBILITY:** required intervals or deadlines cannot jointly hold.
5. **SCOPE_MISMATCH:** apparent conflict disappears when jurisdiction, population, programme, or validity interval is correctly distinguished.
6. **CONDITIONAL_TENSION:** incompatibility follows only under a stated condition or scenario.
7. **POLICY_TRADE_OFF:** competing objectives or instruments create a choice, but no logical or feasibility contradiction has been proven.
8. **COMPATIBLE:** a satisfying joint model exists within the encoded model.
9. **UNKNOWN / NOT_ENCODED:** evidence or semantics are insufficient for a sound decision.

Do not collapse policy trade-offs into contradictions. Do not label an unresolved relationship a contradiction merely because both statements discuss the same subject.

## 7. Formal decision rules

Let (A) be the set of accepted formalised assertions, (B) the declared background assumptions, and (C) the constraints encoded from those assertions.

### 7.1 Joint satisfiability

Check:

[
operatorname{SAT}(B land C)
]

- SAT with a model: return a **countermodel to incompatibility**. The model must be rendered in domain terms and show how all included constraints can coexist.
- UNSAT: the encoded set has no satisfying assignment under (B). This is a candidate formal incompatibility, not yet a source-level conclusion.
- UNKNOWN, timeout, unsupported theory, or incomplete encoding: return UNKNOWN.

### 7.2 When UNSAT may support a PROVEN finding

UNSAT is eligible to support a proof only if all of the following hold:

1. Every constraint in the proof set maps to a source span or an explicitly declared domain axiom.
2. Each source span has verified document identity/version, locator, quote containment, and extraction integrity.
3. Actor, speech act, polarity, modality, time, jurisdiction, and conditions are resolved sufficiently for the relation being claimed.
4. The constraints use compatible units, resource identities, accounting periods, and scope.
5. No unresolved alternative interpretation can restore satisfiability.
6. The proof does not depend on a hidden default, closed-world assumption, or unstated causal edge.
7. The solver's theory and result are supported by the selected solver configuration.
8. The unsatisfiable core is replayable against the exact formal model and solver input hash.
9. A separate semantic review confirms that the formalisation preserves the source's qualifications and does not overstate its modality.

If any condition fails, downgrade to CONDITIONAL, CANDIDATE, or UNKNOWN. A solver's UNSAT result alone is never sufficient.

### 7.3 Unsat core is not an explanation by itself

An unsatisfiable core identifies a subset of encoded assertions that is itself inconsistent. It does not establish that each assertion was interpreted correctly, that the core is unique, or that it describes the real-world causal mechanism. Preserve the core as a proof artefact; generate a separate human-readable explanation with source links and an explicit account of the contradiction.

### 7.4 SAT does not prove real-world feasibility

A SAT model establishes that the encoded constraints can coexist. It does not show that the policy is practical, politically acceptable, funded in reality, or likely to be implemented. Label it “compatible within the encoded assumptions,” not “feasible in the real world.”

## 8. Quantitative resource feasibility

Represent a resource bucket with a composite identity:

[
R=(resource, unit, jurisdiction, accounting_period, price_basis, source_basis)
]

A bucket may be aggregated only when these dimensions are compatible or an explicit conversion rule exists.

For a resource bucket (r), let (x_{i,r}) be the allocation to commitment (i), (d_{i,r}) its required amount, and (C_r) the available capacity. A simple feasibility model is:

[
sum_i x_{i,r} le C_r
]

[
x_{i,r} ge d_{i,r}quad	ext{for each mandatory commitment }i
]

If the model is UNSAT, the commitments cannot jointly fit the stated capacity under the stated allocation assumptions.

Important restrictions:
- Do not sum demand from alternative options, mutually exclusive scenarios, or nested programme totals.
- Do not add percentages with different denominators.
- Do not treat an announced budget ceiling as an appropriation or cash availability unless the source says so.
- Do not compare nominal currency values across years without a price-basis conversion.
- Do not combine central and subnational budgets unless the accounting relationship is explicit.
- Do not infer that all capacity is available to all programmes.
- If demand or capacity is an interval, preserve the interval. A robust violation requires the lower bound of demand to exceed the upper bound of capacity; otherwise classify the result according to the interval relation rather than choosing convenient point estimates.

### Worked synthetic example

Assume a fictional plan states:
- Programme A requires at least 60 units of the same explicitly defined resource during FY2030.
- Programme B requires at least 50 units of that resource during FY2030.
- The plan states that total available capacity for that resource and period is at most 100 units.
- Both programmes are mandatory, non-overlapping, and draw from the same pool.

Then:

[
x_A ge 60,quad x_B ge 50,quad x_A+x_Ble100
]

The model is UNSAT because (x_A+x_Bge110) and (x_A+x_Ble100).

This supports a joint-resource-infeasibility result only if the three quantities genuinely refer to the same resource, unit, jurisdiction, period, and pool, and both demands are mandatory and additive. If Programme A and B are alternatives, if one figure is a multi-year total, or if the capacity is a national ceiling that excludes a relevant fund, the proof fails or must be re-modelled.

## 9. Dependency semantics

A dependency is not merely a graph edge. It needs:
- dependent activity or outcome;
- required predecessor/capability/resource;
- relation type (REQUIRES, ENABLED_BY, PRODUCED_BY, BLOCKED_BY, etc.);
- polarity and modality;
- validity interval;
- scope;
- evidence for both endpoints and the relation;
- status (explicit, interpreted, assumed).

A dependency conflict may be proved only if the dependent commitment requires a condition that is explicitly unavailable or prohibited over the required interval and scope. “A depends on B” plus “B is delayed” is not enough if the required date, delay period, and dependency semantics are unknown.

## 10. Temporal semantics

Represent a temporal assertion as an interval with:
- earliest start;
- latest start;
- earliest end;
- latest end;
- precision/granularity;
- source wording;
- whether bounds are inclusive;
- whether dates are calendar, fiscal, relative, or event-based.

Do not coerce “by 2030,” “during 2030,” “from 2030,” “after 2030,” and “in the 2030s” into the same interval. Where only qualitative relations are known, retain qualitative relations. Where dates are explicit, encode endpoint constraints. A temporal contradiction requires incompatible intervals after accounting for granularity, uncertainty, and conditions.

## 11. Countermodel obligations

For every candidate incompatibility, attempt to construct at least one of:

- a satisfying assignment that makes both statements compatible;
- a scope separation (different jurisdiction, programme, population, or period);
- a modality separation (aspiration versus binding commitment);
- an actor separation (different obligated actors);
- a temporal separation;
- a resource separation;
- a conditional scenario in which the conflict appears or disappears.

A countermodel is a concrete witness that defeats the proposed incompatibility under the model. It is not enough to write “there may be exceptions.” If the search space is incomplete or the candidate has not been fully formalised, record COUNTERMODEL_SEARCH_INCOMPLETE, not “no countermodel exists.”

## 12. Proof object schema

Every proof-eligible result should carry:

- source document IDs, versions, hashes, and exact spans;
- extraction and interpretation provenance;
- assertion IDs and full typed interpretations;
- formalisation rule IDs and version;
- background assumptions, each with origin and status;
- exact SMT-LIB input and hash;
- solver name, version, options, theory, and result;
- SAT model or UNSAT core;
- replay command or reproducible verifier entrypoint;
- countermodel attempts and outcomes;
- unresolved alternative parses;
- proof eligibility gate results;
- analyst adjudication state and rationale.

A hash proves byte identity, not truth. A replayable solver result proves a property of the encoded formula, not the correctness of the source interpretation.

## 13. Abstention policy

Return UNKNOWN or NOT_ENCODED when:
- actor attribution is unresolved;
- the sentence is quoted, hypothetical, historical, conditional, withdrawn, or negated and the relevant speech act is not resolved;
- modality cannot be distinguished;
- scope or jurisdiction is missing;
- the relevant time interval is missing or ambiguous;
- quantities lack units or denominator;
- table structure is not reliably reconstructed;
- resource identity or accounting basis is uncertain;
- the relation depends on an unstated causal or dependency assumption;
- the solver returns UNKNOWN or times out;
- the encoding omits a plausible interpretation that could change the verdict.

Abstention is a correct result when the evidence is insufficient. It must not be counted as a negative finding or as evidence that the policies are compatible.

## 14. Failure modes this decision is designed to prevent

| Failure mode | Required control |
|---|---|
| Co-occurring actor names treated as attribution | Typed speaker/issuer/obligated actor roles |
| “Should” treated as adopted commitment | Separate speech-act and modality fields |
| Historical or hypothetical text treated as current policy | Epistemic status and validity interval |
| Shared topic treated as contradiction | Typed relation plus satisfiability check |
| Different fiscal periods added together | Resource bucket identity |
| Percentages with different denominators summed | Denominator identity |
| Solver UNSAT treated as source truth | Separate semantic proof obligations |
| SAT treated as practical feasibility | “Within encoded assumptions” label |
| Missing evidence silently treated as false | Three-valued result: SAT / UNSAT / UNKNOWN |
| Unsat core described as causal explanation | Separate proof artefact and analyst explanation |
| Unresolved alternatives hidden | Explicit alternative parses and downgrade gate |

## 15. Research and implementation gates

This record does not authorise implementation or evaluation execution. Before implementation:
1. Independent review the type system and formal semantics.
2. Select and pin the exact solver/theory fragment.
3. Define a canonical serialization and stable IDs.
4. Specify proof-object replay and source-span verification.
5. Demonstrate one end-to-end example with exact source evidence and a countermodel.
6. Demonstrate one false-positive control where apparent conflict disappears under scope, actor, or modality separation.
7. Demonstrate UNKNOWN for an unresolvable case.
8. Only then define a small implementation slice.

Before any benchmark:
- Freeze the protocol and source-family split.
- Separate development examples from unseen evaluation sources.
- Use blinded independent adjudication.
- Report precision, recall, FPR, false discovery proportion, coverage, abstention, and confidence intervals with explicit denominators.
- Do not call synthetic or in-sample results real-document validation.

## 16. Non-claims

This proposal does not establish:
- that v236 implements this architecture;
- that any existing HorizonSeed output is formally verified;
- that SMT solves natural-language interpretation;
- that the proposed ontology is complete;
- that the proposed fragment covers all strategic or policy reasoning;
- that the system has independent real-document precision or recall;
- that HorizonSeed is production-ready.

**Decision requested from future reviewers:** challenge the semantics, especially the boundary between commitment, aspiration, forecast, and factual state; resource additivity; interval uncertainty; and the conditions under which an UNSAT core can support a source-level finding.
