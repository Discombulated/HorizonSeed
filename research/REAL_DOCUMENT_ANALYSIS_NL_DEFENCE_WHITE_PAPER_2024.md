# Real-document dependency audit: Netherlands Defence White Paper 2024

**Case ID:** NL-2024-DEFENCE-SUSTAINMENT-CAPACITY  
**Source:** Netherlands Ministry of Defence, *2024 Defence White Paper: Strong, Smart and Together*, published 5 September 2024.  
**Source PDF:** https://english.defensie.nl/site/binaries/site-content/collections/documents/2024/09/05/defence-white-paper-2024/NLD%2BDefence%2Bwhite%2Bpaper.pdf  
**Status:** Real-source research analysis; manually curated typed evidence graph; not a blind benchmark, not a fully automated extraction result, not a finding of contradiction.

## Result

**Classification:** INTERNAL_DEPENDENCY_WITH_ACKNOWLEDGED_CAPACITY_CONSTRAINTS  
**Severity:** UNQUANTIFIED_DELIVERY_RISK  
**Contradiction:** NO  
**Formal verdict:** INVESTIGATION_LEAD_ONLY

The White Paper's objective of sustaining military operations for longer periods depends on operational support. The document identifies ammunition stocks, medical capacity, transport and supply chains as parts of that support system. It also states that defence-industrial strength is a prerequisite for strong armed forces and that industry cooperation supports sustained operations.

The same document explicitly identifies an overburdened defence industry, a tight labour market, limited physical/environmental space and legal room for manoeuvre as factors affecting the feasibility of its measures. Its annex separately acknowledges that implementation and absorption capacity require carefully considered measures.

This creates a source-grounded multi-section dependency chain with acknowledged capacity constraints. It does **not** establish that the Netherlands cannot deliver its defence objectives: the document also sets out mitigations.

## Evidence chain

| Step | Typed relationship | Evidence locator |
|---|---|---|
| Sustained operations → operational support | REQUIRES | Printed p.40, §4.4 |
| Operational support → ammunition stocks / medical chain / transport and supply chain | REQUIRES | Printed p.40, §4.4 |
| Support system → defence-industrial production and supply reliability | DEPENDS_ON — analyst interpretation, not an explicit causal sentence | Printed p.32, §3.6 |
| Industrial capacity → overburdened defence industry / tight labour market | CONSTRAINED_BY | Printed p.24, §3 |
| Defence programme → implementation and absorption capacity | CONSTRAINED_BY | Printed p.58, §8.1 |

The edge from the support system to industrial production is explicitly marked **ANALYST_INTERPRETATION** because the source establishes the industry/sustainment relationship, but does not formally state that every support subcomponent depends on industrial production.

## Mitigations found in the same document

- A financial instrument for scaling the Dutch defence industry, including pre-financing and production-line subsidies — printed p.32, §3.6.
- Scaling ammunition production capacity with Dutch industry and research institutes — printed p.32, §3.6.
- Licensed production cooperation with strategic partners, including the United States — printed p.32, §3.6.
- Strengthening the transport and supply chain, including road, sea, rail and air transport capacity — printed p.40, §4.4.

These mitigations prevent a fair reading from turning the acknowledged bottleneck into a proven contradiction.

## Exact source passages

**Printed p.24, §3 — feasibility constraints:**  
“Among these factors are the overburdened defence industry, the tight labour market, the physical and environmental space available and legal room for manoeuvre.”

**Printed p.32, §3.6 — industrial dependency:**  
“A strong Dutch defence industry is a prerequisite for strong armed forces. Cooperation with Dutch industry ensures that the armed forces can sustain operations for longer periods.”

**Printed p.40, §4.4 — operational support:**  
“In order to sustain operations over longer periods of time, it is essential to strengthen the current level of operational support.”

**Printed p.58, §8.1 — absorption constraint:**  
“The budgetary framework and Defence's implementation and absorption capabilities require carefully considered measures.”

## What remains unknown

The cited passages do not quantify the size of the gap between required and available:
- ammunition stocks and replenishment throughput;
- industrial production capacity and delivery schedules;
- skilled labour supply, training throughput and attrition;
- medical treatment/evacuation capacity;
- transport/logistics capacity under simultaneous domestic and deployed demand;
- budget appropriations, disbursements and implementation milestones.

Without these values, a quantitative infeasibility proof is unavailable. The correct result is an acknowledged capacity-constraint chain, not a contradiction.

## What the new code contributes

`horizonseed_engine/dependency_audit.py` adds a small typed path-audit layer:
- explicit node and edge types;
- evidence required on every node and edge;
- explicit distinction between source-explicit and analyst-interpreted edges;
- bounded simple-path enumeration;
- separate constraint and mitigation path outputs;
- fail-closed validation for missing nodes, invalid relation types and malformed evidence;
- an explicit `INVESTIGATION_LEAD_ONLY` verdict.

The module does not extract policy language, infer causal edges, or replace the existing engine pipeline. The real-document graph in this report was manually curated from the cited source passages. Five focused unit tests were run locally for the new module; this is not a full repository test run or CI result.

## Reproduction boundary

The public PDF and its passages can be independently checked using the source URL and printed page/section locators above. The typed graph is a research annotation of those passages. It is not represented as a fresh execution of the full v236 end-to-end engine.
