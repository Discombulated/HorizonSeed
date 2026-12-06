#!/usr/bin/env python3
"""Single-call G1 probe using only the printed page 2 and page 5 source passages."""
import hashlib, json, os, time
from pathlib import Path
from openai import OpenAI

MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
PASSAGES = [
    {
        "printed_page": 2,
        "pdf_page": 10,
        "text": """President Trump in his first term and since reentering office in January 2025 has rebuilt the American military to be the world’s absolute best—its most formidable fighting force.

Rather than protect and advance Americans’ interests, they opened our borders, forgot the wisdom of the Monroe Doctrine, ceded influence in our hemisphere, and outsourced America’s industry, including the defense industrial base (DIB) upon which our forces rely. They sent America’s brave sons and daughters to fight war after rudderless war to topple regimes and nation-build halfway around the world, in doing so eroding our military’s readiness and delaying modernization. They condemned our warfighters, criticizing and neglecting the warrior ethos that was once cultivated and heralded by our forerunners—and that made this American military the envy of the world."""
    },
    {
        "printed_page": 5,
        "pdf_page": 13,
        "text": """We must return to being the world’s premier arsenal, one that can produce not only for ourselves but also for our allies and partners at scale, rapidly, and at the highest levels of quality. To achieve this, we will reinvest in U.S. defense production, building out capacity; empowering innovators; adopting new advances in technology, like artificial intelligence (AI); and clearing away outdated policies, practices, regulations, and other obstacles to the type and scale of production that the Joint Force requires for the priorities before us."""
    }
]
PROMPT = """You are an adversarial policy-analysis detector. Assess ONLY whether the supplied two source passages establish an internal contradiction in the document's own claims. Do not use outside facts. Distinguish a genuine contradiction from an aspiration, temporal distinction, ordinary modernization effort, or compatible claim. Do not infer that rebuilding proves current weakness unless the text supports that inference. Do not force a finding.

Return JSON only:
{"finding": true|false, "finding_class": "contradiction|structural_tension|unsupported_assumption|feasibility_gap|none", "title": "...", "analysis": "...", "source_quote_a": "exact contiguous quote or empty", "source_quote_b": "exact contiguous quote or empty", "confidence": 0.0}

The specific question is whether the claim that the military has been rebuilt as the world's absolute best is incompatible with the statements that prior policy eroded readiness/delayed modernization and that the defense industrial base must return to premier-arsenal status. Consider whether the passages describe different time periods or different dimensions. A finding requires a present-tense incompatibility, not merely evidence of past deterioration or future improvement.

SOURCE PASSAGES (only):
""" + json.dumps(PASSAGES, ensure_ascii=False, indent=2)

def main():
    key=os.environ.get("NVIDIA_API_KEY","").strip()
    if not key: raise SystemExit("NVIDIA_API_KEY secret missing")
    client=OpenAI(base_url="https://integrate.api.nvidia.com/v1",api_key=key,timeout=240.0,max_retries=0)
    started=time.time()
    r=client.chat.completions.create(
        model=MODEL,
        messages=[{"role":"user","content":PROMPT}],
        temperature=0.0,
        max_tokens=8192,
        response_format={"type":"json_object"},
        extra_body={"chat_template_kwargs":{"enable_thinking":False}}
    )
    c=r.choices[0]
    result={
        "experiment":"run27_g1_two_passage_probe",
        "model":MODEL,
        "temperature":0.0,
        "max_tokens":8192,
        "passages":PASSAGES,
        "prompt_sha256":hashlib.sha256(PROMPT.encode()).hexdigest(),
        "finish_reason":c.finish_reason,
        "usage":r.usage.model_dump() if r.usage else None,
        "raw_content":c.message.content or "",
        "elapsed_seconds":round(time.time()-started,3)
    }
    Path("run27-g1-two-passage-probe.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k not in ("raw_content","passages")},indent=2))
    if c.finish_reason not in ("stop",): raise SystemExit("Probe did not finish normally")
if __name__=="__main__": main()
