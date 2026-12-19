# Real-Document Intelligence Case: Netherlands Defence Capacity Chain (2020–2025)

**Status:** Research case record; source-grounded analysis, not an engine run and not a verified finding.
**Date:** 2026-12-19
**Repository baseline:** `recovery/authoritative-engine-v236` at `d9d8f7e0cfb4bb8b570afda9fe15df16a6cd1399`
**Research branch:** `research/formal-semantics-v1-on-v236`
**Scope:** Cross-document dependency analysis using two official Netherlands Ministry of Defence policy documents.
**No claims:** No code execution, solver run, benchmark, independent analyst adjudication, or production validation is claimed.

## 1. Executive result

The two documents expose a real, explicitly acknowledged dependency bottleneck:

> The Netherlands' stated ambition to field stronger, more capable armed forces depends in part on scaling defence-industrial production capacity, while the 2025 strategy itself says European production capacity is not scaling fast enough to meet current demand.

The 2020 Defence Vision separately records a mismatch between growing operational demands and available resources, including a gap between tasks and capabilities, supplies and support. The 2025 industrial strategy identifies industrial scale-up as a necessary mechanism for strengthening armed forces and reducing dependence.

**Classification:** `DEPENDENCY_BOTTLENECK / POTENTIAL_STRUCTURAL_TENSION`

**Not classified as:** direct contradiction, proven infeasibility, or a forecast that a specific capability will fail.

This is not a claim that the 2020 and 2025 documents contradict one another. The later strategy may be a response to the earlier constraint. The evidence establishes a bottleneck acknowledged by the policy owner, not whether the remedies will succeed or fail.

## 2. Source register

### S1 — Defence Vision 2035 (2020)

- Issuer: Netherlands Ministry of Defence.
- Publication date: 15 October 2020.
- Official landing page: https://www.ministryofdefence.nl/documents/2020/10/15/defence-vision-2035
- Official PDF: https://english.defensie.nl/binaries/defence/documenten/publications/2020/10/15/defence-vision-2035/Defence_Vision_2035.pdf
- Length: 64 pages.
- Relevant printed pages: 6, 7, 11, and 40–41.

### S2 — Defence Strategy for Industry and Innovation 2025–2029 (2025)

- Issuer: Netherlands Ministry of Defence.
- Publication date: 4 April 2025.
- Official landing page: https://www.ministryofdefence.nl/documents/2025/04/04/defence-strategy-for-industry-and-innovation-2025-2029
- Official PDF: https://english.defensie.nl/site/binaries/site-content/collections/documents/2025/04/04/defence-strategy-for-industry-and-innovation-2025-2029/Defence%2BStrategy%2Bfor%2BIndustry%2Band%2BInnovation%2B%28D-SII%29%2B2025-2029%2BEN.pdf
- Length: 55 pages.
- Relevant printed pages: 3–5 and Annex 1 (printed pages 38 onward).

## 3. Evidence ledger

Quotes below are short, verbatim excerpts from the official English-language PDFs. Page references refer to printed page numbers, not PDF viewer indices.

| Evidence ID | Source / page | Exact excerpt | Evidentiary role |
|---|---|---|---|
| NL20-E1 | S1, p. 6 | “mismatch between the growing demands on the defence organisation and the available resources” | Explicit demand/resource mismatch |
| NL20-E2 | S1, p. 6 | “not everything is possible and not everything can be done at the same time” | Explicit prioritisation constraint |
| NL20-E3 | S1, p. 6 | “Higher demand for deployment and too few means, supplies and support” | Explicit operational-capacity shortfall |
| NL20-E4 | S1, p. 11 | Equipment can take “more than ten years” from initial purchase decision to delivery | Long procurement lead-time constraint |
| NL20-E5 | S1, p. 40–41 | The organisation cannot fully meet demands or honour agreements under the then-current tasks/budget mismatch | Explicit historical capability/budget gap |
| NL25-E1 | S2, p. 4 | “The production capacity of European industry is not scaling up fast enough to meet current demand” | Explicit industrial bottleneck |
| NL25-E2 | S2, p. 4 | Scaling production capacity and shortening innovation cycles are described as essential to readiness and reduced dependence | Explicit dependency/mechanism |
| NL25-E3 | S2, p. 3 | Procurement should encourage companies to scale production; financiers must invest and research institutions must innovate | Named implementation instruments and external dependencies |
| NL25-E4 | S2, p. 4 | Strong armed forces are linked to sufficient military equipment and a strong innovation capability | Capability-to-equipment dependency |
| NL25-E5 | S2, Annex 1, 2030 ambition section | A healthy Dutch uncrewed-systems ecosystem should provide scalable and innovative products | Dated industrial capability ambition |
| NL25-E6 | S2, Annex 1, 2030 ambition section | The NLDTIB is expected to produce Dutch components for unmanned and autonomous systems, with alternative raw-material supply chains | Dated domestic production and supply-chain ambition |

**Extraction limitation:** This ledger was assembled from the official searchable PDF text and page-linked excerpts. It is not a fresh byte-level PDF extraction run through HorizonSeed. Exact quote containment, PDF hashes, extraction offsets, and layout fidelity have not been independently replayed here. Therefore these records are research evidence, not proof-eligible engine evidence.

## 4. Typed proposition set

The following is an explicit analyst interpretation of the quoted source passages. It is not represented as machine-extracted ground truth.

| Proposition | Type | Actor / scope | Time | Interpretation |
|---|---|---|---|---|
| P1 | Reported state | Netherlands defence organisation | 2020 baseline | Operational demand exceeded available means, supplies and support |
| P2 | Constraint | Netherlands defence organisation | 2020 baseline | Tasks and budget/capabilities were not aligned; prioritisation was necessary |
| P3 | Dependency | Netherlands Ministry of Defence / armed forces | 2025 strategy | Stronger armed forces depend in part on sufficient equipment and innovation capability |
| P4 | Reported state | European defence-industrial base | 2025 strategy | Industrial production capacity was not scaling fast enough to meet current demand |
| P5 | Instrument | Netherlands Ministry of Defence and industrial ecosystem | 2025–2029 | Procurement, investment, R&D cooperation and scale-up are intended to expand capacity |
| P6 | Target | Netherlands Ministry of Defence / NLDTIB | 2030 | Domestic ecosystem and component-production ambitions are stated |

Important semantic distinctions:
- P1 and P2 are reported conditions in the 2020 document, not claims that the same quantitative gap persists unchanged in 2025.
- P4 is a 2025 diagnosis about European industrial capacity, not a quantified Netherlands-only production deficit.
- P5 is a policy mechanism, not proof that capacity has already expanded.
- P6 is an ambition, not evidence that the target has been met or missed.
- “Essential” in P3/P4 supports a dependency interpretation, but the exact sufficiency and exclusivity of the mechanism are not quantified.

## 5. Multi-hop dependency graph

```text
Operational readiness / stronger armed forces
                 |
                 | requires sufficient equipment
                 v
       Availability of military equipment
                 |
                 | depends in part on
                 v
     Defence-industrial production capacity
                 |
                 | current bottleneck stated in S2
                 v
 European production capacity not scaling fast
                 |
                 | intended response mechanisms
                 v
 Procurement incentives + investment + R&D
                 |
                 | intended to produce
                 v
       Industrial scale-up / innovation
                 |
                 | supports dated ambition
                 v
  2030 domestic ecosystem and component output
```

The 2020 document adds a prior operational constraint: deployment demand was already described as exceeding means, supplies and support, with procurement lead times potentially exceeding a decade. This increases the strategic relevance of the industrial bottleneck, but does not by itself prove that a specific 2030 target is infeasible.

### Edge audit

| Edge | Relation | Evidence | Status |
|---|---|---|---|
| Readiness → sufficient equipment | REQUIRES / DEPENDS_ON | NL25-E4 | Source-supported dependency |
| Equipment availability → industrial capacity | DEPENDS_ON | NL25-E1, NL25-E2 | Source-supported at sector level; exact national share unresolved |
| Industrial capacity → readiness | ENABLES | NL25-E1, NL25-E2 | Source-supported mechanism, not exclusive cause |
| Procurement/investment/R&D → scale-up | INTENDED_TO_ENABLE | NL25-E3 | Policy mechanism; outcome not yet demonstrated |
| Scale-up → 2030 ecosystem/component ambition | SUPPORTS_TARGET | NL25-E5, NL25-E6 | Strategic alignment, not a proven causal guarantee |
| Deployment demand → pressure on means/support | CONSTRAINS | NL20-E1, NL20-E3 | Explicit 2020 diagnosis |
| Equipment procurement → delivery timing | TEMPORAL_CONSTRAINT | NL20-E4 | General lead-time statement; not tied to a specific 2025 procurement item |

No edge should be upgraded to a causal proof merely because it appears in this chain. In particular, the documents do not provide a complete quantitative model connecting production throughput to each 2030 capability target.

## 6. What HorizonSeed should report

**Candidate finding ID:** `NL-DEF-INDUSTRIAL-CAPACITY-2020-2025-001`

**Title:** Defence capability ambitions depend on industrial scale-up while the policy owner acknowledges a current production-capacity bottleneck.

**Classification:** `DEPENDENCY_BOTTLENECK / POTENTIAL_STRUCTURAL_TENSION`

**Evidence:** S1 pp. 6, 11, 40–41; S2 pp. 3–4 and Annex 1 (2030 ambitions).

**Mechanism:** Readiness depends on sufficient equipment; equipment availability depends partly on production capacity; the 2025 strategy says European production capacity is not scaling fast enough for current demand. The policy response relies on procurement incentives, financing, R&D and industrial cooperation to scale production.

**Why it matters:** A delay or under-delivery in industrial scale-up could propagate into equipment availability and capability delivery. The long procurement lead-time described in the 2020 vision makes the timing of the industrial response strategically relevant.

**What is actually established:** The policy documents themselves acknowledge the bottleneck and identify industrial scale-up as a necessary response.

**What is not established:** That the Netherlands will miss a 2030 or 2035 target; that the 2025 measures are inadequate; that a specific equipment class is unavailable; or that the 2020 budget/resource mismatch remains unchanged in 2025.

**Confidence:** No numerical confidence score assigned. The classification is evidence-bounded, not probabilistic.

## 7. Countermodels and defeaters

A serious intelligence system must try to defeat its own candidate.

| Countermodel / defeater | Could it remove the apparent incompatibility? | Evidence needed |
|---|---|---|
| European production capacity scales sufficiently during 2025–2029 | Yes | Annual output, order books, delivery rates, factory expansion and target-specific demand |
| Netherlands obtains required equipment through allied imports | Potentially | Procurement contracts, delivery schedules, export restrictions, allocation priority |
| The 2030 ambitions are phased, prioritised or limited to selected capability areas | Yes | Annual action agendas, funded milestones and capability-specific schedules |
| The 2020 resource mismatch was materially reduced after 2020 | Yes | Later budget execution, staffing, readiness and capability reports |
| Production bottlenecks concern other equipment classes, not the items needed for the cited ambitions | Yes | Product-level industrial capacity and procurement mapping |
| Raw-material supply chains remain constrained despite domestic component ambitions | Could preserve or worsen the bottleneck | Material-specific sourcing, processing capacity, lead times and substitution evidence |

No countermodel has been empirically tested in this research record. These are falsification paths that a proper analysis must investigate, not facts asserted about the Netherlands.

## 8. Formalisation boundary

A future formal model could represent target-specific equipment demand (D_{k,t}), domestic production (P_{k,t}), allied/imported deliveries (A_{k,t}), and required equipment (R_{k,t}):

[
P_{k,t}+A_{k,t} ge R_{k,t}
]

But the two documents do not supply the required compatible numeric values, target-specific mapping, delivery intervals, or allocation rules. Therefore no satisfiability result can be responsibly computed from these passages.

The correct engine result today is:

- semantic candidate: present;
- source-level dependency: partially supported;
- quantified feasibility: NOT_ENCODED;
- countermodel search: INCOMPLETE;
- solver status: NOT_RUN;
- PROVEN: false;
- final status: POTENTIAL / NEEDS EVIDENCE.

## 9. What this case reveals about the intelligence architecture

The case demonstrates why HorizonSeed needs more than pairwise contradiction detection:

1. **Cross-document continuity:** a 2020 operational resource gap and a 2025 industrial bottleneck must be linked without assuming the earlier gap persisted unchanged.
2. **Multi-hop dependency:** readiness → equipment → production capacity → industrial scale-up → dated capability ambition.
3. **Typed time:** baseline diagnosis, current bottleneck, policy period and future target must remain distinct.
4. **Actor and scope control:** European production capacity must not be silently recast as Netherlands-only capacity.
5. **Policy mechanism vs outcome:** announced procurement and investment instruments are not proof of successful industrial scale-up.
6. **Countermodel-first review:** imports, prioritisation, capacity growth or a changed resource position could defeat an overstrong incompatibility claim.
7. **Abstention:** without target-specific demand, supply, throughput and delivery data, the system must not claim infeasibility.

### Concrete research-layer changes proposed from this case

- Add a first-class `DEPENDENCY_BOTTLENECK` finding type distinct from contradiction and resource infeasibility.
- Require every multi-hop path to carry an evidence-bearing edge record and a temporal/scope compatibility check at every hop.
- Add a cross-document temporal bridge object that records whether two claims refer to the same baseline, policy period, or future target.
- Add explicit `sector_scope` vs `national_scope` typing to prevent European industrial capacity claims from becoming Netherlands-only claims.
- Require a target-to-delivery mapping before a dated capability ambition can support a feasibility verdict.
- Preserve countermodels and missing-data obligations in the user-facing finding, rather than burying them in an analyst note.

These are research changes and design requirements, not code implemented in v236.

## 10. Acceptance tests for a future implementation

A future implementation should pass all of these before this case can be called an engine success:

1. Recover NL20-E1 and NL20-E3 with exact source quotes and correct printed pages.
2. Recover NL25-E1 and NL25-E2 without converting European scope to Netherlands-only scope.
3. Distinguish NL25-E5/NL25-E6 future ambitions from achieved states.
4. Construct the multi-hop path only when every edge has its own supporting evidence.
5. Reject the inference that the 2020 resource mismatch necessarily persisted through 2025.
6. Reject the inference that the 2030 targets are already infeasible.
7. Return NOT_ENCODED/UNKNOWN when target-specific demand, production and delivery values are absent.
8. Preserve the allied-import and prioritisation countermodels.
9. Produce a replayable evidence/provenance object before any PROVEN label is allowed.

## 11. Final assessment

This is a real, cross-document policy dependency with explicit source support. It is a useful intelligence lead because the policy owner identifies both the operational need and the industrial bottleneck, and states that industrial scale-up is essential to the response.

It is **not** a proven contradiction or a demonstrated failure of Dutch defence policy. The strongest defensible output is a dependency-bottleneck finding with a clear mechanism, exact source references, explicit scope limits, falsification paths, and a list of missing data required to test feasibility.

That distinction is the intelligence improvement: the system should expose a strategically important structural dependency without inventing certainty.
