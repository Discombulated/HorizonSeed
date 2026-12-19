# HorizonSeed Adversarial Benchmark Protocol v1.0

**Status:** Proposed protocol — not preregistered, not executed, no results  
**Date:** 2026-12-19  
**Companion:** [Structural Incompatibility Specification v1.0](STRUCTURAL_INCOMPATIBILITY_SPEC_V1.md)

## 1. Purpose

Measure whether HorizonSeed can identify source-grounded structural incompatibilities without confusing lexical overlap, actor attribution, scope, modality, time, resource identity or unsupported assumptions.

This protocol is a design proposal. It is not an evaluation result, and no threshold in this document is authorized for a held-out run until the owner and independent evaluators preregister it.

## 2. Evaluation units

Report separate results for each layer:

1. **Evidence extraction unit:** a source span with locator and exactness label.
2. **Proposition unit:** one interpreted assertion/commitment with typed fields.
3. **Relation unit:** one typed directed relation between propositions/entities.
4. **Candidate unit:** one proposed structural relationship with a stated mechanism.
5. **Finding unit:** one final classified incompatibility, with a proof object.
6. **Document unit:** one complete document or declared document collection.

Never pool these units into one accuracy score.

## 3. Corpus design and split discipline

### 3.1 Natural documents

Sample real policy documents across distinct:
- jurisdictions and levels of government;
- sectors;
- document genres (strategy, budget, doctrine, law, implementation plan, audit);
- publication periods;
- source publishers;
- document lengths and layouts.

Record the sampling frame and exclusions. Do not select documents only because they contain known contradictions.

### 3.2 Split by source, not by sentence

Development, calibration and held-out evaluation splits must be separated at document/source-family level. Where documents share a policy, authoring body, copied passages or a common source, keep the related material in one split unless the protocol explicitly tests cross-document generalization.

No held-out source may be used to:
- write rules;
- tune prompts;
- select thresholds;
- alter ontology definitions;
- choose model versions;
- debug extraction;
- manually inspect outputs before protocol lock.

If exposure occurs, mark the affected material exposed and remove it from the independent held-out set.

### 3.3 Synthetic adversarial controls

Synthetic cases are useful for testing exact logical boundaries and software behavior. They must be reported separately from natural-document performance. Synthetic pass rates must never be described as real-world accuracy.

## 4. Required strata

Every benchmark release should include counts and results for the following strata. A case may belong to more than one stratum.

### Actor and attribution
- same obligated actor;
- different actors;
- quoted third party;
- reported speech;
- unnamed collective pronoun;
- delegated authority;
- historical actor;
- hypothetical actor;
- actor identity unresolved.

### Speech act and epistemic status
- binding requirement;
- commitment/promise;
- plan/intention;
- aspiration/target;
- permission;
- prohibition;
- factual assertion;
- forecast;
- allegation/reported claim;
- conditional;
- hypothetical;
- negated;
- withdrawn;
- superseded.

### Scope and jurisdiction
- same jurisdiction/scope;
- national versus subnational;
- overlapping but non-identical populations;
- civilian versus military;
- sector/subsector distinction;
- exception or carve-out;
- scope containment;
- scope unknown.

### Time
- overlapping intervals;
- disjoint intervals;
- nested intervals;
- deadline versus duration;
- “by”, “through”, “after” and “during” distinctions;
- historical versus current;
- validity interval unknown.

### Resource and arithmetic
- same resource, same unit and period;
- same broad label but different resource grade;
- stock versus flow;
- annual versus cumulative;
- additive versus alternative demand;
- shared versus independent capacity;
- interval-valued quantities;
- missing capacity;
- percentage versus percentage points;
- denominator mismatch;
- unit conversion;
- uncertainty intervals overlap / do not overlap.

### Dependencies and mechanisms
- explicit necessary dependency;
- sufficient condition;
- contributory relationship;
- temporal predecessor only;
- shared topic with no dependency;
- reversed direction;
- negated dependency;
- conditional dependency;
- multi-hop chain with one unsupported edge;
- dependency expressed by paraphrase.

### Extraction and layout
- clean prose;
- two-column interleaving;
- table with headers;
- footnotes;
- page break;
- wrapped row labels;
- OCR uncertainty;
- bullet lists;
- repeated headers/footers;
- source span reconstructed across layout blocks.

## 5. Label taxonomy

Independent annotators must assign one primary label and any applicable secondary labels.

Primary labels:

- `DIRECT_CONTRADICTION`
- `JOINT_INFEASIBILITY`
- `CONDITIONAL_TENSION`
- `POTENTIAL_TENSION`
- `COMPATIBLE`
- `UNKNOWN_INSUFFICIENT_EVIDENCE`
- `INVALID_EXTRACTION_OR_ATTRIBUTION`
- `OUT_OF_SCOPE`

Secondary tags include actor mismatch, scope mismatch, temporal mismatch, unit mismatch, modality mismatch, quotation, withdrawal, exception, missing mechanism, missing capacity, unsupported assumption and incomplete source coverage.

Annotators must record:
- exact supporting spans;
- proposition interpretations;
- required assumptions;
- whether assumptions are source-derived or supplied;
- countermodel if compatible;
- constraint or logical reason if incompatible;
- uncertainty and disagreement.

A “tension” label must not be used as a catch-all for any two policy statements that appear difficult to reconcile.

## 6. Adjudication

- At least two annotators independently label each scored case.
- Annotators must be blinded to model/engine output and to each other's labels.
- A third adjudicator resolves disagreements using a written rulebook.
- Preserve original independent labels and the adjudication record.
- Report raw agreement and a chance-corrected agreement measure with its assumptions.
- Report disagreement by label and stratum.
- If a case cannot be adjudicated from available evidence, label it UNKNOWN rather than forcing consensus.

For high-impact findings, require an additional adversarial review focused on alternative interpretations and countermodels.

## 7. Metrics and denominators

Report each metric with numerator, denominator, unit, split, stratum and uncertainty interval.

### Extraction
- exact-span precision/recall;
- locator accuracy;
- quote-contiguity and quote-fidelity rate;
- table-cell/header association accuracy;
- actor and qualification span recall.

### Semantic interpretation
- actor-role accuracy;
- speech-act/modality accuracy;
- polarity/negation accuracy;
- scope and jurisdiction accuracy;
- temporal interval accuracy;
- quantity/unit/denominator accuracy;
- condition/exception preservation.

### Candidate discovery
- candidate recall at k, conditional on required evidence being extracted;
- end-to-end candidate recall;
- unique mechanism-level candidate precision;
- duplicate rate;
- suppressed-pair count and audit completeness.

### Verification and final findings
- strict precision and recall for each primary label;
- false positive rate: FP/(FP+TN);
- false discovery proportion: FP/(TP+FP), reported separately from FPR;
- specificity: TN/(TN+FP);
- abstention coverage and error among non-abstained cases;
- proof-object completeness;
- countermodel success rate on compatible cases;
- solver status distribution (SAT/UNSAT/UNKNOWN/TIMEOUT/ERROR).

If a denominator is zero, report the metric as **undefined / not evaluable**. In particular, zero PROVEN predictions means precision is undefined (0/0), not 100%.

Report per document and per stratum. Pooled scores may be supplementary but cannot conceal a failing document or stratum. Use confidence intervals appropriate to the sampling design; do not treat correlated pairs from one document as independent observations.

## 8. Required adversarial pair patterns

The benchmark must include matched minimal pairs where only one semantic feature changes.

Examples:

1. Same wording, different obligated actor → should not become same-actor conflict.
2. Same actor, quoted third-party statement versus own commitment → attribution must change the result.
3. Same quantities, different units → no arithmetic comparison until converted with evidence.
4. Same resource, disjoint time intervals → no simultaneous capacity conflict.
5. Same resource and overlapping period, but one demand is already included in the other → no double counting.
6. Same objective, different jurisdiction → no conflict absent scope overlap.
7. “Will” versus “aims to” → modality must change.
8. Active commitment versus withdrawn commitment → current validity must change.
9. “Requires” versus “may benefit from” → necessity must change.
10. Explicit shared hard capacity versus unknown capacity → proven status must change.
11. A countermodel exists versus no model under a complete restricted encoding → classification must change.
12. One unsupported edge in a multi-hop chain → whole chain cannot be PROVEN.

Each pair must be independently reviewed to ensure the changed feature is the only intended semantic difference.

## 9. Leakage and contamination controls

- Hash and freeze corpus, labels, prompts, configuration, engine, dependencies and protocol before held-out execution.
- Record exact code revision and all runtime/model identifiers.
- Do not tune on held-out documents or on their near-duplicates.
- Do not use a source document in both synthetic mutation generation and held-out testing.
- Do not use owner-labelled development cases as independent gold.
- Any exposure invalidates the affected independent claim; document the contamination and reclassify the data.
- Preserve every raw prediction, rejection, abstention, exception and failure.
- Do not rerun selectively after seeing results and report only the best run.
- Any post-run code change creates a new candidate and requires a new evaluation protocol.

## 10. Provisional evaluation gates

This document intentionally does not set numerical pass thresholds. Thresholds must be justified by intended use, risk, expected base rates, adjudication reliability and the cost of false findings versus abstentions.

Before any held-out run, preregister:
- minimum sample size and sampling frame;
- primary and secondary metrics;
- per-document and per-stratum gates;
- confidence interval method;
- allowed abstention range;
- treatment of unresolved adjudication;
- missing-data policy;
- stopping rules;
- exact candidate revision and dependencies.

A result is not a pass if the relevant metric is undefined, the sample is inadequate, or the evaluation is contaminated.

## 11. Required benchmark artifacts

Every run must preserve:

- protocol and protocol hash;
- corpus manifest and source hashes;
- extraction outputs and hashes;
- gold proposition/relation labels;
- independent annotator labels;
- adjudication record;
- engine and dependency hashes;
- configuration and prompt hashes, if applicable;
- raw candidate outputs;
- proof objects and solver artifacts;
- failures, abstentions and suppressed candidates;
- metric script and version;
- run metadata and final results.

Use provenance links between each finding, its source evidence, extraction activity, semantic interpretation, verification activity and adjudication.

## 12. Exit criteria for the first research demonstration

Before scaling to whole-document discovery, demonstrate on a small, independently adjudicated set:

1. Two or three source-grounded propositions.
2. Exact quotations and locators.
3. Correct actor roles and attribution.
4. Preserved modality, polarity, conditions and exceptions.
5. Explicit time and scope alignment.
6. A typed relationship with evidence.
7. A formal encoding whose assumptions are visible.
8. A compatible countermodel or sound UNSAT result.
9. A complete proof object.
10. Independent replay by a reviewer who did not author the encoding.

The demonstration must include at least one false-friend compatible case and one genuine, explicitly constrained incompatibility case.

## 13. Current status

**NOT EXECUTED.** No corpus was created, no labels were assigned, no model was called, no experiment was run and no accuracy claim is made by this protocol.
