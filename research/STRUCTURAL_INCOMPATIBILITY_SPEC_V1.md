# HorizonSeed Structural Incompatibility Specification v1.0

**Status:** Research specification — proposed, not implemented, not validated  
**Date:** 2026-12-19  
**Repository baseline inspected:** GitHub `main` at `6450d5205290950228a73b71d4fb31c7553daa8f`  
**Branch:** `research/structural-incompatibility-spec-v1`  
**Scope:** Formal semantics, evidence contracts, incompatibility classification and proof obligations. This document does not authorize engine changes, model calls, benchmark execution or claims of product capability.

---

## 1. Executive position

HorizonSeed's central research problem is not detecting that two passages discuss the same topic. It is determining whether source-grounded propositions, interpreted with their actors, modality, scope, time, conditions and dependencies, can jointly hold under explicitly stated assumptions.

Progress 284 is the immediate warning: the reported synthetic actor-attribution false-relationship rate was 16/18; all 9 tested dependency paraphrases were missed; and the review concluded that the current architecture did not support its claimed semantic capability. Those results are development evidence, not estimates of real-document accuracy. The recovery report also records no independent real-document precision/recall result. This specification therefore starts from a clean formal contract and does not inherit prior candidate labels as ground truth.

**Core rule:** lexical similarity may help retrieve candidate passages. It is never, by itself, evidence of a contradiction, dependency, shared actor, shared resource, causal relation or infeasibility.

The system must distinguish:

1. **Direct contradiction:** two supported propositions cannot both be true under a clearly stated interpretation and context.
2. **Joint infeasibility:** multiple commitments or requirements cannot all be fulfilled under stated resource, temporal or dependency constraints, even if no pair is a logical negation.
3. **Conditional structural tension:** incompatibility follows only if one or more explicit assumptions hold.
4. **Potential tension:** a plausible incompatibility is suggested, but required semantics or evidence are missing.
5. **Compatibility demonstrated:** a valid countermodel satisfies the represented propositions under the stated model.
6. **Unknown / abstain:** the representation, evidence, theory or solver coverage is insufficient to decide.

These are not interchangeable labels. In particular, a solver's inability to find a model is not proof of inconsistency unless the solver returns a sound UNSAT result for a complete and justified encoding.

## 2. Research boundary and non-goals

### In scope

- Source-grounded proposition representation.
- Actor, issuer, addressee, beneficiary and responsible-entity attribution.
- Speech act, deontic modality, epistemic status, polarity and qualification.
- Time intervals, jurisdiction, population and operational scope.
- Typed instruments, targets, constraints, resources, dependencies and outcomes.
- Constraint-based feasibility checks.
- Countermodel construction.
- Evidence provenance and proof-object requirements.
- Adversarial benchmark design and evaluation methodology.

### Out of scope for v1

- Automatic resolution of every pronoun, alias or institutional succession.
- Inferring unstated causal mechanisms from co-occurrence.
- Treating policy aspirations as binding commitments.
- General-purpose natural-language theorem proving.
- Treating all policy tensions as binary contradictions.
- Generating actor-named failure scenarios before a mechanism is verified.
- Automatic historical-analogue selection.
- Cryptographic track-mutation research.
- Production implementation or deployment.

The first implementation, if later approved, should be a small typed semantic kernel and verifier. It should not begin as a broad rewrite of ingestion, orchestration or user interface code.

## 3. Semantic object model

A source passage is not itself a proposition. Extraction creates an evidence-bearing record; interpretation proposes one or more typed propositions; verification operates only on a proposition whose required fields and evidence meet the relevant gate.

### 3.1 Evidence record

Each extracted assertion must retain:

| Field | Requirement |
|---|---|
| `evidence_id` | Stable unique identifier |
| `source_id` | Stable source identity, edition and publisher |
| `source_hash` | Hash of original source bytes |
| `extraction_hash` | Hash of extracted/normalized text |
| `quote` | Exact contiguous source text, or explicitly marked reconstructed text |
| `locator` | Page, paragraph, table/cell, section or other source locator |
| `offsets` | Start/end offsets with declared offset unit and normalization version |
| `extraction_method` | Tool, version, settings and reading-order method |
| `attribution` | Whether the statement is authored, quoted, reported, hypothetical or unattributed |
| `review_status` | Unreviewed, verified, disputed, rejected or not evaluable |

A quote that is reconstructed across columns, pages or table cells must be marked as reconstructed and is not eligible for a strict proof until its reconstruction is independently verified. A source hash establishes artifact identity, not semantic truth or redistribution permission.

### 3.2 Proposition

A proposition record must include:

| Field | Meaning |
|---|---|
| `proposition_id` | Stable identifier |
| `evidence_ids` | One or more supporting evidence records |
| `proposition_kind` | Factual assertion, commitment, target, constraint, dependency, condition, exception, forecast or evaluation |
| `subject` | Typed entity, or unresolved |
| `predicate` | Typed relation/action/property |
| `object` | Typed entity, value or proposition |
| `polarity` | Positive, negative or unresolved |
| `modality` | Must, shall, will, intends, aims, may, can, likely, reported, hypothetical, etc. |
| `speech_act` | Promise, requirement, prohibition, plan, aspiration, description, quotation, forecast, denial or other controlled type |
| `epistemic_status` | Asserted, attributed, alleged, uncertain, hypothetical, historical, withdrawn, superseded or unknown |
| `valid_time` | Interval during which the proposition applies |
| `scope` | Jurisdiction, population, sector, geography, operational domain and other qualifiers |
| `conditions` | Preconditions under which it applies |
| `exceptions` | Explicit exceptions and carve-outs |
| `quantification` | Amount, comparator, denominator, unit, bounds and aggregation basis |
| `interpretation_status` | Proposed, reviewed, disputed or accepted for a specific evaluation |

Unknown is a first-class value. It must not be silently converted to a default actor, global scope, current validity, universal quantifier or positive polarity.

### 3.3 Actor roles must remain distinct

Do not collapse these roles into a single `actor` field:

- **Author / speaker:** who produced the words.
- **Attributed source:** whose position is being reported.
- **Obligated actor:** who is bound by a commitment or requirement.
- **Implementing actor:** who performs the action.
- **Beneficiary / affected population:** who receives or experiences the outcome.
- **Approving authority:** who can authorize or prohibit the action.

A sentence in a report about a foreign government does not become a commitment by the report's authoring government. Pronouns, institutional aliases, quoted speech and hypothetical actors require explicit resolution evidence. If attribution is ambiguous, strict actor-dependent reasoning must abstain.

### 3.4 Commitment is not a factual state

A commitment such as “the ministry will deliver 500 units by 2030” is not equivalent to the factual assertion “500 units will exist in 2030.” Nor is “aims to deliver” equivalent to “must deliver.”

Represent commitments with a deontic form such as:

[
O_{a}^{m,s,t,c}(arphi)
]

where (a) is the obligated actor, (m) the modality/strength, (s) the scope, (t) the validity interval, (c) the conditions and (arphi) the required content.

The exact deontic logic is a research choice. v1 must preserve modality and must not flatten all modal language into an unqualified Boolean fact. Conflicting obligations, incompatible targets and contradictory factual assertions are different finding classes.

## 4. Typed relationship vocabulary

Relationships are directed and typed. Each edge must have its own evidence, attribution, polarity, modality, scope, time and derivation record.

| Relation | Intended semantics | Minimum proof requirement |
|---|---|---|
| `requires(A,B)` | A cannot be fulfilled unless B holds | Evidence of necessity, not mere association |
| `enables(A,B)` | A makes B possible under stated conditions | Direction and enabling mechanism |
| `blocks(A,B)` | A prevents B under stated conditions | Explicit blocking mechanism |
| `consumes(A,R,q)` | A uses quantity q of resource R | Resource identity, unit, time and scope |
| `constrains(A,B)` | A restricts the feasible choices for B | Constraint semantics and affected variable |
| `produces(A,O,q)` | A produces outcome O at quantity/rate q | Production relation and measurement basis |
| `depends_on(A,B)` | A's fulfilment depends on B | Necessary dependency evidence |
| `precedes(A,B)` | A occurs before B | Valid-time evidence |
| `exempts(A,B)` | B is excluded from A's rule | Explicit exception scope |
| `contradicts(A,B)` | A and B cannot jointly hold under context | Derived result only; never an extraction label |

“Related to,” “supports,” “addresses,” “mentions” and shared-topic links are retrieval relations, not proof-bearing structural relations.

Every edge must state whether it is:

- directly asserted in source text;
- attributed to another source;
- derived by a named deterministic rule;
- inferred under explicit assumptions; or
- unresolved.

A model-generated relation is a candidate interpretation, not verified evidence.

## 5. Formal semantics and classification

### 5.1 Context and models

Let:

- (E) be the verified evidence set;
- (P) be the set of interpreted propositions;
- (B) be the explicit background assumptions;
- (T) be the selected logical/arithmetic/temporal theory;
- (M) be a model (a possible interpretation of the relevant variables).

An encoding function (llbracket cdot rbracket) maps accepted propositions and assumptions into formulas in (T).

The verifier must preserve the distinction between source content and analyst-supplied assumptions:

[
Phi = B land igwedge_{p in P}llbracket prbracket
]

Every assumption in (B) must be named, sourced or marked as an analyst assumption, and removable for sensitivity analysis.

### 5.2 Direct contradiction

For two propositions (p_1,p_2), a strict direct contradiction requires:

1. Both have source-grounded, review-eligible interpretations.
2. Their actor, predicate, object, polarity, modality, scope and valid time are sufficiently aligned.
3. Each is individually satisfiable under the accepted context:
   [
   SAT(Blandllbracket p_1rbracket),quad
   SAT(Blandllbracket p_2rbracket)
   ]
4. Their conjunction is unsatisfiable:
   [
   UNSAT(Blandllbracket p_1rbracketlandllbracket p_2rbracket)
   ]
5. The result is not caused by inconsistent background assumptions, an encoding defect or an unsupported normalization.

If (B) alone is inconsistent, the result is **invalid context**, not a contradiction between the source propositions.

### 5.3 Joint infeasibility

Some structural conflicts are not pairwise logical negations. For example, two commitments may each be feasible alone but jointly exceed a shared, documented capacity.

For commitments (C_1,ldots,C_n), joint infeasibility requires:

[
SAT(Bland C_i)quad	ext{for each }i
]

and:

[
UNSAT(Bland C_1landcdotsland C_n)
]

The smallest conflicting subset should be reported where the solver and theory support a sound minimal or deletion-minimal core. A pairwise contradiction must not be fabricated when the true conflict requires three or more commitments.

### 5.4 Conditional tension

If incompatibility follows only after adding assumption (a), report:

[
UNSAT(Bland aland p_1land p_2)
]

as **conditional tension under assumption a**, not as unconditional contradiction.

The output must show the assumption, its provenance, whether it is source-stated or analyst-supplied, and whether removing it restores satisfiability.

### 5.5 Compatibility and countermodels

A model (M) satisfying:

[
Mmodels Bland p_1land p_2
]

is a countermodel to the claim that the represented propositions are necessarily incompatible under (B).

A valid countermodel supports **compatibility under the represented assumptions**. It does not prove that the policy will succeed in reality or that no other unmodelled constraint exists.

If no model is found because of timeout, unsupported theory, incomplete search or solver `unknown`, the correct result is **unknown**, not contradiction.

### 5.6 Solver result vocabulary

Keep solver status separate from analytical classification:

- `SAT`: a model was found for the encoded formula.
- `UNSAT`: the encoded formula is unsatisfiable under the selected solver/theory.
- `UNKNOWN`: solver cannot decide.
- `TIMEOUT`: resource/time limit reached.
- `ENCODING_ERROR`: malformed or unsupported translation.
- `NOT_RUN`: no solver execution occurred.

A sound UNSAT result establishes inconsistency of the encoding, not truth of the extracted propositions. Semantic and evidence gates remain mandatory.

## 6. Quantitative feasibility

Resource reasoning must be dimensionally and contextually valid.

A resource key is not merely a label. It must include as applicable:

[
R=(	ext{resource type},	ext{quality/grade},	ext{unit},	ext{jurisdiction},
	ext{owner/control},	ext{time interval},	ext{availability basis})
]

A demand record must include quantity, unit, time interval, scope, source, whether it is a stock or flow, and whether it is gross or net of reuse/recycling.

### 6.1 Basic capacity constraint

For resource (r), period (t), and compatible demands (d_i):

[
sum_i x_{i,r,t}leq C_{r,t}
]

This inequality is usable only if all terms share a defensible resource identity, unit, time basis, jurisdiction and accounting basis.

For interval-valued evidence, use bounds. A strong violation is supported only if the minimum required demand exceeds the maximum supported capacity:

[
inf(D_{r,t})>sup(C_{r,t})
]

If intervals overlap, the result is not a proven violation. It may be potential or unknown depending on evidence quality.

### 6.2 No implicit aggregation

Do not sum two demands merely because they mention “energy,” “workers,” “funding,” “land,” “water,” “capacity” or another broad category.

Aggregation requires evidence that:
- the resource is substitutable across the relevant uses;
- units and quality grades are compatible;
- periods overlap;
- jurisdiction and control are shared;
- the same capacity is not double-counted;
- demand is additive rather than alternative, conditional or already included in another figure.

If any condition is unknown, do not issue a proven aggregate conflict.

### 6.3 Stock, flow and timing

Do not compare a stock with an annual flow without an explicit conversion model. Do not compare annual budget authorization with actual expenditure as if they were identical. Do not assume that capacity is continuously available across an interval because a source gives a single endpoint value.

For time-indexed resources:

[
orall tin T:quad D_{r,t}leq C_{r,t}
]

A cumulative balance model may be used only where inflows, outflows, storage, losses and carry-over are supported.

### 6.4 Arithmetic exactness and units

Use exact rational arithmetic where possible for decimal quantities and percentages. Preserve the original lexical value and parsed normalized value. Record unit conversions and conversion source. Never silently round a value across a decision boundary.

A percentage, percentage-point change, growth rate, share of a denominator and absolute quantity are different semantic types.

## 7. Dependency and causal reasoning

A dependency graph is not a causal graph merely because it has directed edges.

Distinguish:

- necessary prerequisite;
- sufficient enabling condition;
- contributory cause;
- administrative responsibility;
- temporal predecessor;
- resource input;
- asserted policy rationale;
- analyst hypothesis.

For every dependency, record whether the source states necessity (“only if,” “requires,” “cannot without”), possibility (“may depend”), or mere association.

Do not infer (Aightarrow B) from co-occurrence or from a shared actor/topic. Do not reverse direction. Do not treat a stated objective as proof that an instrument causes it. Causal claims require a mechanism and evidence appropriate to the causal claim; otherwise report a dependency hypothesis or abstain.

A multihop path is proof-bearing only if every edge is independently typed, sourced and temporally/scope compatible. Path length does not increase evidential strength. A chain with one unsupported edge is not a verified mechanism.

## 8. Temporal and scope semantics

### 8.1 Intervals

Represent validity as intervals with explicit endpoint conventions and uncertainty:

[
I=[t_{start},t_{end}),quad
I=[t_{start},t_{end}],quad
I=(t_{start},t_{end})
]

Do not infer that two statements overlap merely because they mention the same year. “By 2030,” “during 2030,” “after 2030,” “from 2030 onward” and “through 2030” require distinct interpretations.

Allen interval relations may provide a vocabulary for before, meets, overlaps, during, starts, finishes and equals; they do not by themselves interpret natural-language dates. The interpretation must remain evidence-linked.

### 8.2 Scope compatibility

A scope signature should include relevant dimensions:

- jurisdiction and level of government;
- geography;
- population or beneficiary class;
- sector and sub-sector;
- technology/quality class;
- operational context;
- legal or institutional authority;
- time interval;
- exceptions.

A national target and a regional restriction may be compatible. A civilian programme and a military programme may be distinct. Scope containment and overlap must be computed only from explicit or independently established hierarchy records.

Unknown scope is not universal scope.

### 8.3 Conditions and exceptions

Conditions and exceptions are part of proposition meaning, not metadata to be dropped.

A conditional commitment (cightarrow p) does not assert (p) unconditionally. An exception (e) narrows the rule to which it applies. A withdrawn or superseded statement must not be treated as current without a version/time rule.

## 9. Evidence, provenance and proof objects

Every finding must carry a replayable proof object with:

1. Finding ID and classification.
2. Exact source identities and hashes.
3. Exact quote spans and locators.
4. Extraction and normalization versions.
5. Proposition records and field-level evidence mapping.
6. Actor/attribution resolution evidence.
7. Scope and temporal alignment evidence.
8. Typed relation derivations and rule versions.
9. All background assumptions, each labelled source-derived or analyst-supplied.
10. Constraint/formula encoding and theory.
11. Solver name/version/options and result.
12. Model witness for SAT, or UNSAT core/certificate where supported.
13. Sensitivity results after removing non-source assumptions.
14. Known unmodelled factors and coverage limitations.
15. Reviewer/adjudication status.

A solver's UNSAT core is a certificate about the encoded formula. It is not a certificate that the source was extracted or interpreted correctly.

Provenance should distinguish entities (documents, extracted passages, propositions, formulas, outputs), activities (extraction, normalization, interpretation, verification, adjudication) and agents (publisher, analyst, tool/model). W3C PROV-DM is a suitable interoperability reference, not a claim that HorizonSeed already conforms to it.

## 10. Verification pipeline and fail-closed gates

The proposed conceptual pipeline is:

1. **Source integrity:** original artifact and source identity verified.
2. **Extraction fidelity:** exact spans, layout and locators adequate for the intended inference.
3. **Interpretation:** typed propositions with modality, scope, time and attribution preserved.
4. **Candidate retrieval:** high-recall retrieval; lexical similarity permitted only here.
5. **Semantic alignment:** establish whether actors, resources, targets, periods and scopes actually match.
6. **Relation verification:** validate each required dependency, block, consume or constrain edge.
7. **Formal encoding:** translate accepted propositions into an explicit supported theory.
8. **Countermodel search:** attempt to satisfy all propositions.
9. **Proof/abstention:** classify only if evidence and solver obligations are met.
10. **Adversarial review:** search for alternative readings, missing qualifications and defeaters.
11. **Human adjudication:** required for benchmark labels and any high-impact finding.

A failure at a gate must not be silently bypassed by a later stage. Incomplete extraction, unresolved actor attribution, missing units, unknown scope, unverified relation semantics or solver `unknown` block a strict PROVEN label.

## 11. Output classes and permitted language

| Class | Minimum meaning | Permitted wording |
|---|---|---|
| `PROVEN_DIRECT_CONTRADICTION` | Supported propositions jointly UNSAT under justified context; each individually SAT | “These two source-grounded propositions cannot both hold under the stated context.” |
| `PROVEN_JOINT_INFEASIBILITY` | A set of commitments jointly UNSAT under justified constraints | “The commitments are jointly infeasible under the documented capacity/temporal constraints.” |
| `CONDITIONAL_TENSION` | UNSAT only with named nontrivial assumptions | “This tension follows if assumption A holds.” |
| `POTENTIAL_TENSION` | Plausible relation, proof obligations incomplete | “Potential tension; not established.” |
| `COMPATIBLE_WITNESS_FOUND` | Valid model satisfies the represented propositions | “A compatible interpretation exists under the stated assumptions.” |
| `UNKNOWN` | Evidence, semantics, theory or solver coverage insufficient | “Unable to determine from the available evidence.” |
| `REJECTED` | Candidate refuted by evidence or invalid construction | Do not surface as a finding; retain audit trace. |

Do not report a strict contradiction when the evidence supports only a trade-off, competition, policy tension or implementation risk. These may be analytically useful, but they are different claims.

## 12. Worked examples

### 12.1 Similar language, compatible policies

A policy says domestic production should supply 50% of national demand by 2035. Another says advanced fabrication equipment will continue to be imported through 2035.

The statements share a semiconductor topic. They do not establish a contradiction. Domestic production can use imported equipment. A countermodel exists unless a source-grounded constraint forbids that arrangement.

**Correct result:** compatible witness or unknown, depending on the represented details. Never PROVEN contradiction from shared terms.

### 12.2 Resource conflict with aligned evidence

Assume two independently supported commitments require the same grade of a resource, in the same jurisdiction and period. Commitment A requires at least 70 units; commitment B requires at least 50 units; a source-supported hard capacity is at most 100 units. If no substitution, carry-over, imports or capacity expansion is permitted within the model, then:

[
70+50=120>100
]

The commitments are jointly infeasible under those explicit assumptions. Each commitment may be individually feasible.

**Correct result:** proven joint infeasibility only if resource identity, unit, period, scope, bounds and exclusions are all evidenced. Otherwise conditional/potential/unknown.

### 12.3 Apparent actor conflict caused by quotation

A government white paper quotes an opposition party saying “we will cancel the programme,” then states the government will continue it.

The speaker and obligated actor differ. The quoted opposition statement must not be attributed to the government.

**Correct result:** no same-actor contradiction. If attribution cannot be resolved, abstain.

### 12.4 Different time intervals

A policy requires temporary capacity during 2027–2029. Another says the same facility will be unavailable during 2030–2032.

The intervals do not overlap.

**Correct result:** no temporal contradiction on this evidence.

## 13. Research decisions still open

The following must be resolved by research and documented evidence, not silently fixed in code:

1. Which deontic logic is sufficient for commitments, prohibitions, permissions and conflicting obligations?
2. Which proposition fragment should be compiled first: typed first-order logic, SMT with algebraic datatypes, or a restricted relational logic?
3. How should institutional identity and delegated authority be represented across agencies and time?
4. What evidence is sufficient to establish resource fungibility and additive demand?
5. How should uncertain quantities and uncertain temporal boundaries be represented without converting uncertainty into arbitrary point estimates?
6. Which dependency relations are safe to encode from explicit linguistic constructions, and which require adjudication?
7. How should incomplete source coverage affect claims about compatibility?
8. Which solver theories and proof artifacts can be independently replayed?
9. How should the system distinguish a policy trade-off from a hard infeasibility result?
10. What is the smallest useful finding that can survive independent adversarial review?

## 14. Implementation acceptance contract

No implementation should be accepted because it passes a large collection of easy fixtures.

A future implementation must demonstrate, at minimum:

- Actor attribution is not inferred from mere document presence or shared topic.
- Speech act, quotation, negation, modality, withdrawal and hypothetical status are preserved.
- Different scopes and non-overlapping intervals do not become false conflicts.
- Units, resource identity and aggregation bases are checked before arithmetic.
- Necessary and sufficient dependencies are not conflated.
- A SAT witness blocks an unconditional incompatibility claim for the represented formula.
- An UNSAT result is traceable to the exact encoding and assumptions.
- Incomplete extraction or solver `unknown` causes abstention.
- Every surfaced finding has a complete proof object.
- All suppressed and rejected candidates remain auditable.
- Held-out evaluation data are not used for rule tuning or threshold selection.

Acceptance thresholds must be preregistered by the owner and independent evaluators before held-out evaluation. This specification intentionally does not invent target percentages.

## 15. Research references

1. **SMT-LIB Standard 2.7** — formalizes satisfiability modulo a background theory and provides common benchmark/input conventions. HorizonSeed should use a restricted, explicit theory and preserve solver status. [SMT-LIB language and standard](https://smt-lib.org/language.shtml).
2. **SMT-LIB initiative** — highlights the role of standardized benchmarks in comparing solver systems. This supports a versioned, machine-readable benchmark rather than ad hoc examples. [SMT-LIB overview](https://smt-lib.org/about.shtml).
3. **W3C PROV-DM** — models entities, activities, agents, usage, generation and derivation for provenance. It is a useful reference for linking source documents, extraction activities, propositions and findings. [PROV-DM Recommendation](https://www.w3.org/TR/prov-dm/).
4. **W3C PROV Overview** — explicitly identifies reproducibility, versioning, procedures and derivation as provenance requirements. [PROV Overview](https://www.w3.org/TR/prov-overview/).
5. **Dung (1995), “On the acceptability of arguments…”** — foundational abstract argumentation framework for reasoning about attacks and acceptability. This may help represent competing interpretations and defeaters, but it does not replace source-grounded proposition semantics or constraint solving. [DOI / article](https://doi.org/10.1016/0004-3702(94)00041-X).
6. **Allen interval algebra** — a qualitative vocabulary for temporal relations between intervals. It is a representation aid, not a natural-language date parser. [Overview of the 13 interval relations](https://www.icesi.edu.co/CRAN/web/packages/ArchaeoPhases/vignettes/allen.html).

## 16. Current conclusion

This specification defines a research direction and a set of proof obligations. It does not show that HorizonSeed currently satisfies them.

The immediate technical priority is not more candidate generation. It is a minimal, auditable semantic core that can represent a small number of propositions correctly, preserve their source meaning, and distinguish:

- a contradiction;
- a joint resource or dependency infeasibility;
- a conditional tension;
- a compatible interpretation; and
- an unknown result.

The first successful demonstration should be deliberately small: two or three source-grounded propositions, exact evidence, explicit actors/scope/time/modality, a typed relation, a countermodel or UNSAT result, and an independently replayable proof object.

Until that exists and survives adversarial evaluation, HorizonSeed's structural-intelligence capability remains **NOT ESTABLISHED**.
