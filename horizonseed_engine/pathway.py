"""Conditional pathway built only from the quoted evidence.

No boilerplate consequences. Links are restatements of quoted claims
(evidence), arithmetic over quoted numbers (modelled), or one explicitly
labelled assumption that both quotes share scope and period. If the quotes
do not support a consequence, none is asserted.
"""

def build_pathway(finding):
    ev = finding["evidence"]
    chain = []
    for i, e in enumerate(ev, 1):
        chain.append({"order": i, "basis": "evidence",
                      "link": f"Quoted {e['kind']} ({e['claim_id']}): \u201c{e['quote'].strip()}\u201d",
                      "evidence": [e["claim_id"]]})
    n = len(chain) + 1
    if finding["label"] == "demonstrated":
        chain.append({"order": n, "basis": "modelled",
                      "link": "Arithmetic over the quoted numbers: " +
                              " ".join(finding["reasons"]),
                      "evidence": [e["claim_id"] for e in ev]})
        n += 1
    chain.append({"order": n, "basis": "assumption",
                  "link": "Assumption to verify, not asserted: both quotes apply to the "
                          "same programme, scope and period, with no other capacity, "
                          "funding or timeline change between them. Only if that holds "
                          "would the stated aim need to change, slip, or be resourced "
                          "differently; the quotes alone do not show which.",
                  "evidence": []})
    return {"finding_types": finding["types"], "label": finding["label"],
            "note": "Conditional on the labelled assumption. Not a prediction; "
                    "no consequence beyond the quotes is claimed.",
            "chain": chain, "missing_evidence": finding["missing_evidence"]}
