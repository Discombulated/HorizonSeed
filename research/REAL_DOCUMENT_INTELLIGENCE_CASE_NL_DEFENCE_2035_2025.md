# Real-Document Intelligence Case: Netherlands Defence Capacity Chain (2020–2030)

**Record status:** Source-grounded analyst research and static engine audit. **Not** an engine-generated result.
**Research branch:** `research/formal-semantics-v1-on-v236`
**Engine baseline inspected:** `recovery/authoritative-engine-v236` at `d9d8f7e0cfb4bb8b570afda9fe15df16a6cd1399`
**Scope:** Two official Netherlands Ministry of Defence policy documents; cross-document dependency and bottleneck analysis.
**Execution status:** No local engine run, solver execution, test run, or PDF extraction replay is claimed.

## 1. Defensible intelligence result

The Netherlands Ministry of Defence's 2025 industry strategy identifies a present European defence-industrial production bottleneck and explicitly links industrial scale-up to strengthening the armed forces. It also lays out Dutch 2030 capability and industrial ambitions. The 2020 Defence Vision provides earlier context: it acknowledges a mismatch between growing defence demands and available resources, and states that specialised equipment can take more than ten years from initial purchase decision to delivery.

**Candidate classification:** `DEPENDENCY_BOTTLENECK / POTENTIAL_STRUCTURAL_TENSION`

**Not established:** direct contradiction; target infeasibility; a Netherlands-only production shortfall; failure of a specific capability; or persistence of the 2020 resource mismatch unchanged through 2025.

The 2025 strategy may be a policy response to the earlier constraints. A responsible system must not convert a diagnosis plus a proposed remedy into a contradiction finding.

## 2. Primary sources

### S1 — Netherlands Defence Vision 2035 (2020)

- Issuer: Netherlands Ministry of Defence.
- Published: 15 October 2020.
- Official landing page: https://www.ministryofdefence.nl/documents/2020/10/15/defence-vision-2035
- Official 64-page PDF: https://english.defensie.nl/binaries/defence/documenten/publications/2020/10/15/defence-vision-2035/Defence_Vision_2035.pdf
- Relevant printed pages: 7 and 11.

### S2 — Defence Strategy for Industry and Innovation 2025–2029 (2025)

- Issuer: Netherlands Ministry of Defence.
- Published: 4 April 2025.
- Official landing page: https://www.ministryofdefence.nl/documents/2025/04/04/defence-strategy-for-industry-and-innovation-2025-2029
- Official 55-page PDF: https://english.defensie.nl/site/binaries/site-content/collections/documents/2025/04/04/defence-strategy-for-industry-and-innovation-2025-2029/Defence%2BStrategy%2Bfor%2BIndustry%2Band%2BInnovation%2B%28D-SII%29%2B2025-2029%2BEN.pdf
- Relevant printed pages: 4, 5, 11 and 41.

## 3. Evidence ledger

Page numbers below are printed page numbers. Excerpts are deliberately short.

| ID | Source / page | Verbatim excerpt or tightly bounded statement | Role |
|---|---|---|---|
| NL20-E1 | S1, p. 7 | “mismatch between the growing demands on the defence organisation and the available resources” | Historical demand/resource mismatch |
| NL20-E2 | S1, p. 7 | “not everything is possible and not everything can be done at the same time” | Explicit prioritisation constraint |
| NL20-E3 | S1, p. 11 | Equipment can take “more than ten years” from initial purchase decision to actual delivery | Procurement lead-time constraint |
| NL20-E4 | S1, p. 11 | The organisation was “not adequately equipped for the changing threats” | Reported capability/equipment shortfall at that time |
| NL25-E1 | S2, p. 4 | “The production capacity of European industry is not scaling up fast enough to meet current demand” | Explicit European-level industrial bottleneck |
| NL25-E2 | S2, p. 4 | It is “essential” to “scale-up production capacity of military equipment” | Stated policy dependency / response |
| NL25-E3 | S2, p. 4 | The strategy links strong armed forces to “sufficient military equipment and a strong innovative ability” | Capability-to-equipment dependency |
| NL25-E4 | S2, p. 5 | The NLDTIB needs scaling; this includes scaling successful innovations into production and increasing current production facilities | Implementation mechanism |
| NL25-E5 | S2, p. 11 | Scaling requires government orders and additional investment by research institutions and industry | Named actors and external dependencies |
| NL25-E6 | S2, p. 41 | By 2030, the Netherlands aims for a healthy uncrewed-systems ecosystem supplying scalable, innovative products | Dated target |
| NL25-E7 | S2, p. 41 | By 2030, the NLDTIB is expected to produce Dutch components for unmanned/autonomous systems, with alternative raw-material supply chains | Dated industrial and supply-chain target |

**Source verification note:** The 2020 p. 7 mismatch and prioritisation passages are visible in the official PDF's page-indexed text; the p. 11 lead-time passage is separately page-indexed. The 2025 bottleneck is visible on p. 4; scale-up actions on pp. 5 and 11; uncrewed-system ambitions on p. 41. This is web-source verification, not byte-level PDF extraction through HorizonSeed. Source file hashes, exact engine offsets, quote containment, and Poppler layout fidelity have not been replayed.

## 4. Typed propositions

These are analyst interpretations, not machine-extracted ground truth.

| Proposition | Type | Actor / scope | Time | Meaning |
|---|---|---|---|---|
| P1 | Reported state | Netherlands defence organisation | 2020 baseline | Demand exceeded available resources |
| P2 | Constraint | Netherlands defence organisation | 2020 baseline | Prioritisation was unavoidable |
| P3 | Temporal constraint | Defence procurement | General statement in 2020 vision | Specialised equipment may have very long acquisition-to-delivery lead times |
| P4 | Reported state | European defence industry | 2025 strategy baseline | Production capacity was not scaling fast enough for current demand |
| P5 | Dependency | Dutch armed forces / NLDTIB / European industrial base | 2025 strategy | Readiness depends in part on sufficient equipment and industrial/innovation capacity |
| P6 | Instrument | Ministries, industry, research and finance actors | 2025–2029 | Orders, investment, innovation and production scale-up are intended mechanisms |
| P7 | Target | Netherlands Ministry of Defence / NLDTIB | 2030 | Uncrewed-systems ecosystem and domestic component ambitions |

Semantic safeguards:
- P1/P2 are 2020 historical diagnoses; they are not evidence that the same shortfall persisted in 2025.
- P4 concerns **European** production capacity; it cannot be silently narrowed to Netherlands-only capacity.
- P6 describes intended interventions, not achieved output.
- P7 is a future ambition, not a completed result or a quantified demand forecast.
- P3 is a general lead-time statement, not the delivery schedule for a named 2025 programme.

## 5. Multi-hop dependency hypothesis

```text
Operational readiness / future capability
                 |
                 | requires sufficient equipment
                 v
       Equipment availability and sustainment
                 |
                 | depends in part on
                 v
    Defence-industrial production capacity
                 |
                 | current bottleneck acknowledged
                 v
 European industry not scaling fast enough
                 |
                 | policy response
                 v
 Orders + investment + R&D + industrial cooperation
                 |
                 | intended to increase
                 v
     Production scale and innovation capacity
                 |
                 | supports, but does not prove
                 v
  2030 uncrewed-systems and domestic-component targets
```

### Edge audit

| Edge | Relation | Evidence | Strength |
|---|---|---|---|
| Readiness → sufficient equipment | REQUIRES | NL25-E3 | Explicit policy dependency |
| Equipment availability → production capacity | DEPENDS_ON | NL25-E1, NL25-E2 | Strong sector-level mechanism; no product-specific throughput data |
| Production capacity → readiness | ENABLES | NL25-E1, NL25-E3 | Mechanism supported; not exclusive |
| Orders/investment/R&D → production scale | INTENDED_TO_ENABLE | NL25-E4, NL25-E5 | Stated intervention, outcome not verified |
| Scale-up → 2030 industrial ambitions | SUPPORTS_TARGET | NL25-E6, NL25-E7 | Strategic alignment; not a guaranteed causal link |
| Demand pressure → resource prioritisation | CONSTRAINS | NL20-E1, NL20-E2 | Explicit 2020 diagnosis |
| Procurement → delivery timing | TEMPORAL_CONSTRAINT | NL20-E3 | General lead-time constraint; not target-specific |

The chain is an analyst-constructed multi-hop relationship. Every edge is evidence-linked, but not every edge is a directly stated causal edge. The graph must preserve that distinction.

## 6. Candidate intelligence output

**Candidate ID:** `NL-DEF-INDUSTRIAL-CAPACITY-2020-2030-001`

**Title:** Dutch defence capability ambitions depend partly on industrial scale-up while the policy owner acknowledges a European production-capacity bottleneck.

**Classification:** `DEPENDENCY_BOTTLENECK / POTENTIAL_STRUCTURAL_TENSION`

**Mechanism:** Future readiness requires equipment. The 2025 strategy identifies insufficiently scaling European production capacity as an obstacle to strengthening armed forces and proposes procurement, investment and innovation mechanisms to scale the industrial base. The same strategy sets 2030 uncrewed-system and domestic-component ambitions.

**Why it matters:** If industrial scale-up, supply-chain access or procurement delivery lags, capability development may be delayed. The 2020 vision's long acquisition-to-delivery lead-time statement reinforces the importance of timing, but cannot be applied as a precise schedule for the 2030 targets.

**Established:** The policy owner acknowledges the European industrial bottleneck and identifies scale-up as necessary to its readiness objective.

**Not established:** Dutch target failure; a quantified gap between required and available equipment; the insufficiency of announced measures; or the persistence of the 2020 resource gap.

No numeric confidence score is assigned.

## 7. Countermodels and defeaters

| Countermodel | Could defeat an overstrong finding? | Evidence required |
|---|---|---|
| European production capacity expands sufficiently during 2025–2029 | Yes | Product-level output, delivery rates, capacity additions and order books |
| Netherlands procures from allied suppliers | Potentially | Contracts, schedules, export controls and allocation priority |
| Targets are phased, prioritised or scoped to selected capabilities | Yes | Annual action agendas, funded milestones and operational requirements |
| The 2020 resource mismatch was reduced after 2020 | Yes | Later budgets, readiness, staffing and delivery reports |
| The bottleneck concerns different equipment classes | Yes | Product-level mapping of industrial capacity to target equipment |
| Raw-material constraints persist despite alternative-chain ambitions | Could preserve the risk | Material-specific sourcing, processing capacity and lead times |

These are falsification paths, not asserted facts. None has been empirically tested in this record.

## 8. Formalisation boundary

A target-specific feasibility test would require compatible time-indexed values for required equipment (R_{k,t}), domestic production (P_{k,t}), and allied/imported deliveries (A_{k,t}):

[
P_{k,t}+A_{k,t} \ge R_{k,t}
]

The documents cited here do not provide those compatible values, product-level mappings, allocation rules or delivery schedules. Therefore no SAT/UNSAT result is justified.

Required output state:
- semantic candidate: present;
- evidence-backed bottleneck: present at European sector scope;
- target-specific feasibility: NOT_ENCODED;
- countermodel search: INCOMPLETE;
- solver: NOT_RUN;
- PROVEN: false;
- final status: POTENTIAL / NEEDS EVIDENCE.

## 9. Static audit of the recovered v236 implementation

Inspected source at `recovery/authoritative-engine-v236`:

- `horizonseed_engine/cli.py`: `analyse-integrated` reads inputs with `Path.read_text(encoding="utf-8")`; the integrated CLI path does not call the PDF ingestion function.
- `horizonseed_engine/integrated_pipeline.py`: the integrated pipeline has an offline sentence extractor, regex-based claim typing, and a `_DEPENDS` expression for dependency edges. Its graph builder attaches a dependency edge based on the matching sentence and a limited string-prefix subject-resolution heuristic.
- `horizonseed_engine/ingestion.py`: a separate PDF ingestion path exists using Poppler `pdftotext -layout`, preserving page starts when form-feed markers exist. That ingestion path is not wired into the `analyse-integrated` CLI branch inspected above.
- `horizonseed_engine/integrated_pipeline.py`: multi-hop discovery composes two recorded `DEPENDS_ON` edges. It does not independently establish the semantics of each edge; it inherits the extraction and graph-construction decisions.
- The pipeline's own module docstring and `LIMITATIONS` explicitly state that the integration is controlled-fixture proof, not real-document validation.

**Implication:** The recovered v236 CLI cannot currently be claimed to reproduce this case directly from the original PDFs through `analyse-integrated`. Even if PDF text is manually extracted and supplied, the current dependency extractor's regex and subject-resolution logic are not sufficient evidence that it will recover this particular cross-document chain correctly.

**No HorizonSeed engine module was changed.** A separate diagnostic runner and a manual-dispatch workflow were added on the research branch; neither has been executed. No engine run or test run is claimed. The research branch contains the analysis record; it does not contain an implementation of these changes.

## 10. Required engineering work before this becomes an engine result

1. Wire a page-preserving PDF ingestion route into the integrated pipeline without changing existing default behaviour.
2. Represent source passages as typed propositions with issuer, speaker, obligated actor, scope, speech act, modality, qualification, validity interval and epistemic status.
3. Represent dependency edges as first-class typed records with their own quote, source hash, page/offset locator, extraction method and interpretation provenance.
4. Replace sentence-prefix dependency subject resolution with explicit subject/object binding; unresolved subjects must remain unresolved.
5. Add temporal and jurisdiction/scope compatibility checks to every hop.
6. Distinguish `INTENDED_TO_ENABLE` from `ENABLES`, and distinguish reported bottlenecks from quantified resource infeasibility.
7. Keep candidate discovery separate from proof eligibility; do not allow a chain of candidate edges to become PROVEN by composition.
8. Add this case as a real-document acceptance target only after independent source extraction, byte/hash verification, and adjudication protocol are defined. Do not use it as a held-out benchmark after tuning on it.

## 11. Acceptance criteria

A future implementation must:
1. Ingest both original PDFs and preserve source hashes, page boundaries and offsets.
2. Recover NL20-E1 through NL20-E4 and NL25-E1 through NL25-E7 with exact quote containment and correct page locators.
3. Keep European scope distinct from Netherlands national scope.
4. distinguish reported state, policy instrument, dependency and future target.
5. Build each dependency edge with its own evidence record.
6. Reject the inference that the 2020 mismatch necessarily persisted into 2025.
7. Reject the inference that the 2030 targets are already infeasible.
8. Preserve allied procurement, phasing and capacity-growth countermodels.
9. Return NOT_ENCODED/UNKNOWN for quantitative feasibility when demand and supply values are absent.
10. Produce a replayable provenance record before any PROVEN label can be emitted.

## 12. Final assessment

This is a real and strategically relevant policy dependency, explicitly acknowledged by the Netherlands Ministry of Defence. The strongest defensible result is a potential dependency bottleneck with evidence, temporal and jurisdictional boundaries, countermodels and missing-data obligations.

It is not a proven contradiction or a demonstrated failure of Dutch defence policy. The research finding is human-authored and source-grounded. HorizonSeed has not yet reproduced it from the PDFs. That is the next engineering gate—not a claim that has already been passed.


## 13. Reproduction runner added

- Runner: `tools/reproduce_nl_policy_case.py`
- Workflow: `.github/workflows/reproduce-nl-policy-case.yml`
- Trigger: manual `workflow_dispatch` only; it checks out the selected research branch.
- Inputs: downloads the two official PDFs, verifies PDF headers and a 50 MiB size cap, hashes both PDFs and extracted text, ingests them through the existing Poppler-backed `ingest_pdf`, and calls the existing `run_integrated`.
- Model calls: none. No API key or model secret is used.
- Output artifact: `reproduction-report.json`, including source-anchor checks, retained-claim checks, claims, graph edges, multi-hop candidates, kernel output, rejections and limitations.
- Focused regression command: `python -m pytest -q tests_engine/test_progress282_v236.py`.

The runner deliberately returns a completed diagnostic report even when HorizonSeed fails to reproduce the candidate chain. It labels the outcome `SOURCE_TEXT_RECOVERED_BUT_ENGINE_DID_NOT_REPRODUCE_CASE` or `SOURCE_EXTRACTION_INCOMPLETE` rather than hiding a negative result. The reproduction gate is a diagnostic acceptance check, not an accuracy metric.

**Execution state:** committed and fetched back from GitHub; not executed. The workflow has not been dispatched. No tests have been run by this assistant. The runner itself therefore remains unverified until the manual workflow completes.
