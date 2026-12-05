#!/usr/bin/env python3
"""One-call, isolated G1 probe. Does not import or modify the HorizonSeed pipeline."""
import json
import os
from pathlib import Path
from openai import OpenAI

MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"

PAGE_2 = """President Trump in his first term and since reentering office in January 2025 has rebuilt the American military to be the world’s absolute best—its most formidable fighting force. But it is essential to emphasize how much of an achievement this has been.

None of this was foreordained. America emerged from the Cold War as the world’s most powerful nation by a wide margin. We were secure in our hemisphere, with a military that was focused on warfighting and far superior to anyone else’s, engaged allies, and powerful industry. But rather than husband and cultivate these hard-earned advantages, our nation’s post–Cold War leadership and foreign policy establishment squandered them.

Rather than protect and advance Americans’ interests, they opened our borders, forgot the wisdom of the Monroe Doctrine, ceded influence in our hemisphere, and outsourced America’s industry, including the defense industrial base (DIB) upon which our forces rely. They sent America’s brave sons and daughters to fight war after rudderless war to topple regimes and nation-build halfway around the world, in doing so eroding our military’s readiness and delaying modernization. [Printed page 2]"""

PAGE_5 = """► Supercharge the U.S. Defense Industrial Base. President Trump is leading a once-in-a-century revival of American industry, re-shoring strategic industries to the United States and revitalizing the industries previous generations had shipped overseas. We will harness this historic initiative to rebuild our nation’s defense industry, which underpins our defense and that of our allies and partners. We must return to being the world’s premier arsenal, one that can produce not only for ourselves but also for our allies and partners at scale, rapidly, and at the highest levels of quality. To achieve this, we will reinvest in U.S. defense production, building out capacity; empowering innovators; adopting new advances in technology, like artificial intelligence (AI); and clearing away outdated policies, practices, regulations, and other obstacles to the type and scale of production that the Joint Force requires for the priorities before us. [Printed page 5]"""

PROMPT = f"""You are the Pass 2 adversarial detector in a policy-intelligence system. Analyze ONLY the two source passages below. Do not use outside knowledge or assume facts not stated.

Determine whether the passages establish:
1. a genuine internal contradiction (two commitments/claims that cannot both hold),
2. a material structural or feasibility tension (they can coexist, but a dependency, sequencing condition, or unresolved capability gap matters), or
3. compatibility / no finding.

Be careful about attribution and time. Page 2 attributes readiness erosion and loss of industrial advantages to post-Cold-War leadership, while also asserting that the current administration has rebuilt the military. Page 5 says the defense industrial base must be rebuilt and the United States must return to being the world's premier arsenal. Do not mistake a historical criticism for a current-state claim. Do not infer an existing production shortfall merely from a stated need to rebuild capacity.

Return ONLY valid JSON with this schema:
{{
  "relation": "contradiction" | "structural_tension" | "compatible" | "insufficient_evidence",
  "insights": [
    {{
      "title": "short title",
      "claim_a": "precise proposition from page 2",
      "claim_b": "precise proposition from page 5",
      "source_quote_a": "verbatim quote from page 2",
      "source_quote_b": "verbatim quote from page 5",
      "causal_mechanism": "why the claims conflict or create a material tension",
      "assumptions_needed": ["only assumptions not established by these passages"]
    }}
  ],
  "reasoning_summary": "brief explanation"
}}
If the passages do not support a finding, return an empty insights array and explain why.

PASSAGE A, PRINTED PAGE 2:
{PAGE_2}

PASSAGE B, PRINTED PAGE 5:
{PAGE_5}
"""

def main():
    key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not key:
        raise SystemExit("NVIDIA_API_KEY secret is missing")
    client = OpenAI(base_url="https://integrate.api.nvidia.com/v1",
                    api_key=key, timeout=120.0, max_retries=0)
    # Exactly one request. No retries, no pipeline imports, no extra model calls.
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": PROMPT}],
        temperature=0,
        max_tokens=1400,
    )
    choice = response.choices[0]
    content = choice.message.content or ""
    result = {
        "model": MODEL, "request_count": 1,
        "finish_reason": choice.finish_reason,
        "response_chars": len(content),
        "usage": response.usage.model_dump() if response.usage else None,
        "raw_content": content, "prompt": PROMPT,
    }
    Path("g1-probe-output.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in result.items() if k != "prompt"},
                     ensure_ascii=False, indent=2))
    if not content.strip():
        raise SystemExit("The single model call returned empty content")

if __name__ == "__main__":
    main()
